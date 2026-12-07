from datetime import date
from decimal import Decimal
import re
from compras.modelos import CompraModelo, ESTADOS_COMPRA, FORMAS_PAGO_COMPRA, TIPOS_ITEM_COMPRA
from .base_repositorio import cursor_lectura, normalizar_paginacion, transaccion

_SUBCONSULTA_ANULADA = """
    EXISTS (
        SELECT 1
        FROM notas_contables nc
        WHERE nc.id_compra = c.id_compra
          AND nc.tipo_nota = 'CREDITO'
          AND nc.estado = 'ACTIVO'
          AND nc.valor_modificacion >= c.total_pagado
    )
"""

_COLUMNAS_COMPRA = f"""
    c.id_compra, c.nit_empresa, c.proveedor_documento, c.subcuenta,
    sp.cod_cuenta AS codigo_cuenta,
    c.fecha_emision, c.fecha_vencimiento, c.forma_pago, c.monto_prod_iva,
    c.monto_prod_retencion, c.total_pagado, c.metodo_pago,
    c.saldo_credito_pagado, c.fecha_registro, c.autorizado_por,
    CASE WHEN {_SUBCONSULTA_ANULADA} THEN 'ANULADA' ELSE 'REGISTRADA' END AS estado
"""


def obtener_compra_por_id(id_compra: str) -> dict | None:
    if not isinstance(id_compra, str):
        return None
    id_limpio = id_compra.strip()
    if not (1 <= len(id_limpio) <= 9):
        return None

    sql_compra = f"""
        SELECT {_COLUMNAS_COMPRA},
               p.nombre_empresa_proveedor AS nombre_proveedor,
               p.email AS correo_proveedor,
               p.direccion AS direccion_proveedor,
               p.telefono AS telefono_proveedor,
               p.ciudad AS ciudad_proveedor
        FROM compras c
        INNER JOIN proveedores p ON c.proveedor_documento = p.numero_documento
        LEFT JOIN subcuenta_puc sp ON c.subcuenta = sp.cod_subcuenta
        WHERE c.id_compra = %s
        LIMIT 1
    """
    sql_elementos = """
        SELECT e.id_elemento_factura, e.id_compra, e.proveedor_documento,
               e.id_codigo_item, cps.nombre_pro_ser AS nombre_item,
               e.id_iva, e.porcentaje_iva_aplicado,
               e.subcuenta, sp.cod_cuenta AS codigo_cuenta,
               e.cantidad_item, e.valor_unitario,
               e.descripcion_compra, e.valor_bruto, e.valor_neto,
               e.fecha_registro, e.autorizado_por
        FROM elementos_factura_compra e
        LEFT JOIN compra_productos_servicios cps ON e.id_codigo_item = cps.id_codigo_item
        LEFT JOIN subcuenta_puc sp ON e.subcuenta = sp.cod_subcuenta
        WHERE e.id_compra = %s
        ORDER BY e.id_elemento_factura ASC
    """
    with cursor_lectura() as cursor:
        cursor.execute(sql_compra, (id_limpio,))
        compra = cursor.fetchone()
        if not compra:
            return None

        cursor.execute(sql_elementos, (id_limpio,))
        compra["elementos"] = cursor.fetchall()
        return compra


def listar_compras(
    nit_empresa: str | None = None,
    proveedor_documento: str | None = None,
    forma_pago: str | None = None,
    estado: str | None = None,
    tipo: str | None = None,
    ciudad: str | None = None,
    fecha_desde: date | None = None,
    fecha_hasta: date | None = None,
    limite: int = 50,
    desplazamiento: int = 0,
) -> list[dict]:
    filtros = []
    parametros: list[object] = []

    if isinstance(nit_empresa, str) and nit_empresa.strip():
        filtros.append("c.nit_empresa = %s")
        parametros.append(nit_empresa.strip())

    if isinstance(proveedor_documento, str) and proveedor_documento.strip():
        filtros.append("c.proveedor_documento = %s")
        parametros.append(proveedor_documento.strip())

    if isinstance(forma_pago, str) and forma_pago.strip():
        forma_limpia = forma_pago.strip().upper()
        if forma_limpia not in FORMAS_PAGO_COMPRA:
            raise ValueError(f"Forma de pago no permitida: {forma_pago}")
        filtros.append("c.forma_pago = %s")
        parametros.append(forma_limpia)

    if isinstance(estado, str) and estado.strip():
        estado_limpio = estado.strip().upper()
        if estado_limpio not in ESTADOS_COMPRA:
            raise ValueError(f"Estado de compra no permitido: {estado}")
        if estado_limpio == "ANULADA":
            filtros.append(_SUBCONSULTA_ANULADA.strip())
        else:
            filtros.append(f"NOT ({_SUBCONSULTA_ANULADA.strip()})")

    if isinstance(tipo, str) and tipo.strip() and tipo.strip().upper() != "TODOS":
        tipo_limpio = tipo.strip().upper()
        if tipo_limpio not in TIPOS_ITEM_COMPRA:
            raise ValueError(f"Tipo de item no permitido: {tipo}")
        filtros.append(
            "EXISTS (SELECT 1 FROM elementos_factura_compra efc "
            "INNER JOIN compra_productos_servicios cps ON efc.id_codigo_item = cps.id_codigo_item "
            "WHERE efc.id_compra = c.id_compra AND cps.tipo = %s)"
        )
        parametros.append(tipo_limpio)

    if isinstance(ciudad, str) and ciudad.strip():
        filtros.append("LOWER(p.ciudad) LIKE LOWER(%s)")
        parametros.append(f"%{ciudad.strip()}%")

    if fecha_desde is not None:
        filtros.append("c.fecha_emision >= %s")
        parametros.append(fecha_desde)

    if fecha_hasta is not None:
        filtros.append("c.fecha_emision <= %s")
        parametros.append(fecha_hasta)

    where_sql = f"WHERE {' AND '.join(filtros)}" if filtros else ""
    lim, desp = normalizar_paginacion(limite, desplazamiento)
    parametros.extend([lim, desp])

    sql = f"""
        SELECT {_COLUMNAS_COMPRA},
               p.nombre_empresa_proveedor AS nombre_proveedor,
               p.ciudad AS ciudad_proveedor
        FROM compras c
        INNER JOIN proveedores p ON c.proveedor_documento = p.numero_documento
        LEFT JOIN subcuenta_puc sp ON c.subcuenta = sp.cod_subcuenta
        {where_sql}
        ORDER BY c.fecha_emision DESC, c.fecha_registro DESC
        LIMIT %s OFFSET %s
    """
    with cursor_lectura() as cursor:
        cursor.execute(sql, tuple(parametros))
        return cursor.fetchall()


def _resolver_iva_elemento_en_cursor(cursor, elem) -> tuple[str, Decimal]:
    if elem.id_iva and elem.porcentaje_iva_aplicado is not None:
        return elem.id_iva, elem.porcentaje_iva_aplicado

    tasa_item = elem.porcentaje_iva_aplicado
    if tasa_item is None:
        cursor.execute(
            "SELECT monto_iva FROM compra_productos_servicios WHERE id_codigo_item = %s LIMIT 1",
            (elem.id_codigo_item,),
        )
        fila_item = cursor.fetchone()
        if fila_item and isinstance(fila_item, (list, tuple)) and fila_item[0] is not None:
            tasa_item = Decimal(str(fila_item[0]))

    if elem.id_iva:
        cursor.execute(
            "SELECT id_iva, porcentaje FROM iva WHERE id_iva = %s AND estado = 'ACTIVO' LIMIT 1",
            (elem.id_iva,),
        )
        fila_iva = cursor.fetchone()
        if fila_iva and isinstance(fila_iva, (list, tuple)):
            porc = Decimal(str(fila_iva[1]))
            tasa = (porc / Decimal("100")).quantize(Decimal("0.0001")) if porc > Decimal("1") else porc
            return str(fila_iva[0]), tasa_item if tasa_item is not None else tasa

    if tasa_item is not None:
        porc_busqueda = (tasa_item * Decimal("100")).quantize(Decimal("0.0001")) if tasa_item <= Decimal("1") else tasa_item
        cursor.execute(
            "SELECT id_iva, porcentaje FROM iva WHERE estado = 'ACTIVO' AND porcentaje IN (%s, %s) LIMIT 1",
            (tasa_item, porc_busqueda),
        )
        fila_iva = cursor.fetchone()
        if fila_iva and isinstance(fila_iva, (list, tuple)):
            tasa_norm = (tasa_item / Decimal("100")).quantize(Decimal("0.0001")) if tasa_item > Decimal("1") else tasa_item
            return str(fila_iva[0]), tasa_norm

    cursor.execute("SELECT id_iva, porcentaje FROM iva WHERE estado = 'ACTIVO' ORDER BY porcentaje ASC LIMIT 1")
    fila_def = cursor.fetchone()
    if fila_def and isinstance(fila_def, (list, tuple)):
        porc = Decimal(str(fila_def[1]))
        tasa = (porc / Decimal("100")).quantize(Decimal("0.0001")) if porc > Decimal("1") else porc
        return str(fila_def[0]), tasa

    return elem.id_iva or "IVA000003", tasa_item if tasa_item is not None else Decimal("0.0000")


def registrar_compra_con_elementos(compra: CompraModelo) -> bool:
    """Inserta cabecera en `compras` y detalle en `elementos_factura_compra` atomicamente."""
    if not isinstance(compra, CompraModelo):
        raise TypeError("Se requiere una instancia valida de CompraModelo.")

    sql_compra = """
        INSERT INTO compras (
            id_compra, nit_empresa, proveedor_documento, subcuenta,
            fecha_emision, fecha_vencimiento, forma_pago,
            monto_prod_iva, monto_prod_retencion, total_pagado,
            metodo_pago, saldo_credito_pagado, autorizado_por
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """
    sql_elemento = """
        INSERT INTO elementos_factura_compra (
            id_elemento_factura, id_compra, proveedor_documento,
            id_codigo_item, id_iva, porcentaje_iva_aplicado, subcuenta,
            cantidad_item, valor_unitario, descripcion_compra,
            valor_bruto, valor_neto, autorizado_por
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    """

    params_compra = (
        compra.id_compra,
        compra.nit_empresa,
        compra.proveedor_documento,
        compra.subcuenta,
        compra.fecha_emision,
        compra.fecha_vencimiento,
        compra.forma_pago,
        compra.monto_prod_iva,
        compra.monto_prod_retencion,
        compra.total_pagado,
        compra.metodo_pago,
        compra.saldo_credito_pagado,
        compra.autorizado_por,
    )

    with transaccion() as cursor:
        cache_iva: dict[tuple, tuple[str, Decimal]] = {}
        params_elementos = []
        for elem in compra.elementos:
            clave_iva = (elem.id_iva, elem.porcentaje_iva_aplicado, elem.id_codigo_item)
            if clave_iva in cache_iva:
                id_iva_real, porc_real = cache_iva[clave_iva]
            else:
                id_iva_real, porc_real = _resolver_iva_elemento_en_cursor(cursor, elem)
                cache_iva[clave_iva] = (id_iva_real, porc_real)
            params_elementos.append(
                (
                    elem.id_elemento_factura,
                    elem.id_compra,
                    elem.proveedor_documento,
                    elem.id_codigo_item,
                    id_iva_real,
                    porc_real,
                    elem.subcuenta,
                    elem.cantidad_item,
                    elem.valor_unitario,
                    elem.descripcion_compra,
                    elem.valor_bruto,
                    elem.valor_neto,
                    elem.autorizado_por,
                )
            )
        cursor.execute(sql_compra, params_compra)
        cursor.executemany(sql_elemento, params_elementos)
        return True


def _extraer_siguiente_secuencia(filas: list, campo: str, prefijo: str) -> int:
    patron = re.compile(rf"^{re.escape(prefijo)}(\d+)$")
    maximo = 0
    for fila in filas or ():
        crudo = fila.get(campo) if isinstance(fila, dict) else (fila[0] if fila else None)
        if not crudo:
            continue
        coincidencia = patron.match(str(crudo).strip().upper())
        if coincidencia:
            maximo = max(maximo, int(coincidencia.group(1)))
    return maximo + 1


def obtener_siguiente_codigo_compra(prefijo: str = "COM") -> str:
    """Calcula el siguiente codigo global disponible en `compras` (ej: COM000016)."""
    pref = (prefijo or "COM").strip().upper()[:3] or "COM"
    sql = "SELECT id_compra FROM compras WHERE id_compra LIKE %s"
    with cursor_lectura() as cursor:
        cursor.execute(sql, (f"{pref}%",))
        filas = cursor.fetchall()
    siguiente = _extraer_siguiente_secuencia(filas, "id_compra", pref)
    ancho = max(1, 9 - len(pref))
    return f"{pref}{siguiente:0{ancho}d}"


def obtener_siguiente_numero_elemento(prefijo: str = "EFC") -> int:
    """Calcula el siguiente consecutivo global para `elementos_factura_compra`."""
    pref = (prefijo or "EFC").strip().upper()[:3] or "EFC"
    sql = "SELECT id_elemento_factura FROM elementos_factura_compra WHERE id_elemento_factura LIKE %s"
    with cursor_lectura() as cursor:
        cursor.execute(sql, (f"{pref}%",))
        filas = cursor.fetchall()
    return _extraer_siguiente_secuencia(filas, "id_elemento_factura", pref)


def verificar_codigo_y_contexto_compra(
    id_compra: str | None = None,
    nit_empresa: str | None = None,
    proveedor_documento: str | None = None,
    id_codigo_item: str | None = None,
) -> dict:
    """Verifica disponibilidad global de `id_compra`, sugiere siguiente codigo y resume compras previas."""
    pref = "COM"
    with cursor_lectura() as cursor:
        cursor.execute("SELECT id_compra FROM compras WHERE id_compra LIKE %s", (f"{pref}%",))
        filas_codigos = cursor.fetchall()
        siguiente_num = _extraer_siguiente_secuencia(filas_codigos, "id_compra", pref)
        siguiente_codigo = f"{pref}{siguiente_num:06d}"

        codigo_verificar = id_compra.strip().upper() if isinstance(id_compra, str) and id_compra.strip() else None
        disponible = True
        if codigo_verificar:
            cursor.execute("SELECT 1 AS existe FROM compras WHERE id_compra = %s LIMIT 1", (codigo_verificar,))
            disponible = cursor.fetchone() is None

        compras_previas = 0
        ultima_compra = None
        prov_limpio = proveedor_documento.strip() if isinstance(proveedor_documento, str) and proveedor_documento.strip() else None
        item_limpio = id_codigo_item.strip() if isinstance(id_codigo_item, str) and id_codigo_item.strip() else None
        nit_limpio = nit_empresa.strip() if isinstance(nit_empresa, str) and nit_empresa.strip() else None

        if prov_limpio or item_limpio:
            condiciones = []
            params: list[object] = []
            join_sql = ""
            if nit_limpio:
                condiciones.append("c.nit_empresa = %s")
                params.append(nit_limpio)
            if prov_limpio:
                condiciones.append("c.proveedor_documento = %s")
                params.append(prov_limpio)
            if item_limpio:
                join_sql = "INNER JOIN elementos_factura_compra e ON e.id_compra = c.id_compra"
                condiciones.append("e.id_codigo_item = %s")
                params.append(item_limpio)

            where_sql = f"WHERE {' AND '.join(condiciones)}"
            cursor.execute(
                f"""
                SELECT COUNT(DISTINCT c.id_compra) AS total_previas,
                       MAX(c.id_compra) AS ultima_compra
                FROM compras c
                {join_sql}
                {where_sql}
                """,
                tuple(params),
            )
            resumen = cursor.fetchone()
            if isinstance(resumen, dict):
                compras_previas = int(resumen.get("total_previas") or 0)
                ultima_compra = resumen.get("ultima_compra")
            elif isinstance(resumen, (list, tuple)) and len(resumen) >= 2:
                compras_previas = int(resumen[0] or 0)
                ultima_compra = resumen[1]

    return {
        "siguiente_codigo": siguiente_codigo,
        "codigo_verificado": codigo_verificar or siguiente_codigo,
        "disponible": disponible,
        "compras_previas": compras_previas,
        "ultima_compra": ultima_compra,
    }


def registrar_abono_credito(
    id_compra: str,
    nuevo_saldo_pagado: Decimal,
    metodo_pago: str | None,
    autorizado_por: str,
) -> bool:
    sql = """
        UPDATE compras
        SET saldo_credito_pagado = %s,
            metodo_pago = COALESCE(%s, metodo_pago),
            autorizado_por = %s
        WHERE id_compra = %s
    """
    with transaccion() as cursor:
        cursor.execute(
            sql,
            (nuevo_saldo_pagado, metodo_pago, autorizado_por.strip(), id_compra.strip()),
        )
        return cursor.rowcount > 0

