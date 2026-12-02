from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import sys
import threading
import types
from urllib.error import HTTPError
from urllib.request import Request, urlopen

_RAIZ_BACKEND = str(Path(__file__).resolve().parents[2])
if _RAIZ_BACKEND not in sys.path:
    sys.path.insert(0, _RAIZ_BACKEND)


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
    url = f"http://127.0.0.1:{puerto}{ruta}"
    data = json.dumps(cuerpo).encode("utf-8") if cuerpo is not None else None
    cabeceras = {}
    if data is not None:
        cabeceras["Content-Type"] = "application/json"
    if token:
        cabeceras["Authorization"] = f"Bearer {token}"

    req = Request(url, data=data, headers=cabeceras, method=metodo)
    try:
        with urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except HTTPError as err:
        return err.code, json.loads(err.read().decode("utf-8"))
