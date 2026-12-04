from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from mysql.connector import Error as MySQLError

from rutas.base_http import (
    ContextoPeticion,
    EnrutadorHTTP,
    ErrorHTTP,
    generar_consecutivo_9_chars,
    obtener_conexion,
    validar_sesion_agw,
)

enrutador_notas_contables_venta = EnrutadorHTTP()
TIPOS_NOTA_VALIDOS = ("CREDITO", "DEBITO")


@enrutador_notas_contables_venta.ruta("POST", "/api/v1/ventas/{id_venta}/notas-contables")
def crear_nota_contable(ctx: ContextoPeticion) -> dict:
    sesion = validar_sesion_agw(ctx, "ventas", requerir_nit=True)
    id_venta = ctx.params["id_venta"]
    data = ctx.body

    tipo_nota = str(data.get("tipo_nota", "")).strip().upper()
    if tipo_nota not in TIPOS_NOTA_VALIDOS:
        raise ErrorHTTP("El campo 'tipo_nota' debe ser 'CREDITO' o 'DEBITO'.", 400)

    try:
        valor_mod = Decimal(str(data.get("valor_modificacion", "0"))).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        if valor_mod <= Decimal("0.00"):
            raise ErrorHTTP("El 'valor_modificacion' debe ser mayor a 0.00.", 400)
    except InvalidOperation as err:
        raise ErrorHTTP("Formato numérico inválido en 'valor_modificacion'.", 400) from err

    conn = obtener_conexion()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT id_venta, total_venta FROM ventas WHERE id_venta = %s AND nit_empresa = %s LIMIT 1",
            (id_venta, sesion["nit_empresa"]),
        )
        venta = cursor.fetchone()
        if not venta:
            raise ErrorHTTP(f"La venta '{id_venta}' no existe en esta empresa.", 404)

        if tipo_nota == "CREDITO" and valor_mod > Decimal(str(venta["total_venta"])):
            raise ErrorHTTP(
                f"La nota crédito ({valor_mod}) supera el total de la venta ({venta['total_venta']}).", 400
            )

        id_nota = generar_consecutivo_9_chars(cursor, "notas_contables", "id_nota", "NC")
        cursor.execute("""
            INSERT INTO notas_contables (
                id_nota, id_venta, id_compra, tipo_nota,
                valor_modificacion, fecha, autorizado_por
            ) VALUES (%s, %s, NULL, %s, %s, CURDATE(), %s)
        """, (id_nota, id_venta, tipo_nota, str(valor_mod), sesion["autorizado_por"]))
        conn.commit()

        return {
            "ok": True,
            "codigo": 201,
            "mensaje": f"Nota {tipo_nota} registrada exitosamente.",
            "id_nota": id_nota,
            "id_venta": id_venta,
            "valor_modificacion": str(valor_mod),
        }
    except ErrorHTTP:
        conn.rollback()
        raise
    except MySQLError as err_sql:
        conn.rollback()
        raise ErrorHTTP(f"Error SQL: {err_sql.msg}", 400) from err_sql
    finally:
        cursor.close()
        conn.close()


@enrutador_notas_contables_venta.ruta("GET", "/api/v1/ventas/{id_venta}/notas-contables")
def listar_notas_por_venta(ctx: ContextoPeticion) -> dict:
    validar_sesion_agw(ctx, "ventas", requerir_nit=False)
    id_venta = ctx.params["id_venta"]

    conn = obtener_conexion()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT id_nota, id_venta, tipo_nota, valor_modificacion, fecha, marca_tiempo, autorizado_por
            FROM notas_contables
            WHERE id_venta = %s
            ORDER BY marca_tiempo DESC
        """, (id_venta,))
        notas = cursor.fetchall()
        return {"ok": True, "codigo": 200, "id_venta": id_venta, "notas": notas}
    finally:
        cursor.close()
        conn.close()