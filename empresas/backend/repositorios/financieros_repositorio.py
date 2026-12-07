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


def consultar_movimientos_por_puc(f: FiltrosReporte, clases: tuple[str, ...]) -> list[dict]:
    cond_v = ["v.nit_empresa = %s", "v.subcuenta IS NOT NULL"]
    params_v: list = [f.nit]
    cond_c = ["c.nit_empresa = %s", "COALESCE(ec.subcuenta, c.subcuenta) IS NOT NULL"]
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

    placeholders = ", ".join(["%s"] * len(clases))
    sql = f"""
        SELECT
            p.clase,
            p.descrip_clase,
            p.grupo,
            p.descrip_grupo,
            p.cuenta,
            p.descrip_cuenta,
            p.subcuenta,
            p.descrip_subc,
            SUM(mov.valor) AS saldo
        FROM (
            SELECT
                v.subcuenta AS subcuenta,
                v.total_venta AS valor
            FROM ventas v
            WHERE {' AND '.join(cond_v)}

            UNION ALL

            SELECT
                COALESCE(ec.subcuenta, c.subcuenta) AS subcuenta,
                COALESCE(ec.valor_neto, c.total_pagado) AS valor
            FROM compras c
            LEFT JOIN elementos_factura_compra ec ON ec.id_compra = c.id_compra
            WHERE {' AND '.join(cond_c)}
        ) mov
        INNER JOIN puc p ON p.subcuenta = mov.subcuenta
        WHERE p.descrip_clase IN ({placeholders})
        GROUP BY
            p.clase, p.descrip_clase, p.grupo, p.descrip_grupo,
            p.cuenta, p.descrip_cuenta, p.subcuenta, p.descrip_subc
        ORDER BY p.subcuenta ASC
    """
    return _ejecutar_consulta(sql, params_v + params_c + list(clases))


def consultar_saldos_iniciales_empresa(nit: str) -> dict | None:
    sql = """
        SELECT id_saldo_inicial, fecha_apertura, total_debitos, total_creditos, estado
        FROM saldos_iniciales
        WHERE nit = %s AND estado = 'ACTIVO'
        ORDER BY fecha_apertura DESC
        LIMIT 1
    """
    filas = _ejecutar_consulta(sql, [nit.strip()])
    return filas[0] if filas else None