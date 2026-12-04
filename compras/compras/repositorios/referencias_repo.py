from .base_repositorio import cursor_lectura


def existe_empresa_activa(nit: str) -> bool:
    if not isinstance(nit, str) or not (1 <= len(nit.strip()) <= 11):
        return False

    sql = "SELECT 1 FROM empresas WHERE nit = %s AND estado = 'ACTIVO' LIMIT 1"
    with cursor_lectura() as cursor:
        cursor.execute(sql, (nit.strip(),))
        return cursor.fetchone() is not None


def existe_subcuenta_puc(subcuenta: str) -> bool:
    if not isinstance(subcuenta, str) or not (1 <= len(subcuenta.strip()) <= 6):
        return False

    sql = "SELECT 1 FROM puc WHERE subcuenta = %s AND estado = 'ACTIVO' LIMIT 1"
    with cursor_lectura() as cursor:
        cursor.execute(sql, (subcuenta.strip(),))
        return cursor.fetchone() is not None

