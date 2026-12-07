import os
import threading
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

_DIR_COMPRAS_PKG = Path(__file__).resolve().parent.parent
_DIR_MODULO_COMPRAS = _DIR_COMPRAS_PKG.parent
_DIR_RAIZ_PROYECTO = _DIR_MODULO_COMPRAS.parent

_RUTAS_ENV_CANDIDATAS = (
    _DIR_MODULO_COMPRAS / ".env",
    _DIR_COMPRAS_PKG / ".env",
    _DIR_RAIZ_PROYECTO / "usuarios" / "backend" / ".env",
    _DIR_RAIZ_PROYECTO / "empresas" / "backend" / ".env",
    _DIR_RAIZ_PROYECTO / ".env",
)

_contexto_request = threading.local()
_lock_pool = threading.Lock()
_pools_por_config: dict[tuple, object] = {}


def _cargar_archivo_env_manual(ruta: Path) -> None:
    if not ruta.is_file():
        return
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        limpia = linea.strip()
        if not limpia or limpia.startswith("#") or "=" not in limpia:
            continue
        clave, _, valor = limpia.partition("=")
        clave = clave.strip()
        valor = valor.strip()
        if len(valor) >= 2 and ((valor[0] == '"' and valor[-1] == '"') or (valor[0] == "'" and valor[-1] == "'")):
            valor = valor[1:-1]
        if clave and clave not in os.environ:
            os.environ[clave] = valor


def cargar_variables_entorno() -> None:
    for ruta in _RUTAS_ENV_CANDIDATAS:
        if not ruta.is_file():
            continue
        if load_dotenv is not None:
            load_dotenv(ruta, override=False)
        else:
            _cargar_archivo_env_manual(ruta)


cargar_variables_entorno()


def _parametros_conexion() -> dict:
    cargar_variables_entorno()
    return {
        "host": os.getenv("DB_HOST", "127.0.0.1").strip() or "127.0.0.1",
        "port": int((os.getenv("DB_PORT", "3306") or "3306").strip()),
        "user": os.getenv("DB_USER", "root").strip() or "root",
        "password": os.getenv("DB_PASSWORD", ""),
        "database": os.getenv("DB_NAME", "micajaplus").strip() or "micajaplus",
        "charset": "utf8mb4",
        "collation": os.getenv("DB_COLLATION", "utf8mb4_general_ci").strip() or "utf8mb4_general_ci",
        "use_unicode": True,
        "connection_timeout": 15,
        "autocommit": False,
        "buffered": True,
    }


def _crear_conexion_directa():
    import mysql.connector

    return mysql.connector.connect(**_parametros_conexion())


def _obtener_conexion_pool():
    import mysql.connector.pooling

    params = _parametros_conexion()
    clave = (
        params["host"],
        params["port"],
        params["user"],
        params["database"],
        params["collation"],
    )
    pool = _pools_por_config.get(clave)
    if pool is None:
        with _lock_pool:
            pool = _pools_por_config.get(clave)
            if pool is None:
                try:
                    tamano = max(2, min(int(os.getenv("DB_POOL_SIZE", "10") or "10"), 32))
                except ValueError:
                    tamano = 10
                pool = mysql.connector.pooling.MySQLConnectionPool(
                    pool_name=f"compras_pool_{abs(hash(clave)) % 100000}",
                    pool_size=tamano,
                    pool_reset_session=True,
                    **params,
                )
                _pools_por_config[clave] = pool

    conn = pool.get_connection()
    if hasattr(conn, "autocommit"):
        conn.autocommit = False
    return conn


class _ConexionRequestProxy:
    def __init__(self, conexion_real):
        self._conn = conexion_real

    def cursor(self, *args, **kwargs):
        kwargs.setdefault("buffered", True)
        return self._conn.cursor(*args, **kwargs)

    def commit(self):
        return self._conn.commit()

    def rollback(self):
        return self._conn.rollback()

    def close(self):
        pass

    def cerrar_definitivamente(self):
        if self._conn is not None and self._conn.is_connected():
            self._conn.close()


def _adquirir_conexion():
    try:
        return _obtener_conexion_pool()
    except Exception:
        return _crear_conexion_directa()


def iniciar_conexion_request() -> None:
    cerrar_conexion_request()
    conexion_real = _adquirir_conexion()
    _contexto_request.conexion = _ConexionRequestProxy(conexion_real)


def obtener_conexion():
    conexion_actual = getattr(_contexto_request, "conexion", None)
    if conexion_actual is not None:
        return conexion_actual
    return _adquirir_conexion()


def cerrar_conexion_request() -> None:
    conexion_actual = getattr(_contexto_request, "conexion", None)
    if conexion_actual is not None:
        try:
            conexion_actual.cerrar_definitivamente()
        finally:
            _contexto_request.conexion = None
