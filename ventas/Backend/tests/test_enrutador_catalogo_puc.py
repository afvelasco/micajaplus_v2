import importlib
import sys
from pathlib import Path

BACKEND_PATH = Path(__file__).resolve().parents[1]
MS04_PATH = BACKEND_PATH / "ms-04-ventas-facturacion"
EMPRESAS_BACKEND_PATH = BACKEND_PATH.parent.parent / "empresas" / "backend"
for path in (EMPRESAS_BACKEND_PATH, MS04_PATH, BACKEND_PATH):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from rutas.base_http import ContextoPeticion

rutas_puc = importlib.import_module("rutas.enrutador_catalogo_puc")


class CursorFalso:
    def __init__(self):
        self.query = None
        self.params = None
        self.closed = False

    def execute(self, query, params):
        self.query = query
        self.params = params

    def fetchall(self):
        return [
            {
                "codigo_subcuenta": "110505",
                "nombre_subcuenta": "Caja general",
                "estado": "ACTIVO",
            }
        ]

    def close(self):
        self.closed = True


class ConexionFalsa:
    def __init__(self, cursor):
        self.cursor_falso = cursor
        self.closed = False

    def cursor(self, **_kwargs):
        return self.cursor_falso

    def close(self):
        self.closed = True


def test_listar_puc_consulta_tabla_y_columnas_del_esquema(monkeypatch):
    cursor = CursorFalso()
    conexion = ConexionFalsa(cursor)
    monkeypatch.setattr(rutas_puc, "validar_sesion_agw", lambda *args, **kwargs: {})
    monkeypatch.setattr(rutas_puc, "obtener_conexion", lambda: conexion)
    contexto = ContextoPeticion(
        metodo="GET",
        ruta="/api/v1/ventas/subcuentas-puc",
        headers={},
        query={"busqueda": "caja"},
        body={},
    )

    respuesta = rutas_puc.listar_subcuentas_puc(contexto)

    assert respuesta["subcuentas"][0]["codigo_subcuenta"] == "110505"
    assert "FROM subcuenta_puc" in cursor.query
    assert "cod_subcuenta LIKE %s" in cursor.query
    assert cursor.params == ("caja", "%caja%", "%caja%")
    assert cursor.closed and conexion.closed
