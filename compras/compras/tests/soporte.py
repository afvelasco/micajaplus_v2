from http.server import ThreadingHTTPServer
import importlib
import json
import os
from pathlib import Path
import sys
import threading
import types
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

_RAIZ_BACKEND = str(Path(__file__).resolve().parents[2])
if _RAIZ_BACKEND not in sys.path:
    sys.path.insert(0, _RAIZ_BACKEND)

from compras.configuracion import cargar_variables_entorno  # noqa: E402

cargar_variables_entorno()
os.environ.setdefault("PEPPER_SERVIDOR", "pepper_de_prueba_unittest_micajaplus_2026")
os.environ.setdefault("TOKEN_SECRET_KEY", "clave_secreta_de_prueba_unittest_32bytes")

_RAIZ_USUARIOS_BACKEND = Path(__file__).resolve().parents[3] / "usuarios" / "backend"
if _RAIZ_USUARIOS_BACKEND.is_dir():
    _ruta_usuarios = str(_RAIZ_USUARIOS_BACKEND)
    if _ruta_usuarios not in sys.path:
        sys.path.insert(0, _ruta_usuarios)
    if "login" not in sys.modules:
        _login_pkg = types.ModuleType("login")
        _login_pkg.__path__ = [_ruta_usuarios]
        sys.modules["login"] = _login_pkg
        for _sub in ("seguridad", "servicios", "servidor_agw"):
            try:
                sys.modules[f"login.{_sub}"] = importlib.import_module(_sub)
            except Exception:
                pass


def instalar_stub_mysql() -> None:
    """Permite ejecutar pruebas unitarias aunque mysql-connector-python no este instalado."""
    if "mysql.connector" in sys.modules:
        return

    mysql_mod = types.ModuleType("mysql")
    connector_mod = types.ModuleType("mysql.connector")
    pooling_mod = types.ModuleType("mysql.connector.pooling")

    class _FakeMySQLError(Exception):
        pass

    class _FakePool:
        def __init__(self, *args, **kwargs):
            pass

        def get_connection(self):
            raise RuntimeError("Conexion real no disponible en pruebas unitarias.")

    pooling_mod.MySQLConnectionPool = _FakePool
    connector_mod.pooling = pooling_mod
    connector_mod.Error = _FakeMySQLError
    mysql_mod.connector = connector_mod
    sys.modules["mysql"] = mysql_mod
    sys.modules["mysql.connector"] = connector_mod
    sys.modules["mysql.connector.pooling"] = pooling_mod


def simular_agw_con_guardia(nits_autorizados: set[str] | None = None):
    """Simula /agw/verificar-acceso usando el guardia_agw real del proyecto."""
    from login.seguridad import verificar_acceso_modulo

    def _consultar(token: str, modulo: str, nit_empresa: str = "") -> dict:
        res = verificar_acceso_modulo(token, modulo)
        if not res.get("ok"):
            return res
        if nit_empresa and nits_autorizados is not None and nit_empresa not in nits_autorizados:
            return {
                "ok": False,
                "codigo": 403,
                "error": f"No tiene asignacion ACTIVA para operar en la empresa con NIT {nit_empresa}.",
                "redirigir_a": "/empresas",
            }
        return res

    return _consultar


def levantar_servidor_prueba(nombre: str, enrutador) -> tuple[ThreadingHTTPServer, int]:
    from compras.rutas import crear_manejador_http

    servidor = ThreadingHTTPServer(("127.0.0.1", 0), crear_manejador_http(nombre, enrutador))
    puerto = servidor.server_address[1]
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    return servidor, puerto


def peticion_json(
    puerto: int,
    metodo: str,
    ruta: str,
    cuerpo: dict | None = None,
    token: str = "",
) -> tuple[int, dict]:
    ruta_con_token = ruta
    cabeceras = {}
    if token:
        try:
            token.encode("latin-1")
            cabeceras["Authorization"] = f"Bearer {token}"
        except UnicodeEncodeError:
            separador = "&" if "?" in ruta_con_token else "?"
            ruta_con_token = f"{ruta_con_token}{separador}token={quote(token, safe='')}"

    url = f"http://127.0.0.1:{puerto}{ruta_con_token}"
    data = json.dumps(cuerpo).encode("utf-8") if cuerpo is not None else None
    if data is not None:
        cabeceras["Content-Type"] = "application/json"

    req = Request(url, data=data, headers=cabeceras, method=metodo)
    try:
        with urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except HTTPError as err:
        return err.code, json.loads(err.read().decode("utf-8"))
