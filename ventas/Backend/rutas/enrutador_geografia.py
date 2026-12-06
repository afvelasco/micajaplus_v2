from rutas.base_http import ContextoPeticion, EnrutadorHTTP, obtener_conexion

enrutador_geografia = EnrutadorHTTP()


@enrutador_geografia.ruta("GET", "/api/v1/ventas/departamentos-ciudades")
def listar_departamentos_ciudades(ctx: ContextoPeticion) -> dict:
    departamento = str(ctx.query.get("departamento", "")).strip()
    conn = obtener_conexion()
    cursor = conn.cursor(dictionary=True)
    try:
        if departamento:
            cursor.execute(
                """
                SELECT ciudad
                FROM deptos_ciudades
                WHERE departamento = %s
                ORDER BY ciudad
                """,
                (departamento,),
            )
            return {
                "ok": True,
                "codigo": 200,
                "ciudades": [fila["ciudad"] for fila in cursor.fetchall()],
            }

        cursor.execute(
            """
            SELECT DISTINCT departamento
            FROM deptos_ciudades
            ORDER BY departamento
            """
        )
        return {
            "ok": True,
            "codigo": 200,
            "departamentos": [fila["departamento"] for fila in cursor.fetchall()],
        }
    finally:
        cursor.close()
        conn.close()
