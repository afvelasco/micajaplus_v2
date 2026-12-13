from rutas.base_http import (
    ContextoPeticion,
    EnrutadorHTTP,
    ErrorHTTP,
    obtener_conexion,
    validar_sesion_agw,
)

enrutador_catalogo_puc = EnrutadorHTTP()


@enrutador_catalogo_puc.ruta("GET", "/api/v1/ventas/subcuentas-puc")
def listar_subcuentas_puc(ctx: ContextoPeticion) -> dict:
    validar_sesion_agw(ctx, "ventas", requerir_nit=False)
    filtro = str(ctx.query.get("busqueda", "")).strip()
    clase = str(ctx.query.get("clase", "")).strip()
    if clase and (len(clase) != 1 or clase not in "123456789"):
        raise ErrorHTTP("La clase PUC no es válida.", 400)

    conn = obtener_conexion()
    cursor = conn.cursor(dictionary=True)
    try:
        condicion_clase = " AND cod_clase = %s" if clase else ""
        parametros = [filtro, f"%{filtro}%", f"%{filtro}%"]
        if clase:
            parametros.append(clase)
        limite = 1000 if clase else 100
        cursor.execute("""
            SELECT cod_subcuenta AS codigo_subcuenta,
                   descripcion_subcuenta AS nombre_subcuenta,
                   estado
            FROM subcuenta_puc
            WHERE estado = 'ACTIVO'
            AND (%s = '' OR cod_subcuenta LIKE %s OR descripcion_subcuenta LIKE %s)
        """ + condicion_clase + """
            ORDER BY cod_subcuenta ASC
            LIMIT %s
        """, tuple(parametros + [limite]))
        subcuentas = cursor.fetchall()
        return {"ok": True, "codigo": 200, "subcuentas": subcuentas}
    finally:
        cursor.close()
        conn.close()