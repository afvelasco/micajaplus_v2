from configuracion.conexion_base_datos import obtener_conexion_base_datos as obtener_conexion


def obtener_empresa_por_nit(nit: str) -> dict | None:
    sql = """
        SELECT nit, digito_verificacion, nombre_comercial, razon_social, estado
        FROM empresas
        WHERE nit = %s
        LIMIT 1
    """
    conn = obtener_conexion()
    cursor = None
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(sql, (nit.strip(),))
        return cursor.fetchone()
    finally:
        if cursor is not None:
            cursor.close()
        conn.close()