from contextlib import contextmanager
from compras import configuracion


@contextmanager
def cursor_lectura():
    """Context manager para consultas de lectura con cierre seguro de cursor y conexion."""
    conexion = configuracion.obtener_conexion()
    cursor = None
    try:
        cursor = conexion.cursor(dictionary=True)
        yield cursor
    finally:
        if cursor is not None:
            cursor.close()
        conexion.close()


@contextmanager
def transaccion():
    """Context manager transaccional con commit automatico y rollback ante errores."""
    conexion = configuracion.obtener_conexion()
    cursor = None
    try:
        cursor = conexion.cursor()
        yield cursor
        conexion.commit()
    except Exception:
        conexion.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        conexion.close()


def normalizar_paginacion(limite: int = 50, desplazamiento: int = 0) -> tuple[int, int]:
    """Acota limite y desplazamiento dentro de rangos seguros para consultas paginadas."""
    try:
        lim = int(limite)
    except (TypeError, ValueError):
        lim = 50
    try:
        desp = int(desplazamiento)
    except (TypeError, ValueError):
        desp = 0

    return max(1, min(lim, 200)), max(0, desp)

