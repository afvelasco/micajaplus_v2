import sys
import types
import importlib
import importlib.util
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

from rutas.base_http import ContextoPeticion
facturas_module = importlib.import_module("rutas.enrutador_facturas")
from rutas.enrutador_facturas import (
    ErrorHTTP,
    enrutador_facturas_venta,
    liquidar_carrito,
    servicio_articulos_ventas,
)


@pytest.fixture
def catalogo_articulos(monkeypatch):
    articulos = {
        "ITEM00001": {
            "precio_venta": "100.00",
            "aplica_descuento": False,
            "descuento": "0.0000",
            "nombre_pro_ser": "Artículo gravado",
            "subcuenta": "110505",
            "id_iva": "IVA19",
        },
        "ITEM00002": {
            "precio_venta": "50.00",
            "aplica_descuento": False,
            "descuento": "0.0000",
            "nombre_pro_ser": "Artículo exento",
            "subcuenta": "110505",
            "id_iva": "IVA0",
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
                {"codigo_item": "ITEM00001", "cantidad_items": 2},
                {"codigo_item": "ITEM00002", "cantidad_items": 1},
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


def test_liquidar_carrito_aplica_iva_sin_descuento(
    catalogo_articulos,
):
    articulo = catalogo_articulos["ITEM00001"]
    articulo.update(
        precio_venta="50000.00",
        aplica_descuento=False,
        descuento="0.0000",
        id_iva="IVA5",
    )

    resultado = liquidar_carrito(
        "token",
        "900100001",
        {
            "items": [
                {
                    "codigo_item": "ITEM00001",
                    "cantidad_items": 1,
                    "id_iva": "IVA5",
                    "descuento": "0.0000",
                }
            ]
        },
        catalogo_iva=[{"id_iva": "IVA5", "factor_decimal": "0.050000"}],
    )

    assert resultado["valor_iva"] == "2500.00"
    assert resultado["descuento_total"] == "0.00"
    assert resultado["total_venta"] == "52500.00"


def test_liquidar_carrito_aplica_descuento_despues_del_iva(
    catalogo_articulos,
):
    articulo = catalogo_articulos["ITEM00001"]
    articulo.update(
        precio_venta="50000.00",
        aplica_descuento=True,
        descuento="0.0500",
        id_iva="IVA19",
    )

    resultado = liquidar_carrito(
        "token",
        "900100001",
        {
            "items": [
                {
                    "codigo_item": "ITEM00001",
                    "cantidad_items": 1,
                    "id_iva": "IVA19",
                    "descuento": "0.0500",
                }
            ]
        },
        catalogo_iva=[{"id_iva": "IVA19", "factor_decimal": "0.190000"}],
    )

    assert resultado["suma_subtotales"] == "50000.00"
    assert resultado["base_gravable"] == "47500.00"
    assert resultado["valor_iva"] == "9500.00"
    assert resultado["descuento_total"] == "2975.00"
    assert resultado["total_venta"] == "56525.00"
    assert resultado["elementos"][0]["monto_subtotal"] == "50000.00"


def test_liquidar_carrito_rechaza_iva_no_vigente(catalogo_articulos):
    catalogo_articulos["ITEM00001"]["id_iva"] = "IVA_INACTIVO"
    with pytest.raises(ErrorHTTP, match="no está activa o vigente"):
        liquidar_carrito(
            "token",
            "900100001",
            {"items": [{"codigo_item": "ITEM00001", "cantidad_items": 1}]},
            catalogo_iva=[{"id_iva": "IVA19", "factor_decimal": "0.190000"}],
        )


def test_liquidar_carrito_acepta_articulo_sin_iva(catalogo_articulos, monkeypatch):
    catalogo_articulos["ITEM00001"]["id_iva"] = None
    monkeypatch.setattr(
        facturas_module,
        "obtener_ivas_activos",
        lambda _token: pytest.fail("No debe consultar IVA si ningún artículo lo tiene asignado."),
    )

    resultado = liquidar_carrito(
        "token",
        "900100001",
        {"items": [{"codigo_item": "ITEM00001", "cantidad_items": 1}]},
    )

    assert resultado["valor_iva"] == "0.00"
    assert resultado["total_venta"] == "100.00"
    assert resultado["elementos"][0]["id_iva"] is None
    assert resultado["elementos"][0]["porcentaje_iva_aplicado"] == "0.0000"


def test_liquidar_carrito_rechaza_iva_enviado_distinto_al_del_articulo(
    catalogo_articulos,
):
    with pytest.raises(ErrorHTTP, match="cambió"):
        liquidar_carrito(
            "token",
            "900100001",
            {
                "items": [
                    {
                        "codigo_item": "ITEM00001",
                        "cantidad_items": 1,
                        "id_iva": "IVA0",
                    }
                ]
            },
            catalogo_iva=[
                {"id_iva": "IVA19", "factor_decimal": "0.190000"},
                {"id_iva": "IVA0", "factor_decimal": "0.000000"},
            ],
        )


def test_registrar_venta_no_acepta_cliente_de_otra_empresa(monkeypatch):
    class CursorFalso:
        query = ""
        params = ()

        def execute(self, query, params=()):
            self.query = query
            self.params = params

        def fetchone(self):
            return None

        def close(self):
            pass

    class ConexionFalsa:
        def __init__(self):
            self.cursor_falso = CursorFalso()
            self.rolled_back = False

        def cursor(self, **_kwargs):
            return self.cursor_falso

        def start_transaction(self):
            pass

        def rollback(self):
            self.rolled_back = True

        def close(self):
            pass

    conexion = ConexionFalsa()
    monkeypatch.setattr(
        facturas_module,
        "validar_sesion_agw",
        lambda *_args, **_kwargs: {
            "nit_empresa": "900100001",
            "id_usuario": "USR000001",
            "autorizado_por": "Usuario",
        },
    )
    monkeypatch.setattr(facturas_module, "obtener_ivas_activos", lambda *_args: [])
    monkeypatch.setattr(
        facturas_module, "liquidar_carrito", lambda *_args, **_kwargs: {}
    )
    monkeypatch.setattr(facturas_module, "obtener_conexion", lambda: conexion)
    contexto = ContextoPeticion(
        metodo="POST",
        ruta="/api/v1/ventas/registrar",
        headers={"Authorization": "Bearer token"},
        query={"nit_empresa": "900100001"},
        body={
            "id_cliente": "123",
            "forma_pago": "CONTADO",
            "medio_pago": "EFECTIVO",
            "fecha_vencimiento": "2026-12-31",
            "items": [],
        },
    )

    with pytest.raises(ErrorHTTP, match="empresa activa"):
        enrutador_facturas_venta.despachar(contexto)

    assert "nit_empresa = %s" in conexion.cursor_falso.query
    assert conexion.cursor_falso.params == ("123", "900100001")
    assert conexion.rolled_back


def test_registrar_venta_usa_id_del_vinculo_usuario_empresa(monkeypatch):
    class CursorFalso:
        def __init__(self):
            self.resultados = [
                {"estado": "ACTIVO"},
                {"id_usuario_empresa": "UE000001"},
            ]
            self.venta_insertada = None
            self.consultas = []

        def execute(self, query, params=()):
            self.consultas.append((query, params))
            if "INSERT INTO ventas" in query:
                self.venta_insertada = params

        def fetchone(self):
            return self.resultados.pop(0)

        def close(self):
            pass

    class ConexionFalsa:
        def __init__(self):
            self.cursor_falso = CursorFalso()
            self.committed = False
            self.rolled_back = False

        def cursor(self, **_kwargs):
            return self.cursor_falso

        def start_transaction(self):
            pass

        def commit(self):
            self.committed = True

        def rollback(self):
            self.rolled_back = True

        def close(self):
            pass

    conexion = ConexionFalsa()
    monkeypatch.setattr(
        facturas_module,
        "validar_sesion_agw",
        lambda *_args, **_kwargs: {
            "nit_empresa": " 900100001 ",
            "id_usuario": "USU000001",
            "autorizado_por": "Usuario",
        },
    )
    liquidacion_nits = []

    def liquidar_carrito(_token, nit_empresa, _data):
        liquidacion_nits.append(nit_empresa)
        return {
            "anticipo_iva": "0.0000",
            "anticipo_ica": "0.0000",
            "aplica_descuento": False,
            "descuento": "0.0000",
            "incremento": "0.0000",
            "total_venta": "100.00",
            "elementos": [],
        }

    monkeypatch.setattr(
        facturas_module,
        "liquidar_carrito",
        liquidar_carrito,
    )
    monkeypatch.setattr(facturas_module, "obtener_conexion", lambda: conexion)
    monkeypatch.setattr(
        facturas_module,
        "generar_consecutivo_9_chars",
        lambda *_args: "FV0000001",
    )
    contexto = ContextoPeticion(
        metodo="POST",
        ruta="/api/v1/ventas/registrar",
        headers={"Authorization": "Bearer token"},
        query={"nit_empresa": "900100001"},
        body={
            "id_cliente": "10000001",
            "subcuenta": "None",
            "forma_pago": "CONTADO",
            "medio_pago": "EFECTIVO",
            "fecha_vencimiento": "2026-12-07",
            "items": [],
        },
    )

    codigo, respuesta = enrutador_facturas_venta.despachar(contexto)

    assert codigo == 201
    assert respuesta["ok"] is True
    assert any(
        "FROM usuarios_empresas" in query and params == ("900100001", "USU000001")
        for query, params in conexion.cursor_falso.consultas
    )
    assert any(
        "FROM clientes" in query and params == ("10000001", "900100001")
        for query, params in conexion.cursor_falso.consultas
    )
    assert liquidacion_nits == ["900100001"]
    assert conexion.cursor_falso.venta_insertada[1] == "900100001"
    assert conexion.cursor_falso.venta_insertada[3] == "UE000001"
    assert conexion.cursor_falso.venta_insertada[4] is None
    assert conexion.committed
    assert not conexion.rolled_back


def test_listar_ventas_resuelve_vendedor_a_traves_del_vinculo_empresa(monkeypatch):
    class CursorFalso:
        query = ""

        def execute(self, query, _params=()):
            self.query = query

        def fetchall(self):
            return []

        def close(self):
            pass

    class ConexionFalsa:
        def __init__(self):
            self.cursor_falso = CursorFalso()

        def cursor(self, **_kwargs):
            return self.cursor_falso

        def close(self):
            pass

    conexion = ConexionFalsa()
    monkeypatch.setattr(
        facturas_module,
        "validar_sesion_agw",
        lambda *_args, **_kwargs: {"nit_empresa": "900100001"},
    )
    monkeypatch.setattr(facturas_module, "obtener_conexion", lambda: conexion)
    contexto = ContextoPeticion(
        metodo="GET",
        ruta="/api/v1/ventas",
        headers={"Authorization": "Bearer token"},
        query={},
        body={},
    )

    codigo, respuesta = enrutador_facturas_venta.despachar(contexto)

    consulta = " ".join(conexion.cursor_falso.query.split())
    assert codigo == 200
    assert respuesta["ok"] is True
    assert (
        "LEFT JOIN usuarios_empresas ue ON v.nit_empresa = ue.nit "
        "AND v.id_vendedor = ue.id_usuario_empresa"
    ) in consulta
    assert "LEFT JOIN usuarios u ON ue.id_usuario = u.id_usuario" in consulta
    assert "v.id_vendedor = u.id_usuario" not in consulta


def test_main_ventas_usa_mi_caja_plus_como_base_por_defecto(monkeypatch):
    main_path = BACKEND_PATH / "ms-04-ventas-facturacion" / "main.py"
    spec = importlib.util.spec_from_file_location("ms04_ventas_main", main_path)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)

    conexion = {}
    monkeypatch.setattr(modulo.os, "getenv", lambda _key, default=None: default)
    monkeypatch.setattr(
        modulo.mysql.connector,
        "connect",
        lambda **kwargs: conexion.update(kwargs),
    )

    modulo.obtener_conexion()

    assert conexion["database"] == "mi_caja_plus"
