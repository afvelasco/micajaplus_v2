import importlib
import sys
from pathlib import Path

import pytest

BACKEND_PATH = Path(__file__).resolve().parents[1]
MS04_PATH = BACKEND_PATH / "ms-04-ventas-facturacion"
EMPRESAS_BACKEND_PATH = BACKEND_PATH.parent.parent / "empresas" / "backend"
for path in (EMPRESAS_BACKEND_PATH, MS04_PATH, BACKEND_PATH):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from rutas.base_http import ContextoPeticion, ErrorHTTP
import rutas.base_http as modulo_base_http

modulo_clientes = importlib.import_module("rutas.enrutador_clientes_venta")
enrutador_clientes_venta = modulo_clientes.enrutador_clientes_venta


class CursorFalso:
    def __init__(self, rows):
        self.rows = rows
        self.query = None
        self.params = None

    def execute(self, query, params=()):
        self.query = query
        self.params = params

    def fetchall(self):
        return self.rows

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def close(self):
        pass


class ConexionFalsa:
    def __init__(self, cursor):
        self.cursor_falso = cursor
        self.closed = False

    def cursor(self, **_kwargs):
        return self.cursor_falso

    def close(self):
        self.closed = True


@pytest.fixture(autouse=True)
def sesion_valida(monkeypatch):
    monkeypatch.setattr(
        modulo_clientes,
        "validar_sesion_agw",
        lambda *_args, **_kwargs: {"nit_empresa": "900100001"},
    )


def test_listar_clientes_filtra_por_estado_y_termino(monkeypatch):
    cursor = CursorFalso(
        [{"numero_identificacion": "123", "nombre_cliente": "Cliente demo"}]
    )
    conexion = ConexionFalsa(cursor)
    monkeypatch.setattr(modulo_clientes, "obtener_conexion", lambda: conexion)
    contexto = ContextoPeticion(
        metodo="GET",
        ruta="/api/v1/ventas/clientes",
        headers={},
        query={"estado": "ACTIVO", "termino": "demo", "nit_empresa": "900100999"},
        body={},
    )

    estado, respuesta = enrutador_clientes_venta.despachar(contexto)

    assert estado == 200
    assert respuesta["clientes"][0]["numero_identificacion"] == "123"
    assert "FROM clientes" in cursor.query
    assert "nit_empresa = %s" in cursor.query
    assert "numero_identificacion LIKE %s" in cursor.query
    assert cursor.params == (
        "900100001",
        "ACTIVO",
        "%demo%",
        "%demo%",
        "%demo%",
        "%demo%",
        "%demo%",
    )
    assert conexion.closed


def test_detalle_cliente_inexistente_responde_404(monkeypatch):
    cursor = CursorFalso([])
    conexion = ConexionFalsa(cursor)
    monkeypatch.setattr(modulo_clientes, "obtener_conexion", lambda: conexion)
    contexto = ContextoPeticion(
        metodo="GET",
        ruta="/api/v1/ventas/clientes/123",
        headers={},
        query={},
        body={},
        params={"documento": "123"},
    )

    with pytest.raises(ErrorHTTP, match="No se encontró el cliente solicitado"):
        enrutador_clientes_venta.despachar(contexto)

    assert "nit_empresa = %s AND numero_identificacion = %s" in cursor.query
    assert cursor.params == ("900100001", "123")


def test_sesion_usa_nit_autorizado_por_agw(monkeypatch):
    class RespuestaFalsa:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            pass

        def read(self):
            return (
                b'{"ok":true,"id_usuario":"USR000001","nit_empresa":"900100999",'
                b'"nit_autorizado":"900100001","rol":"AUXILIAR"}'
            )

    monkeypatch.setattr(modulo_base_http, "urlopen", lambda *_args, **_kwargs: RespuestaFalsa())
    contexto = ContextoPeticion(
        metodo="GET",
        ruta="/api/v1/ventas/clientes",
        headers={"Authorization": "Bearer token", "X-Nit-Empresa": "900100001"},
        query={},
        body={},
    )

    sesion = modulo_base_http.validar_sesion_agw(contexto, "ventas")

    assert sesion["nit_empresa"] == "900100001"
