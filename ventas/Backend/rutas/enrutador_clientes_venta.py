from urllib.parse import unquote

from mysql.connector import Error as MySQLError

from .base_http import (
    ContextoPeticion,
    EnrutadorHTTP,
    ErrorHTTP,
    obtener_conexion,
    validar_sesion_agw,
)

enrutador_clientes_venta = EnrutadorHTTP()

_COLUMNAS_CLIENTE = """
    tipo_identificacion, numero_identificacion, nombre_cliente,
    razon_social_sociedades, regimen_fiscal_tributario, pais,
    departamento, ciudad, direccion, telefono_cliente, email,
    representante_legal, telefono_representante_legal, estado,
    marca_tiempo, autorizado_por
"""


@enrutador_clientes_venta.ruta("GET", "/api/v1/ventas/clientes")
def listar_clientes(ctx: ContextoPeticion) -> dict:
    sesion = validar_sesion_agw(ctx, "ventas", requerir_nit=True)

    estado = str(ctx.query.get("estado", "ACTIVO")).strip().upper()
    if estado not in {"ACTIVO", "INACTIVO", "TODOS"}:
        raise ErrorHTTP("El estado de clientes no es válido.", 400)

    termino = str(ctx.query.get("termino", "")).strip()
    condiciones = ["nit_empresa = %s"]
    parametros: list[str] = [sesion["nit_empresa"]]
    if estado != "TODOS":
        condiciones.append("estado = %s")
        parametros.append(estado)
    if termino:
        condiciones.append(
            """
            (numero_identificacion LIKE %s OR nombre_cliente LIKE %s
             OR email LIKE %s OR ciudad LIKE %s OR departamento LIKE %s)
            """
        )
        patron = f"%{termino}%"
        parametros.extend([patron] * 5)

    consulta = f"""
        SELECT {_COLUMNAS_CLIENTE}
        FROM clientes
        {("WHERE " + " AND ".join(condiciones)) if condiciones else ""}
        ORDER BY marca_tiempo DESC, numero_identificacion ASC
    """
    conexion = obtener_conexion()
    cursor = None
    try:
        cursor = conexion.cursor(dictionary=True)
        cursor.execute(consulta, tuple(parametros))
        return {
            "ok": True,
            "codigo": 200,
            "clientes": cursor.fetchall(),
        }
    except MySQLError as error:
        raise ErrorHTTP("No fue posible consultar los clientes.", 503) from error
    finally:
        if cursor is not None:
            cursor.close()
        conexion.close()


@enrutador_clientes_venta.ruta("GET", "/api/v1/ventas/clientes/{documento}")
def obtener_cliente(ctx: ContextoPeticion) -> dict:
    sesion = validar_sesion_agw(ctx, "ventas", requerir_nit=True)
    documento = unquote(ctx.params["documento"]).strip()
    if not documento:
        raise ErrorHTTP("El documento del cliente es obligatorio.", 400)

    conexion = obtener_conexion()
    cursor = None
    try:
        cursor = conexion.cursor(dictionary=True)
        cursor.execute(
            f"""
            SELECT {_COLUMNAS_CLIENTE}
            FROM clientes
            WHERE nit_empresa = %s AND numero_identificacion = %s
            LIMIT 1
            """,
            (sesion["nit_empresa"], documento),
        )
        cliente = cursor.fetchone()
    except MySQLError as error:
        raise ErrorHTTP("No fue posible consultar el cliente.", 503) from error
    finally:
        if cursor is not None:
            cursor.close()
        conexion.close()

    if not cliente:
        raise ErrorHTTP("No se encontró el cliente solicitado.", 404)
    return {"ok": True, "codigo": 200, "cliente": cliente}
