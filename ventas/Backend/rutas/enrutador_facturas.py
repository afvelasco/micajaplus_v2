from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen
from mysql.connector import Error as MySQLError

from rutas.base_http import (
    ContextoPeticion,
    EnrutadorHTTP,
    ErrorHTTP,
    generar_consecutivo_9_chars,
    obtener_conexion,
    obtener_id_usuario_empresa_activo,
    validar_sesion_agw,
)
from ventas.Backend.rutas.enrutador_articulos_venta import NuevoArticuloVentas

enrutador_facturas_venta = EnrutadorHTTP()
servicio_articulos_ventas = NuevoArticuloVentas()

FORMAS_PAGO_VALIDAS = ("CREDITO", "CONTADO")
MEDIOS_PAGO_VALIDOS = ("TRANSFERENCIA", "PSE", "BRE-B", "EFECTIVO")
URL_BASE_MS_IVA = os.getenv("URL_BASE_MS_IVA", "http://127.0.0.1:8008").strip().rstrip("/")


def _redondear_moneda(valor: Decimal) -> Decimal:
    return valor.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _redondear_tasa(valor: Decimal) -> Decimal:
    return valor.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def obtener_ivas_activos(token: str) -> list[dict]:
    peticion = Request(
        f"{URL_BASE_MS_IVA}/api/v1/iva/activos",
        headers={
            "Authorization": f"Bearer {quote(token, safe='.')}",
            "Accept": "application/json",
        },
        method="GET",
    )
    try:
        with urlopen(peticion, timeout=5) as respuesta:
            datos = json.loads(respuesta.read().decode("utf-8"))
    except HTTPError as err:
        try:
            cuerpo = json.loads(err.read().decode("utf-8"))
            mensaje = cuerpo.get("error", "El servicio de IVA rechazó la consulta.") \
                if isinstance(cuerpo, dict) else "El servicio de IVA rechazó la consulta."
        except (UnicodeDecodeError, json.JSONDecodeError):
            mensaje = "El servicio de IVA rechazó la consulta."
        raise ErrorHTTP(mensaje, err.code) from err
    except URLError as err:
        raise ErrorHTTP("El microservicio de IVA no está disponible.", 503) from err
    except json.JSONDecodeError as err:
        raise ErrorHTTP("El microservicio de IVA devolvió una respuesta inválida.", 502) from err

    if not isinstance(datos, dict) or datos.get("ok") is not True:
        mensaje = datos.get("error", "No fue posible consultar las tarifas de IVA.") \
            if isinstance(datos, dict) else "El microservicio de IVA devolvió una respuesta inválida."
        raise ErrorHTTP(mensaje, int(datos.get("codigo", 502)) if isinstance(datos, dict) else 502)
    if not isinstance(datos.get("ivas"), list):
        raise ErrorHTTP("El microservicio de IVA devolvió un catálogo inválido.", 502)
    return datos["ivas"]


def _indexar_ivas_activos(ivas: list[dict]) -> dict[str, Decimal]:
    catalogo = {}
    for iva in ivas:
        if not isinstance(iva, dict):
            raise ErrorHTTP("El microservicio de IVA devolvió una tarifa inválida.", 502)
        id_iva = str(iva.get("id_iva", "")).strip().upper()
        try:
            factor = Decimal(str(iva["factor_decimal"]))
        except (KeyError, InvalidOperation, TypeError) as err:
            raise ErrorHTTP("El microservicio de IVA devolvió una tasa inválida.", 502) from err
        if not id_iva or not factor.is_finite() or not Decimal("0") <= factor <= Decimal("1"):
            raise ErrorHTTP("El microservicio de IVA devolvió una tarifa inválida.", 502)
        catalogo[id_iva] = _redondear_tasa(factor)
    return catalogo


@enrutador_facturas_venta.ruta("GET", "/api/v1/ventas/ivas/activos")
def listar_ivas_activos(ctx: ContextoPeticion) -> dict:
    validar_sesion_agw(ctx, "ventas", requerir_nit=True)
    return {"ok": True, "codigo": 200, "ivas": obtener_ivas_activos(ctx.token)}


def liquidar_carrito(
    token: str,
    nit_empresa: str,
    data: dict,
    catalogo_iva: list[dict] | None = None,
) -> dict:
    items_entrada = data.get("items")
    if not isinstance(items_entrada, list) or len(items_entrada) == 0:
        raise ErrorHTTP("Debe incluir al menos un ítem válido en el arreglo 'items'.", 400)

    if any(not isinstance(item, dict) for item in items_entrada):
        raise ErrorHTTP("Cada elemento en 'items' debe ser un objeto JSON.", 400)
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

    requiere_catalogo_iva = any(
        str(catalogo_bd[cod].get("id_iva") or "").strip()
        for cod in codigos
    )
    if catalogo_iva is None:
        ivas_activos = obtener_ivas_activos(token) if requiere_catalogo_iva else []
    else:
        ivas_activos = catalogo_iva
    iva_por_id = _indexar_ivas_activos(ivas_activos)

    try:
        tasa_desc_general = _redondear_tasa(Decimal(str(data.get("descuento", "0.0000") or "0.0000")))
        tasa_incremento = _redondear_tasa(Decimal(str(data.get("incremento", "0.0000") or "0.0000")))
        tasa_anticipo_ica = _redondear_tasa(Decimal(str(data.get("anticipo_ica", "0.0000") or "0.0000")))
    except InvalidOperation as err:
        raise ErrorHTTP("Las tasas de descuento, ICA o incremento tienen formato inválido.", 400) from err

    lineas_liquidadas = []
    suma_subtotales = Decimal("0.00")
    base_gravable = Decimal("0.00")
    total_despues_descuentos = Decimal("0.00")
    descuento_total = Decimal("0.00")
    valor_iva = Decimal("0.00")

    for item in items_entrada:
        cod = str(item["codigo_item"]).strip()
        prod = catalogo_bd[cod]
        id_iva = str(prod.get("id_iva") or "").strip().upper()
        id_iva_enviado = str(item.get("id_iva", "")).strip().upper()
        if id_iva_enviado and id_iva_enviado != id_iva:
            raise ErrorHTTP(
                f"La tarifa de IVA del artículo '{cod}' cambió. Vuelve a agregarlo a la venta.",
                409,
            )
        if id_iva:
            tasa_iva = iva_por_id.get(id_iva)
            if tasa_iva is None:
                raise ErrorHTTP(
                    f"La tarifa de IVA '{id_iva}' del artículo '{cod}' no está activa o vigente.",
                    400,
                )
        else:
            tasa_iva = Decimal("0.0000")

        try:
            cantidad = int(item.get("cantidad_items", 0))
        except (ValueError, TypeError) as err:
            raise ErrorHTTP(f"La cantidad del ítem '{cod}' debe ser un número entero.", 400) from err

        if cantidad <= 0 or cantidad > 99999:
            raise ErrorHTTP(f"La cantidad del ítem '{cod}' debe estar entre 1 y 99999.", 400)

        precio_unit = _redondear_moneda(Decimal(str(prod["precio_venta"])))
        desc_crudo = item.get("descuento", prod["descuento"] if prod["aplica_descuento"] else "0.0000")
        tasa_desc_item = _redondear_tasa(Decimal(str(desc_crudo or "0.0000")))

        if tasa_desc_item < Decimal("0.0000") or tasa_desc_item > Decimal("1.0000"):
            raise ErrorHTTP(f"La tasa de descuento del ítem '{cod}' debe estar entre 0.0000 y 1.0000.", 400)

        bruto_linea = precio_unit * Decimal(cantidad)
        bruto_linea = _redondear_moneda(bruto_linea)
        subtotal_neto_linea = _redondear_moneda(bruto_linea * (Decimal("1.00") - tasa_desc_item))
        subtotal_linea = bruto_linea
        suma_subtotales += subtotal_linea
        base_linea = subtotal_neto_linea - (subtotal_neto_linea * tasa_desc_general) + (
            subtotal_neto_linea * tasa_incremento
        )
        base_gravable += base_linea
        base_iva_linea = bruto_linea + (bruto_linea * tasa_incremento)
        iva_linea = _redondear_moneda(base_iva_linea * tasa_iva)
        valor_iva += iva_linea
        total_bruto_linea = base_iva_linea + iva_linea
        factor_descuento = (Decimal("1.00") - tasa_desc_item) * (
            Decimal("1.00") - tasa_desc_general
        )
        total_neto_linea = _redondear_moneda(total_bruto_linea * factor_descuento)
        total_despues_descuentos += total_neto_linea
        descuento_total += _redondear_moneda(total_bruto_linea - total_neto_linea)

        lineas_liquidadas.append({
            "codigo_item": cod,
            "id_iva": id_iva or None,
            "porcentaje_iva_aplicado": str(tasa_iva),
            "valor_iva": str(iva_linea),
            "nombre_pro_ser": prod["nombre_pro_ser"],
            "subcuenta_item": prod["subcuenta"],
            "precio_unitario": str(precio_unit),
            "cantidad_items": cantidad,
            "descuento": str(tasa_desc_item),
            "monto_subtotal": str(subtotal_linea),
        })

    valor_ica = base_gravable * tasa_anticipo_ica
    total_venta = _redondear_moneda(total_despues_descuentos + valor_ica)

    return {
        "suma_subtotales": str(_redondear_moneda(suma_subtotales)),
        "base_gravable": str(_redondear_moneda(base_gravable)),
        "valor_iva": str(_redondear_moneda(valor_iva)),
        "descuento_total": str(_redondear_moneda(descuento_total)),
        "valor_ica": str(_redondear_moneda(valor_ica)),
        "anticipo_iva": "0.0000",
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
    resultado = liquidar_carrito(
        ctx.token, sesion["nit_empresa"], ctx.body
    )
    return {"ok": True, "codigo": 200, "liquidacion": resultado}


@enrutador_facturas_venta.ruta("POST", "/api/v1/ventas/registrar")
def registrar_venta(ctx: ContextoPeticion) -> dict:
    sesion = validar_sesion_agw(ctx, "ventas", requerir_nit=True)
    data = ctx.body

    nit_empresa = str(sesion.get("nit_empresa") or "").strip()
    id_usuario = str(sesion.get("id_usuario") or "").strip()
    id_cliente = str(data.get("id_cliente", "")).strip()
    valor_subcuenta = data.get("subcuenta")
    subcuenta = str(valor_subcuenta).strip() if valor_subcuenta is not None else ""
    subcuenta = None if not subcuenta or subcuenta.casefold() == "none" else subcuenta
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

    liquidacion = liquidar_carrito(
        ctx.token, nit_empresa, data
    )
    conn = obtener_conexion()
    cursor = conn.cursor(dictionary=True)
    try:
        conn.start_transaction()

        cursor.execute(
            """
            SELECT estado FROM clientes
            WHERE numero_identificacion = %s AND nit_empresa = %s
            LIMIT 1
            """,
            (id_cliente, nit_empresa),
        )
        cliente = cursor.fetchone()
        if not cliente:
            raise ErrorHTTP(
                f"El cliente con documento '{id_cliente}' no está registrado en la empresa activa.",
                400,
            )
        if cliente["estado"] != "ACTIVO":
            raise ErrorHTTP(f"El cliente '{id_cliente}' se encuentra INACTIVO.", 400)

        id_vendedor = obtener_id_usuario_empresa_activo(
            cursor, nit_empresa, id_usuario
        )
        if not id_vendedor:
            raise ErrorHTTP(
                "El usuario no tiene una vinculación activa con la empresa para registrar ventas.",
                403,
            )

        id_venta = generar_consecutivo_9_chars(cursor, "ventas", "id_venta", "FV")

        cursor.execute("""
            INSERT INTO ventas (
                id_venta, nit_empresa, id_cliente, id_vendedor, subcuenta,
                fecha, forma_pago, fecha_vencimiento, medio_pago,
                anticipo_iva, anticipo_ica, aplica_descuento, descuento,
                incremento, total_venta, autorizado_por
            ) VALUES (%s, %s, %s, %s, %s, CURDATE(), %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            id_venta, nit_empresa, id_cliente, id_vendedor, subcuenta,
            forma_pago, fecha_venc, medio_pago,
            liquidacion["anticipo_iva"], liquidacion["anticipo_ica"],
            liquidacion["aplica_descuento"], liquidacion["descuento"],
            liquidacion["incremento"], liquidacion["total_venta"], sesion["autorizado_por"]
        ))

        for linea in liquidacion["elementos"]:
            id_elemento = generar_consecutivo_9_chars(cursor, "elementos_factura_venta", "id_elemento", "EL")
            cursor.execute("""
                INSERT INTO elementos_factura_venta (
                    id_elemento, id_venta, codigo_item, id_iva,
                    porcentaje_iva_aplicado, precio_unitario, cantidad_items,
                    monto_subtotal, descuento, autorizado_por
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                id_elemento, id_venta, linea["codigo_item"], linea["id_iva"],
                linea["porcentaje_iva_aplicado"], linea["precio_unitario"],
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
            INNER JOIN clientes c
                ON v.id_cliente = c.numero_identificacion
                AND v.nit_empresa = c.nit_empresa
            LEFT JOIN usuarios_empresas ue
                ON v.nit_empresa = ue.nit
                AND v.id_vendedor = ue.id_usuario_empresa
            LEFT JOIN usuarios u ON ue.id_usuario = u.id_usuario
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


@enrutador_facturas_venta.ruta("GET", "/api/v1/ventas/facturas/{id_venta}")
def obtener_factura(ctx: ContextoPeticion) -> dict:
    sesion = validar_sesion_agw(ctx, "ventas", requerir_nit=True)
    id_venta = ctx.params["id_venta"]
    conn = obtener_conexion()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT
                v.id_venta, v.nit_empresa, v.id_cliente, c.tipo_identificacion,
                c.nombre_cliente, c.email AS email_cliente, c.direccion AS direccion_cliente,
                v.fecha, v.forma_pago, v.medio_pago, v.fecha_vencimiento, v.total_venta
            FROM ventas v
            INNER JOIN clientes c
                ON c.numero_identificacion = v.id_cliente
                AND c.nit_empresa = v.nit_empresa
            WHERE v.id_venta = %s AND v.nit_empresa = %s
            LIMIT 1
        """, (id_venta, sesion["nit_empresa"]))
        venta = cursor.fetchone()
        if not venta:
            raise ErrorHTTP("No se encontró la factura solicitada.", 404)

        cursor.execute("""
            SELECT
                e.codigo_item, p.nombre_pro_ser, e.id_iva, i.nombre AS nombre_iva,
                e.porcentaje_iva_aplicado, e.precio_unitario, e.cantidad_items,
                e.monto_subtotal, e.descuento,
                ROUND(
                    e.monto_subtotal * (1 + COALESCE(v.incremento, 0))
                    * e.porcentaje_iva_aplicado,
                    2
                ) AS valor_iva
            FROM elementos_factura_venta e
            INNER JOIN ventas v ON v.id_venta = e.id_venta
            INNER JOIN venta_producto_servicio p ON p.codigo_item = e.codigo_item
            LEFT JOIN iva i ON i.id_iva = e.id_iva
            WHERE e.id_venta = %s
            ORDER BY e.marca_tiempo, e.id_elemento
        """, (id_venta,))
        return {
            "ok": True,
            "codigo": 200,
            "venta": venta,
            "elementos_vendidos": cursor.fetchall(),
        }
    finally:
        cursor.close()
        conn.close()