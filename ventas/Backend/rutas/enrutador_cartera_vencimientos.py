from rutas.base_http import (
    ContextoPeticion,
    EnrutadorHTTP,
    obtener_conexion,
    validar_sesion_agw,
)

enrutador_cartera_vencimientos = EnrutadorHTTP()


@enrutador_cartera_vencimientos.ruta("GET", "/api/v1/ventas/cartera-vencimientos")
def obtener_cartera_vencimientos(ctx: ContextoPeticion) -> dict:
    sesion = validar_sesion_agw(ctx, "ventas", requerir_nit=True)
    conn = obtener_conexion()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT
                v.id_venta, v.fecha, v.fecha_vencimiento,
                DATEDIFF(v.fecha_vencimiento, CURDATE()) AS dias_para_vencer,
                c.numero_identificacion, c.nombre_cliente, c.telefono_cliente, c.email,
                v.total_venta, v.autorizado_por
            FROM ventas v
            INNER JOIN clientes c
                ON v.id_cliente = c.numero_identificacion
                AND v.nit_empresa = c.nit_empresa
            WHERE v.nit_empresa = %s AND v.forma_pago = 'CREDITO'
            ORDER BY v.fecha_vencimiento ASC
        """, (sesion["nit_empresa"],))
        cartera = cursor.fetchall()
        return {
            "ok": True,
            "codigo": 200,
            "nit_empresa": sesion["nit_empresa"],
            "total_facturas_credito": len(cartera),
            "cartera": cartera,
        }
    finally:
        cursor.close()
        conn.close()