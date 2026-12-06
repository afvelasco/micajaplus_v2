import sys
import types
from pathlib import Path

import pytest

BACKEND_PATH = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_PATH))

rutas_package = types.ModuleType("rutas")
rutas_package.__path__ = [str(BACKEND_PATH / "rutas")]
sys.modules["rutas"] = rutas_package

from rutas import enrutador_geografia
from rutas.base_http import ContextoPeticion


class CursorFalso:
    def __init__(self, rows):
        self.rows = rows
        self.query = ""
        self.parameters = None
        self.closed = False

    def execute(self, query, parameters=None):
        self.query = " ".join(query.split())
        self.parameters = parameters

    def fetchall(self):
        return self.rows

    def close(self):
        self.closed = True


class ConexionFalsa:
    def __init__(self, rows):
        self.cursor_falso = CursorFalso(rows)
        self.closed = False

    def cursor(self, dictionary=False):
        assert dictionary is True
        return self.cursor_falso

    def close(self):
        self.closed = True


@pytest.mark.parametrize(
    ("query", "rows", "expected_key", "expected_values", "sql_part", "parameters"),
    [
        (
            {},
            [{"departamento": "Antioquia"}, {"departamento": "Valle del Cauca"}],
            "departamentos",
            ["Antioquia", "Valle del Cauca"],
            "SELECT DISTINCT departamento",
            None,
        ),
        (
            {"departamento": "Antioquia"},
            [{"ciudad": "Medellín"}, {"ciudad": "Rionegro"}],
            "ciudades",
            ["Medellín", "Rionegro"],
            "WHERE departamento = %s",
            ("Antioquia",),
        ),
    ],
)
def test_listar_departamentos_y_ciudades_usa_la_tabla_maestra(
    monkeypatch, query, rows, expected_key, expected_values, sql_part, parameters
):
    connection = ConexionFalsa(rows)
    monkeypatch.setattr(enrutador_geografia, "obtener_conexion", lambda: connection)
    context = ContextoPeticion(
        metodo="GET",
        ruta="/api/v1/ventas/departamentos-ciudades",
        headers={},
        query=query,
        body={},
    )

    status_code, response = enrutador_geografia.enrutador_geografia.despachar(context)

    assert status_code == 200
    assert response[expected_key] == expected_values
    assert sql_part in connection.cursor_falso.query
    assert connection.cursor_falso.parameters == parameters
    assert connection.cursor_falso.closed
    assert connection.closed
