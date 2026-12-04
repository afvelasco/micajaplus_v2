from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from mysql.connector import Error as MySQLError

from rutas.base_http import (
    ContextoPeticion,
    EnrutadorHTTP,
    ErrorHTTP,
    generar_consecutivo_9_chars,
    obtener_conexion,
    validar_sesion_agw,
)
from ventas.Backend.rutas.enrutador_articulos_venta import NuevoArticuloVentas

enrutador_facturas_venta = EnrutadorHTTP()
servicio_articulos_ventas = NuevoArticuloVentas()

FORMAS_PAGO_VALIDAS = ("CREDITO", "CONTADO")
MEDIOS_PAGO_VALIDOS = ("TRANSFERENCIA", "PSE", "BRE-B", "EFECTIVO")


def _redondear_moneda(valor: Decimal) -> Decimal:
    return valor.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _redondear_tasa(valor: Decimal) -> Decimal:
    return valor.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def liquidar_carrito(token: str, nit_empresa: str, data: dict) -> dict:
    items_entrada = data.get("items")
    if not isinstance(items_entrada, list) or len(items_entrada) == 0:
        raise ErrorHTTP("Debe incluir al menos un ítem válido en el arreglo 'items'.", 400)

    codigos = [str(i.get("codigo_item", "")).strip() for i in items_entrada if i.get("codigo_item")]
    if len(codigos) != len(items_entrada):
        raise ErrorHTTP("Todos los elementos en 'items' deben tener 'codigo_item'.", 400)

    try:
        catalogo_bd = servicio_articulos_ventas.obtener_catalogo_para_liquidacion(
            token=token,
            nit_empresa=nit_empresa,
            codigos=codigos,
        )
    except ValueError as err:
        raise ErrorHTTP(str(err), 400) from err

    lineas_liquidadas = []
    suma_subtotales = Decimal("0.00")

    for item in items_entrada:
        cod = str(item["codigo_item"]).strip()
        prod = catalogo_bd[cod]

        try:
            cantidad = int(item.get("cantidad_items", 0))
        except (ValueError, TypeError) as err:
            raise ErrorHTTP(f"La cantidad del ítem '{cod}' debe ser un número entero.", 400) from err

        if cantidad <= 0 or cantidad > 99999:
            raise ErrorHTTP(f"La cantidad del ítem '{cod}' debe estar entre 1 y 99999.", 400)

        precio_unit = _redondear_moneda(Decimal(str(prod["precio_venta"])))
        desc_crudo = item.get("descuento", prod["descuento"] if prod["aplica_descuento"] else "0.0000")
        tasa_desc_item = _redondear_tasa(Decimal(str(desc_crudo or "0.0000")))

        if tasa_desc_item < Decimal("0.0000") or tasa_desc_item >= Decimal("1.0000"):
            raise ErrorHTTP(f"La tasa de descuento del ítem '{cod}' debe estar entre 0.0000 y 0.9999.", 400)

        bruto_linea = precio_unit * Decimal(cantidad)
        subtotal_linea = _redondear_moneda(bruto_linea - (bruto_linea * tasa_desc_item))
        suma_subtotales += subtotal_linea

        lineas_liquidadas.append({
            "codigo_item": cod,
            "nombre_pro_ser": prod["nombre_pro_ser"],
            "subcuenta_item": prod["subcuenta"],
            "precio_unitario": str(precio_unit),
            "cantidad_items": cantidad,
            "descuento": str(tasa_desc_item),
            "monto_subtotal": str(subtotal_linea),
        })

    try:
        tasa_desc_general = _redondear_tasa(Decimal(str(data.get("descuento", "0.0000") or "0.0000")))
        tasa_incremento   = _redondear_tasa(Decimal(str(data.get("incremento", "0.0000") or "0.0000")))
        tasa_anticipo_iva = _redondear_tasa(Decimal(str(data.get("anticipo_iva", "0.0000") or "0.0000")))
        tasa_anticipo_ica = _redondear_tasa(Decimal(str(data.get("anticipo_ica", "0.0000") or "0.0000")))
    except InvalidOperation as err:
        raise ErrorHTTP("Las tasas de impuestos, descuento o incremento tienen formato inválido.", 400) from err

    base_gravable = suma_subtotales - (suma_subtotales * tasa_desc_general) + (suma_subtotales * tasa_incremento)
    valor_iva = base_gravable * tasa_anticipo_iva
    valor_ica = base_gravable * tasa_anticipo_ica
    total_venta = _redondear_moneda(base_gravable + valor_iva + valor_ica)

    return {
        "suma_subtotales": str(_redondear_moneda(suma_subtotales)),
        "base_gravable": str(_redondear_moneda(base_gravable)),
        "valor_iva": str(_redondear_moneda(valor_iva)),
        "valor_ica": str(_redondear_moneda(valor_ica)),
        "anticipo_iva": str(tasa_anticipo_iva),
        "anticipo_ica": str(tasa_anticipo_ica),
        "aplica_descuento": 1 if tasa_desc_general > Decimal("0.0000") else 0,
        "descuento": str(tasa_desc_general),
        "incremento": str(tasa_incremento),
        "total_venta": str(total_venta),
        "elementos": lineas_liquidadas,
    }


@enrutador_facturas_venta.ruta("POST", "/api/v1/ventas/calcular-totales")
def calcular_totales(ctx: ContextoPeticion) -> dict:
    sesion = validar_sesion_agw(ctx, "ventas", requerir_nit=True)
    resultado = liquidar_carrito(ctx.token, sesion["nit_empresa"], ctx.body)
    return {"ok": True, "codigo": 200, "liquidacion": resultado}


@enrutador_facturas_venta.ruta("POST", "/api/v1/ventas/registrar")
def registrar_venta(ctx: ContextoPeticion) -> dict:
    sesion = validar_sesion_agw(ctx, "ventas", requerir_nit=True)
    data = ctx.body

    id_cliente = str(data.get("id_cliente", "")).strip()
    subcuenta  = str(data.get("subcuenta", "")).strip() or None
    forma_pago = str(data.get("forma_pago", "")).strip().upper()
    medio_pago = str(data.get("medio_pago", "")).strip().upper()
    fecha_venc = str(data.get("fecha_vencimiento", "")).strip()

    if not id_cliente:
        raise ErrorHTTP("El campo 'id_cliente' es obligatorio.", 400)
    if forma_pago not in FORMAS_PAGO_VALIDAS:
        raise ErrorHTTP(f"forma_pago inválida. Use: {FORMAS_PAGO_VALIDAS}", 400)
    if medio_pago not in MEDIOS_PAGO_VALIDOS:
        raise ErrorHTTP(f"medio_pago inválido. Use: {MEDIOS_PAGO_VALIDOS}", 400)
    if not fecha_venc:
        raise ErrorHTTP("El campo 'fecha_vencimiento' (YYYY-MM-DD) es obligatorio.", 400)

    conn = obtener_conexion()
    cursor = conn.cursor(dictionary=True)
    try:
        conn.start_transaction()

        cursor.execute("SELECT estado FROM clientes WHERE numero_identificacion = %s LIMIT 1", (id_cliente,))
        cliente = cursor.fetchone()
        if not cliente:
            raise ErrorHTTP(f"El cliente con documento '{id_cliente}' no está registrado.", 400)
        if cliente["estado"] != "ACTIVO":
            raise ErrorHTTP(f"El cliente '{id_cliente}' se encuentra INACTIVO.", 400)

        liquidacion = liquidar_carrito(ctx.token, sesion["nit_empresa"], data)
        id_venta = generar_consecutivo_9_chars(cursor, "ventas", "id_venta", "FV")

        cursor.execute("""
            INSERT INTO ventas (
                id_venta, nit_empresa, id_cliente, id_vendedor, subcuenta,
                fecha, forma_pago, fecha_vencimiento, medio_pago,
                anticipo_iva, anticipo_ica, aplica_descuento, descuento,
                incremento, total_venta, autorizado_por
            ) VALUES (%s, %s, %s, %s, %s, CURDATE(), %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            id_venta, sesion["nit_empresa"], id_cliente, sesion["id_usuario"], subcuenta,
            forma_pago, fecha_venc, medio_pago,
            liquidacion["anticipo_iva"], liquidacion["anticipo_ica"],
            liquidacion["aplica_descuento"], liquidacion["descuento"],
            liquidacion["incremento"], liquidacion["total_venta"], sesion["autorizado_por"]
        ))

        for linea in liquidacion["elementos"]:
            id_elemento = generar_consecutivo_9_chars(cursor, "elementos_factura_venta", "id_elemento", "EL")
            cursor.execute("""
                INSERT INTO elementos_factura_venta (
                    id_elemento, id_venta, codigo_item, precio_unitario,
                    cantidad_items, monto_subtotal, descuento, autorizado_por
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                id_elemento, id_venta, linea["codigo_item"], linea["precio_unitario"],
                linea["cantidad_items"], linea["monto_subtotal"], linea["descuento"],
                sesion["autorizado_por"]
            ))

        conn.commit()
        return {
            "ok": True,
            "codigo": 201,
            "mensaje": "Factura de venta registrada exitosamente.",
            "id_venta": id_venta,
            "nit_empresa": sesion["nit_empresa"],
            "vendedor": sesion["autorizado_por"],
            "resumen": liquidacion,
        }
    except ErrorHTTP:
        conn.rollback()
        raise
    except MySQLError as err_sql:
        conn.rollback()
        raise ErrorHTTP(f"Error SQL ({err_sql.errno}): {err_sql.msg}", 409) from err_sql
    finally:
        cursor.close()
        conn.close()


@enrutador_facturas_venta.ruta("GET", "/api/v1/ventas")
def listar_ventas(ctx: ContextoPeticion) -> dict:
    sesion = validar_sesion_agw(ctx, "ventas", requerir_nit=True)
    q = ctx.query
    pagina = max(1, int(q.get("pagina", 1)))
    limite = max(1, min(100, int(q.get("limite", 20))))
    offset = (pagina - 1) * limite

    id_cliente = q.get("id_cliente") or None
    id_vendedor = q.get("id_vendedor") or None
    forma_pago = str(q.get("forma_pago", "")).upper() or None
    medio_pago = str(q.get("medio_pago", "")).upper() or None

    conn = obtener_conexion()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT
                v.id_venta, v.fecha, v.marca_tiempo, v.id_cliente, c.nombre_cliente,
                v.id_vendedor, u.nombre AS nombre_vendedor, v.subcuenta,
                v.forma_pago, v.medio_pago, v.fecha_vencimiento, v.total_venta, v.autorizado_por
            FROM ventas v
            INNER JOIN clientes c ON v.id_cliente = c.numero_identificacion
            INNER JOIN usuarios u ON v.id_vendedor = u.id_usuario
            WHERE v.nit_empresa = %s
            AND v.fecha BETWEEN %s AND %s
            AND (%s IS NULL OR v.id_cliente = %s)
            AND (%s IS NULL OR v.id_vendedor = %s)
            AND (%s IS NULL OR v.forma_pago = %s)
            AND (%s IS NULL OR v.medio_pago = %s)
            ORDER BY v.marca_tiempo DESC
            LIMIT %s OFFSET %s
        """, (
            sesion["nit_empresa"],
            q.get("fecha_inicio", "2026-01-01"), q.get("fecha_fin", "2099-12-31"),
            id_cliente, id_cliente, id_vendedor, id_vendedor,
            forma_pago, forma_pago, medio_pago, medio_pago,
            limite, offset
        ))
        ventas = cursor.fetchall()
        return {"ok": True, "codigo": 200, "nit_empresa": sesion["nit_empresa"], "pagina": pagina, "datos": ventas}
    finally:
        cursor.close()
        conn.close()