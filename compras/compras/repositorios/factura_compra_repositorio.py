from datetime import date
from decimal import Decimal
from compras.modelos import CompraModelo, ESTADOS_COMPRA, FORMAS_PAGO_COMPRA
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
               p.nombre_empresa_proveedor AS nombre_proveedor
        FROM compras c
        INNER JOIN proveedores p ON c.proveedor_documento = p.numero_documento
        LEFT JOIN subcuenta_puc sp ON c.subcuenta = sp.cod_subcuenta
        WHERE c.id_compra = %s
        LIMIT 1
    """
    sql_elementos = """
        SELECT e.id_elemento_factura, e.id_compra, e.proveedor_documento,
               e.id_codigo_item, e.subcuenta, sp.cod_cuenta AS codigo_cuenta,
               e.cantidad_item, e.valor_unitario,
               e.descripcion_compra, e.valor_bruto, e.valor_neto,
               e.fecha_registro, e.autorizado_por
        FROM elementos_factura_compra e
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
               p.nombre_empresa_proveedor AS nombre_proveedor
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
            id_codigo_item, subcuenta, cantidad_item, valor_unitario,
            descripcion_compra, valor_bruto, valor_neto, autorizado_por
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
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
    params_elementos = [
        (
            elem.id_elemento_factura,
            elem.id_compra,
            elem.proveedor_documento,
            elem.id_codigo_item,
            elem.subcuenta,
            elem.cantidad_item,
            elem.valor_unitario,
            elem.descripcion_compra,
            elem.valor_bruto,
            elem.valor_neto,
            elem.autorizado_por,
        )
        for elem in compra.elementos
    ]

    with transaccion() as cursor:
        cursor.execute(sql_compra, params_compra)
        cursor.executemany(sql_elemento, params_elementos)
        return True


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

