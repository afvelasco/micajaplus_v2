from functools import wraps

try:
    from mysql.connector import Error as MySQLError
except ImportError:
    class MySQLError(Exception):
        pass


def capturar_errores_compras(funcion):
    """Traduce errores de validacion y MySQL a respuestas JSON estandar."""

    @wraps(funcion)
    def envoltura(*args, **kwargs):
        try:
            return funcion(*args, **kwargs)
        except ValueError as err:
            return {"ok": False, "codigo": 400, "error": str(err)}
        except MySQLError as err:
            errno = getattr(err, "errno", None)
            if errno == 1062:
                return {
                    "ok": False,
                    "codigo": 409,
                    "error": "Registro duplicado: ya existe un registro con ese identificador.",
                }
            if errno == 1452:
                return {
                    "ok": False,
                    "codigo": 409,
                    "error": "Referencia invalida: verifique que las llaves foraneas existan.",
                }
            return {
                "ok": False,
                "codigo": 500,
                "error": "Error interno al procesar la operacion en base de datos.",
            }

    return envoltura

