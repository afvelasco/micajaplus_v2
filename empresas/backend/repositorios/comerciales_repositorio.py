from configuracion.conexion_base_datos import obtener_conexion_base_datos as obtener_conexion
from modelos.filtros_modelo import FiltrosReporte


def _ejecutar_consulta(sql: str, parametros: list) -> list[dict]:
    conn = obtener_conexion()
    cursor = None
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(sql, tuple(parametros))
        return cursor.fetchall()
    finally:
        if cursor is not None:
            cursor.close()
        conn.close()


def consultar_ventas(f: FiltrosReporte) -> list[dict]:
    condiciones = ["v.nit_empresa = %s"]
    params: list = [f.nit]

    if f.fecha_inicio:
        condiciones.append("v.fecha >= %s")
        params.append(f.fecha_inicio)
    if f.fecha_fin:
        condiciones.append("v.fecha <= %s")
        params.append(f.fecha_fin)
    if f.tercero:
        condiciones.append("(c.numero_identificacion LIKE %s OR c.nombre_cliente LIKE %s)")
        like = f"%{f.tercero}%"
        params.extend([like, like])
    if f.producto:
        condiciones.append("(p.codigo_item LIKE %s OR p.nombre_pro_ser LIKE %s)")
        like = f"%{f.producto}%"
        params.extend([like, like])
    if f.numero_documento:
        condiciones.append("v.id_venta LIKE %s")
        params.append(f"%{f.numero_documento}%")
    if f.estado == "PAGADA":
        condiciones.append("v.forma_pago = 'CONTADO'")
    elif f.estado == "PENDIENTE":
        condiciones.append("v.forma_pago = 'CREDITO'")
    elif f.estado == "ANULADA":
        return []

    sql = f"""
        SELECT
            v.id_venta AS numero_documento,
            v.fecha AS fecha_operacion,
            c.numero_identificacion AS tercero_id,
            c.nombre_cliente AS tercero_nombre,
            p.codigo_item AS codigo_producto,
            p.nombre_pro_ser AS producto,
            COALESCE(ev.cantidad_items, 0) AS cantidad,
            COALESCE(ev.precio_unitario, 0) AS valor_unitario,
            COALESCE(ev.monto_subtotal, v.total_venta) AS subtotal,
            COALESCE(ev.descuento, v.descuento, 0) AS descuento,
            COALESCE(v.anticipo_iva, 0) AS impuesto,
            v.total_venta AS total,
            v.medio_pago,
            CASE WHEN v.forma_pago = 'CONTADO' THEN 'PAGADA' ELSE 'PENDIENTE' END AS estado
        FROM ventas v
        INNER JOIN clientes c ON c.numero_identificacion = v.id_cliente
        LEFT JOIN elementos_factura_venta ev ON ev.id_venta = v.id_venta
        LEFT JOIN venta_producto_servicio p ON p.codigo_item = ev.codigo_item
        WHERE {' AND '.join(condiciones)}
        ORDER BY v.fecha DESC, v.id_venta DESC
    """
    return _ejecutar_consulta(sql, params)


def consultar_compras(f: FiltrosReporte) -> list[dict]:
    condiciones = ["c.nit_empresa = %s"]
    params: list = [f.nit]

    if f.fecha_inicio:
        condiciones.append("c.fecha_emision >= %s")
        params.append(f.fecha_inicio)
    if f.fecha_fin:
        condiciones.append("c.fecha_emision <= %s")
        params.append(f.fecha_fin)
    if f.tercero:
        condiciones.append("(pr.numero_documento LIKE %s OR pr.nombre_empresa_proveedor LIKE %s)")
        like = f"%{f.tercero}%"
        params.extend([like, like])
    if f.producto:
        condiciones.append("(ps.id_codigo_item LIKE %s OR ps.nombre_pro_ser LIKE %s)")
        like = f"%{f.producto}%"
        params.extend([like, like])
    if f.numero_documento:
        condiciones.append("c.id_compra LIKE %s")
        params.append(f"%{f.numero_documento}%")
    if f.estado == "PAGADA":
        condiciones.append("(c.forma_pago = 'CONTADO' OR c.saldo_credito_pagado >= c.total_pagado)")
    elif f.estado == "PENDIENTE":
        condiciones.append("(c.forma_pago = 'CREDITO' AND c.saldo_credito_pagado < c.total_pagado)")
    elif f.estado == "ANULADA":
        return []

    sql = f"""
        SELECT
            c.id_compra AS numero_documento,
            c.fecha_emision AS fecha_operacion,
            pr.numero_documento AS tercero_id,
            pr.nombre_empresa_proveedor AS tercero_nombre,
            ps.id_codigo_item AS codigo_producto,
            ps.nombre_pro_ser AS producto,
            COALESCE(ec.cantidad_item, 0) AS cantidad,
            COALESCE(ec.valor_unitario, 0) AS valor_unitario,
            COALESCE(ec.valor_bruto, c.total_pagado) AS subtotal,
            COALESCE(ps.descuento, 0) AS descuento,
            COALESCE(c.monto_prod_iva, 0) AS impuesto,
            COALESCE(ec.valor_neto, c.total_pagado) AS total,
            c.metodo_pago AS medio_pago,
            CASE
                WHEN c.forma_pago = 'CONTADO' OR c.saldo_credito_pagado >= c.total_pagado THEN 'PAGADA'
                ELSE 'PENDIENTE'
            END AS estado
        FROM compras c
        INNER JOIN proveedores pr ON pr.numero_documento = c.proveedor_documento
        LEFT JOIN elementos_factura_compra ec ON ec.id_compra = c.id_compra
        LEFT JOIN compra_productos_servicios ps ON ps.id_codigo_item = ec.id_codigo_item
        WHERE {' AND '.join(condiciones)}
        ORDER BY c.fecha_emision DESC, c.id_compra DESC
    """
    return _ejecutar_consulta(sql, params)


def consultar_ingresos_egresos(f: FiltrosReporte) -> list[dict]:
    cond_v = ["v.nit_empresa = %s"]
    params_v: list = [f.nit]
    cond_c = ["c.nit_empresa = %s"]
    params_c: list = [f.nit]

    if f.fecha_inicio:
        cond_v.append("v.fecha >= %s")
        params_v.append(f.fecha_inicio)
        cond_c.append("c.fecha_emision >= %s")
        params_c.append(f.fecha_inicio)
    if f.fecha_fin:
        cond_v.append("v.fecha <= %s")
        params_v.append(f.fecha_fin)
        cond_c.append("c.fecha_emision <= %s")
        params_c.append(f.fecha_fin)
    if f.numero_documento:
        like = f"%{f.numero_documento}%"
        cond_v.append("v.id_venta LIKE %s")
        params_v.append(like)
        cond_c.append("c.id_compra LIKE %s")
        params_c.append(like)

    partes = []
    params: list = []

    if f.tipo_operacion in (None, "INGRESO", "VENTA"):
        partes.append(f"""
            SELECT
                'INGRESO' AS tipo_operacion,
                v.id_venta AS numero_documento,
                v.fecha AS fecha_operacion,
                c.numero_identificacion AS tercero_id,
                c.nombre_cliente AS tercero_nombre,
                CONCAT('Venta ', v.id_venta) AS concepto,
                v.medio_pago,
                v.total_venta AS valor,
                CASE WHEN v.forma_pago = 'CONTADO' THEN 'PAGADA' ELSE 'PENDIENTE' END AS estado
            FROM ventas v
            INNER JOIN clientes c ON c.numero_identificacion = v.id_cliente
            WHERE {' AND '.join(cond_v)}
        """)
        params.extend(params_v)

    if f.tipo_operacion in (None, "EGRESO", "COMPRA"):
        partes.append(f"""
            SELECT
                'EGRESO' AS tipo_operacion,
                c.id_compra AS numero_documento,
                c.fecha_emision AS fecha_operacion,
                pr.numero_documento AS tercero_id,
                pr.nombre_empresa_proveedor AS tercero_nombre,
                CONCAT('Compra ', c.id_compra) AS concepto,
                COALESCE(c.metodo_pago, 'NO_DEFINIDO') AS medio_pago,
                c.total_pagado AS valor,
                CASE
                    WHEN c.forma_pago = 'CONTADO' OR c.saldo_credito_pagado >= c.total_pagado THEN 'PAGADA'
                    ELSE 'PENDIENTE'
                END AS estado
            FROM compras c
            INNER JOIN proveedores pr ON pr.numero_documento = c.proveedor_documento
            WHERE {' AND '.join(cond_c)}
        """)
        params.extend(params_c)

    if not partes:
        return []

    sql = f"SELECT * FROM ({' UNION ALL '.join(partes)}) mov ORDER BY fecha_operacion DESC, numero_documento DESC"
    return _ejecutar_consulta(sql, params)


def consultar_cartera(f: FiltrosReporte) -> list[dict]:
    condiciones = ["v.nit_empresa = %s", "v.forma_pago = 'CREDITO'"]
    params: list = [f.nit]

    if f.fecha_inicio:
        condiciones.append("v.fecha >= %s")
        params.append(f.fecha_inicio)
    if f.fecha_fin:
        condiciones.append("v.fecha <= %s")
        params.append(f.fecha_fin)
    if f.tercero:
        like = f"%{f.tercero}%"
        condiciones.append("(c.numero_identificacion LIKE %s OR c.nombre_cliente LIKE %s)")
        params.extend([like, like])
    if f.numero_documento:
        condiciones.append("v.id_venta LIKE %s")
        params.append(f"%{f.numero_documento}%")

    sql = f"""
        SELECT
            v.id_venta AS numero_documento,
            v.fecha AS fecha_emision,
            v.fecha_vencimiento,
            GREATEST(DATEDIFF(CURDATE(), v.fecha_vencimiento), 0) AS dias_vencidos,
            c.numero_identificacion AS cliente_id,
            c.nombre_cliente AS cliente_nombre,
            v.total_venta AS saldo_pendiente,
            'PENDIENTE' AS estado
        FROM ventas v
        INNER JOIN clientes c ON c.numero_identificacion = v.id_cliente
        WHERE {' AND '.join(condiciones)}
        ORDER BY v.fecha_vencimiento ASC
    """
    return _ejecutar_consulta(sql, params)


def consultar_cuentas_por_pagar(f: FiltrosReporte) -> list[dict]:
    condiciones = [
        "c.nit_empresa = %s",
        "c.forma_pago = 'CREDITO'",
        "c.saldo_credito_pagado < c.total_pagado",
    ]
    params: list = [f.nit]

    if f.fecha_inicio:
        condiciones.append("c.fecha_emision >= %s")
        params.append(f.fecha_inicio)
    if f.fecha_fin:
        condiciones.append("c.fecha_emision <= %s")
        params.append(f.fecha_fin)
    if f.tercero:
        like = f"%{f.tercero}%"
        condiciones.append("(pr.numero_documento LIKE %s OR pr.nombre_empresa_proveedor LIKE %s)")
        params.extend([like, like])
    if f.numero_documento:
        condiciones.append("c.id_compra LIKE %s")
        params.append(f"%{f.numero_documento}%")

    sql = f"""
        SELECT
            c.id_compra AS numero_documento,
            c.fecha_emision,
            c.fecha_vencimiento,
            GREATEST(DATEDIFF(CURDATE(), COALESCE(c.fecha_vencimiento, c.fecha_emision)), 0) AS dias_vencidos,
            pr.numero_documento AS proveedor_id,
            pr.nombre_empresa_proveedor AS proveedor_nombre,
            c.total_pagado AS valor_total,
            c.saldo_credito_pagado AS valor_pagado,
            (c.total_pagado - c.saldo_credito_pagado) AS saldo_pendiente,
            'PENDIENTE' AS estado
        FROM compras c
        INNER JOIN proveedores pr ON pr.numero_documento = c.proveedor_documento
        WHERE {' AND '.join(condiciones)}
        ORDER BY c.fecha_vencimiento ASC
    """
    return _ejecutar_consulta(sql, params)


def consultar_inventarios(f: FiltrosReporte) -> list[dict]:
    cond_in = ["c.nit_empresa = %s"]
    params_in: list = [f.nit]
    cond_out = ["v.nit_empresa = %s"]
    params_out: list = [f.nit]

    if f.fecha_inicio:
        cond_in.append("c.fecha_emision >= %s")
        params_in.append(f.fecha_inicio)
        cond_out.append("v.fecha >= %s")
        params_out.append(f.fecha_inicio)
    if f.fecha_fin:
        cond_in.append("c.fecha_emision <= %s")
        params_in.append(f.fecha_fin)
        cond_out.append("v.fecha <= %s")
        params_out.append(f.fecha_fin)

    cond_prod = ""
    params_prod: list = []
    if f.producto:
        cond_prod = "WHERE mov.codigo_producto LIKE %s OR mov.producto LIKE %s"
        like = f"%{f.producto}%"
        params_prod.extend([like, like])

    sql = f"""
        SELECT
            mov.codigo_producto,
            MAX(mov.producto) AS producto,
            SUM(mov.entradas) AS total_entradas,
            SUM(mov.salidas) AS total_salidas,
            (SUM(mov.entradas) - SUM(mov.salidas)) AS existencias_disponibles
        FROM (
            SELECT
                ec.id_codigo_item AS codigo_producto,
                ps.nombre_pro_ser AS producto,
                COALESCE(ec.cantidad_item, 0) AS entradas,
                0 AS salidas
            FROM elementos_factura_compra ec
            INNER JOIN compras c ON c.id_compra = ec.id_compra
            INNER JOIN compra_productos_servicios ps ON ps.id_codigo_item = ec.id_codigo_item
            WHERE ps.tipo = 'PRODUCTO' AND {' AND '.join(cond_in)}

            UNION ALL

            SELECT
                ev.codigo_item AS codigo_producto,
                vps.nombre_pro_ser AS producto,
                0 AS entradas,
                COALESCE(ev.cantidad_items, 0) AS salidas
            FROM elementos_factura_venta ev
            INNER JOIN ventas v ON v.id_venta = ev.id_venta
            INNER JOIN venta_producto_servicio vps ON vps.codigo_item = ev.codigo_item
            WHERE vps.tipo = 'PRODUCTO' AND {' AND '.join(cond_out)}
        ) mov
        {cond_prod}
        GROUP BY mov.codigo_producto
        ORDER BY mov.codigo_producto ASC
    """
    return _ejecutar_consulta(sql, params_in + params_out + params_prod)