import sys
import types
from pathlib import Path

import pytest

BACKEND_PATH = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_PATH))
VENTAS_PATH = BACKEND_PATH.parent


def _namespace(name, path):
    module = types.ModuleType(name)
    module.__path__ = [str(path)]
    sys.modules[name] = module


_namespace("rutas", BACKEND_PATH / "rutas")
_namespace("ventas", VENTAS_PATH)
_namespace("ventas.Backend", BACKEND_PATH)
_namespace("ventas.Backend.rutas", BACKEND_PATH / "rutas")

articulos_module = types.ModuleType("ventas.Backend.rutas.enrutador_articulos_venta")
articulos_module.NuevoArticuloVentas = type("NuevoArticuloVentas", (), {})
sys.modules["ventas.Backend.rutas.enrutador_articulos_venta"] = articulos_module

from rutas.enrutador_facturas import ErrorHTTP, liquidar_carrito, servicio_articulos_ventas


@pytest.fixture
def catalogo_articulos(monkeypatch):
    articulos = {
        "ITEM00001": {
            "precio_venta": "100.00",
            "aplica_descuento": False,
            "descuento": "0.0000",
            "nombre_pro_ser": "Artículo gravado",
            "subcuenta": "110505",
        },
        "ITEM00002": {
            "precio_venta": "50.00",
            "aplica_descuento": False,
            "descuento": "0.0000",
            "nombre_pro_ser": "Artículo exento",
            "subcuenta": "110505",
        },
    }

    def obtener_catalogo(**kwargs):
        return articulos

    monkeypatch.setattr(
        servicio_articulos_ventas,
        "obtener_catalogo_para_liquidacion",
        obtener_catalogo,
        raising=False,
    )
    return articulos


def test_liquidar_carrito_aplica_iva_seleccionado_a_cada_linea(catalogo_articulos):
    resultado = liquidar_carrito(
        "token",
        "900100001",
        {
            "items": [
                {"codigo_item": "ITEM00001", "cantidad_items": 2, "id_iva": "IVA19"},
                {"codigo_item": "ITEM00002", "cantidad_items": 1, "id_iva": "IVA0"},
            ]
        },
        catalogo_iva=[
            {"id_iva": "IVA19", "factor_decimal": "0.190000"},
            {"id_iva": "IVA0", "factor_decimal": "0.000000"},
        ],
    )

    assert resultado["valor_iva"] == "38.00"
    assert resultado["total_venta"] == "288.00"
    assert [linea["porcentaje_iva_aplicado"] for linea in resultado["elementos"]] == ["0.1900", "0.0000"]


@pytest.mark.parametrize(
    ("id_iva", "mensaje"),
    [
        ("", "Debe seleccionar el IVA"),
        ("IVA_INACTIVO", "no está activa o vigente"),
    ],
)
def test_liquidar_carrito_rechaza_iva_ausente_o_no_vigente(catalogo_articulos, id_iva, mensaje):
    with pytest.raises(ErrorHTTP, match=mensaje):
        liquidar_carrito(
            "token",
            "900100001",
            {"items": [{"codigo_item": "ITEM00001", "cantidad_items": 1, "id_iva": id_iva}]},
            catalogo_iva=[{"id_iva": "IVA19", "factor_decimal": "0.190000"}],
        )
