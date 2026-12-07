from .base_repositorio import cursor_lectura


def existe_empresa_activa(nit: str) -> bool:
    if not isinstance(nit, str) or not (1 <= len(nit.strip()) <= 11):
        return False

    sql = "SELECT 1 FROM empresas WHERE nit = %s AND estado = 'ACTIVO' LIMIT 1"
    with cursor_lectura() as cursor:
        cursor.execute(sql, (nit.strip(),))
        return cursor.fetchone() is not None


def obtener_subcuenta_puc(subcuenta: str) -> dict | None:
    """Retorna cod_subcuenta, cod_cuenta y descripcion de una subcuenta PUC ACTIVA."""
    if not isinstance(subcuenta, str) or not (1 <= len(subcuenta.strip()) <= 6):
        return None

    sql = """
        SELECT cod_subcuenta, cod_cuenta, descripcion_subcuenta
        FROM subcuenta_puc
        WHERE cod_subcuenta = %s AND estado = 'ACTIVO'
        LIMIT 1
    """
    with cursor_lectura() as cursor:
        cursor.execute(sql, (subcuenta.strip(),))
        return cursor.fetchone()


def existe_subcuenta_puc(subcuenta: str) -> bool:
    return obtener_subcuenta_puc(subcuenta) is not None

