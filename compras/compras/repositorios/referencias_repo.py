from decimal import Decimal
from .base_repositorio import cursor_lectura, normalizar_paginacion


def existe_empresa_activa(nit: str) -> bool:
    if not isinstance(nit, str) or not (1 <= len(nit.strip()) <= 11):
        return False

    sql = "SELECT 1 FROM empresas WHERE nit = %s AND estado = 'ACTIVO' LIMIT 1"
    with cursor_lectura() as cursor:
        cursor.execute(sql, (nit.strip(),))
        return cursor.fetchone() is not None


def obtener_nit_empresa_predeterminada() -> str | None:
    sql = "SELECT nit FROM empresas WHERE estado = 'ACTIVO' ORDER BY nit ASC LIMIT 1"
    with cursor_lectura() as cursor:
        cursor.execute(sql)
        fila = cursor.fetchone()
        return str(fila["nit"]) if fila and fila.get("nit") else None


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


def listar_subcuentas_puc(busqueda: str | None = None, limite: int = 50) -> list[dict]:
    lim, _ = normalizar_paginacion(limite, 0)
    if isinstance(busqueda, str) and busqueda.strip():
        patron = f"%{busqueda.strip()}%"
        sql = """
            SELECT cod_subcuenta, cod_cuenta, descripcion_subcuenta
            FROM subcuenta_puc
            WHERE estado = 'ACTIVO'
              AND (cod_subcuenta LIKE %s OR cod_cuenta LIKE %s OR descripcion_subcuenta LIKE %s)
            ORDER BY cod_subcuenta ASC
            LIMIT %s
        """
        params = (patron, patron, patron, lim)
    else:
        sql = """
            SELECT cod_subcuenta, cod_cuenta, descripcion_subcuenta
            FROM subcuenta_puc
            WHERE estado = 'ACTIVO'
            ORDER BY cod_subcuenta ASC
            LIMIT %s
        """
        params = (lim,)

    with cursor_lectura() as cursor:
        cursor.execute(sql, params)
        return cursor.fetchall()


def listar_ciudades_dane(busqueda: str | None = None, limite: int = 200) -> list[dict]:
    lim = max(1, min(int(limite or 200), 1200))
    if isinstance(busqueda, str) and busqueda.strip():
        patron = f"%{busqueda.strip()}%"
        sql = """
            SELECT departamento, ciudad, codigo_dane
            FROM deptos_ciudades
            WHERE ciudad LIKE %s OR departamento LIKE %s OR codigo_dane LIKE %s
            ORDER BY departamento ASC, ciudad ASC
            LIMIT %s
        """
        params = (patron, patron, patron, lim)
    else:
        sql = """
            SELECT departamento, ciudad, codigo_dane
            FROM deptos_ciudades
            ORDER BY departamento ASC, ciudad ASC
            LIMIT %s
        """
        params = (lim,)

    with cursor_lectura() as cursor:
        cursor.execute(sql, params)
        return cursor.fetchall()


def resolver_ubicacion_dane(
    ciudad: str,
    departamento: str | None = None,
    codigo_dane: str | None = None,
) -> dict | None:
    ciudad_limpia = (ciudad or "").strip()
    depto_limpio = (departamento or "").strip()
    dane_limpio = (codigo_dane or "").strip()

    with cursor_lectura() as cursor:
        if dane_limpio and depto_limpio and ciudad_limpia:
            cursor.execute(
                """
                SELECT departamento, ciudad, codigo_dane
                FROM deptos_ciudades
                WHERE departamento = %s AND ciudad = %s AND codigo_dane = %s
                LIMIT 1
                """,
                (depto_limpio, ciudad_limpia, dane_limpio),
            )
            fila = cursor.fetchone()
            if fila:
                return fila

        if depto_limpio and ciudad_limpia:
            cursor.execute(
                """
                SELECT departamento, ciudad, codigo_dane
                FROM deptos_ciudades
                WHERE LOWER(departamento) = LOWER(%s) AND LOWER(ciudad) = LOWER(%s)
                LIMIT 1
                """,
                (depto_limpio, ciudad_limpia),
            )
            fila = cursor.fetchone()
            if fila:
                return fila

        if ciudad_limpia:
            cursor.execute(
                """
                SELECT departamento, ciudad, codigo_dane
                FROM deptos_ciudades
                WHERE LOWER(ciudad) = LOWER(%s)
                ORDER BY departamento ASC
                LIMIT 1
                """,
                (ciudad_limpia,),
            )
            return cursor.fetchone()

    return None


def listar_ivas_activos() -> list[dict]:
    sql = """
        SELECT id_iva, nombre, porcentaje
        FROM iva
        WHERE estado = 'ACTIVO'
        ORDER BY porcentaje DESC
    """
    with cursor_lectura() as cursor:
        cursor.execute(sql)
        return cursor.fetchall()


def resolver_iva_aplicable(
    id_iva: str | None = None,
    porcentaje: Decimal | None = None,
) -> dict | None:
    with cursor_lectura() as cursor:
        if isinstance(id_iva, str) and id_iva.strip():
            cursor.execute(
                """
                SELECT id_iva, nombre, porcentaje
                FROM iva
                WHERE id_iva = %s AND estado = 'ACTIVO'
                LIMIT 1
                """,
                (id_iva.strip(),),
            )
            fila = cursor.fetchone()
            if fila:
                return fila

        if porcentaje is not None:
            valor = Decimal(str(porcentaje))
            candidatos = {valor, (valor * Decimal("100")).quantize(Decimal("0.0001"))}
            if valor > Decimal("1"):
                candidatos.add((valor / Decimal("100")).quantize(Decimal("0.0001")))
            placeholders = ", ".join(["%s"] * len(candidatos))
            cursor.execute(
                f"""
                SELECT id_iva, nombre, porcentaje
                FROM iva
                WHERE estado = 'ACTIVO' AND porcentaje IN ({placeholders})
                LIMIT 1
                """,
                tuple(candidatos),
            )
            fila = cursor.fetchone()
            if fila:
                return fila

        cursor.execute(
            """
            SELECT id_iva, nombre, porcentaje
            FROM iva
            WHERE estado = 'ACTIVO'
            ORDER BY porcentaje ASC
            LIMIT 1
            """
        )
        return cursor.fetchone()
