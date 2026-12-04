from rutas.base_http import (
    ContextoPeticion,
    EnrutadorHTTP,
    obtener_conexion,
    validar_sesion_agw,
)

enrutador_catalogo_puc = EnrutadorHTTP()


@enrutador_catalogo_puc.ruta("GET", "/api/v1/ventas/subcuentas-puc")
def listar_subcuentas_puc(ctx: ContextoPeticion) -> dict:
    validar_sesion_agw(ctx, "ventas", requerir_nit=False)
    filtro = str(ctx.query.get("busqueda", "")).strip()

    conn = obtener_conexion()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT codigo_subcuenta, nombre_subcuenta, estado
            FROM puc_subcuentas
            WHERE estado = 'ACTIVO'
            AND (%s = '' OR codigo_subcuenta LIKE %s OR nombre_subcuenta LIKE %s)
            ORDER BY codigo_subcuenta ASC
            LIMIT 100
        """, (filtro, f"%{filtro}%", f"%{filtro}%"))
        subcuentas = cursor.fetchall()
        return {"ok": True, "codigo": 200, "subcuentas": subcuentas}
    finally:
        cursor.close()
        conn.close()