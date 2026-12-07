import sys
from decimal import Decimal
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from mysql.connector import Error as MySQLError

BACKEND_PATH = Path(__file__).resolve().parents[1]
MS04_PATH = BACKEND_PATH / "ms-04-ventas-facturacion"
EMPRESAS_BACKEND_PATH = BACKEND_PATH.parent.parent / "empresas" / "backend"
for path in (EMPRESAS_BACKEND_PATH, MS04_PATH, BACKEND_PATH):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from modelos import ArticuloModelo, ExcepcionConflicto, ExcepcionDominio
from nuevo_articulo_ventas import NuevoArticuloVentas
from repositorio_articulo_ventas import (
    ArticuloModeloVentas,
    ArticuloRepositorioVentas,
)


class CursorFalso:
    def __init__(self, rows=None, rowcount=1):
        self.rows = rows or []
        self.rowcount = rowcount
        self.query = None
        self.params = None
        self.closed = False

    def execute(self, query, params=()):
        self.query = query
        self.params = params

    def fetchall(self):
        return self.rows

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def close(self):
        self.closed = True


class ConexionFalsa:
    def __init__(self, cursor):
        self.cursor_falso = cursor
        self.commits = 0
        self.rollbacks = 0
        self.closed = False

    def cursor(self, **_kwargs):
        return self.cursor_falso

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1

    def close(self):
        self.closed = True


def _stub_ventas_repo(servicio):
    repositorio = MagicMock()
    servicio._repositorio = repositorio
    servicio._repositorio_ventas = repositorio
    return repositorio


def test_listar_usa_catalogo_de_ventas_y_convierte_descuento(monkeypatch):
    fila = {
        "codigo_item": "PRD000001",
        "nit_empresa": "900100001",
        "nombre_pro_ser": "Producto demo",
        "descripcion_pro_ser": "",
        "tipo": "PRODUCTO",
        "subcuenta": "110505",
        "precio_cuanto_costo": Decimal("5000.00"),
        "aplica_descuento": 1,
        "descuento": Decimal("0.1500"),
        "precio_venta": Decimal("10000.00"),
        "estado": "ACTIVO",
        "autorizado_por": "sistema",
    }
    cursor = CursorFalso(rows=[fila])
    conexion = ConexionFalsa(cursor)
    monkeypatch.setattr(
        "repositorio_articulo_ventas.obtener_conexion", lambda: conexion
    )

    articulos = ArticuloRepositorioVentas().listar(
        "900100001", "Producto", "Producto", "Activo"
    )

    assert len(articulos) == 1
    assert articulos[0].codigo == "PRD000001"
    assert articulos[0].tipo == "Producto"
    assert articulos[0].porcentaje_descuento == Decimal("15.00")
    assert "FROM venta_producto_servicio" in cursor.query
    assert cursor.params == (
        "900100001",
        "%Producto%",
        "%Producto%",
        "PRODUCTO",
        "ACTIVO",
    )
    assert conexion.closed and cursor.closed


def test_crear_guarda_el_porcentaje_como_factor_decimal(monkeypatch):
    cursor = CursorFalso(rows=[{"id_iva": "IVA19"}])
    conexion = ConexionFalsa(cursor)
    monkeypatch.setattr(
        "repositorio_articulo_ventas.obtener_conexion", lambda: conexion
    )
    articulo = ArticuloModelo(
        nit="900100001",
        codigo="PRD000002",
        nombre="Producto demo",
        tipo="Producto",
        costo="5000",
        precio="10000",
        aplica_descuento=True,
        porcentaje_descuento="15",
    )

    repositorio = ArticuloRepositorioVentas()
    with repositorio.usar_iva("IVA19"):
        repositorio.crear(articulo)

    assert "INSERT INTO venta_producto_servicio" in cursor.query
    assert cursor.params[8] == Decimal("0.15")
    assert cursor.params[11] == "IVA19"
    assert conexion.commits == 1


def test_listar_serializa_iva_del_articulo():
    articulo = ArticuloRepositorioVentas._mapear_fila({
        "codigo_item": "PRD000003",
        "nit_empresa": "900100001",
        "nombre_pro_ser": "Artículo con IVA",
        "descripcion_pro_ser": "",
        "tipo": "PRODUCTO",
        "subcuenta": "110505",
        "precio_cuanto_costo": Decimal("5000.00"),
        "aplica_descuento": 0,
        "descuento": Decimal("0.0000"),
        "precio_venta": Decimal("10000.00"),
        "id_iva": "IVA000001",
        "estado": "ACTIVO",
        "autorizado_por": "sistema",
    })

    assert articulo.a_diccionario()["id_iva"] == "IVA000001"


def test_rechaza_codigo_mas_largo_que_la_columna(monkeypatch):
    articulo = ArticuloModelo(
        nit="900100001",
        codigo="CODIGO0001",
        nombre="Producto demo",
        tipo="Producto",
        costo="5000",
        precio="10000",
    )

    with pytest.raises(ExcepcionDominio, match="no puede superar 9 caracteres"):
        ArticuloRepositorioVentas().crear(articulo)


def test_modelo_ventas_acepta_limites_de_columnas_y_codigos_alfanumericos():
    articulo = ArticuloModeloVentas(
        nit="900100001",
        codigo="pr-123456",
        nombre="A" * 346,
        tipo="Producto",
        costo="99999999.99",
        precio="9999999999.99",
    )

    assert articulo.codigo == "PR-123456"
    assert len(articulo.nombre) == 346
    assert articulo.costo == Decimal("99999999.99")
    assert articulo.precio == Decimal("9999999999.99")


@pytest.mark.parametrize(
    "cambios",
    [
        {"codigo": "A" * 10},
        {"nombre": "A" * 347},
        {"costo": "100000000.00"},
        {"precio": "10000000000.00"},
    ],
)
def test_modelo_ventas_rechaza_valores_que_exceden_columnas(cambios):
    datos = {
        "nit": "900100001",
        "codigo": "PRD-001",
        "nombre": "Producto",
        "tipo": "Producto",
        "costo": "1",
        "precio": "1",
    }
    datos.update(cambios)

    with pytest.raises(ExcepcionDominio):
        ArticuloModeloVentas(**datos)


def test_servicio_ventas_usa_sus_limites_sin_afectar_modelo_compartido():
    servicio = NuevoArticuloVentas()
    cliente_http = MagicMock()
    cliente_http.verificar_autorizacion_usuario_agw.return_value = {
        "id_usuario": "USR-001"
    }
    servicio._cliente_http = cliente_http
    repositorio = _stub_ventas_repo(servicio)
    repositorio.obtener_por_codigo.return_value = None
    repositorio.crear.side_effect = lambda articulo: articulo

    resultado = servicio.crear_desde_ventas(
        "token",
        "900100001",
        {
            "codigo": "pr-123456",
            "nombre": "N" * 200,
            "tipo": "Producto",
            "costo": "1",
            "precio": "2",
            "id_iva": "IVA000001",
        },
    )

    assert resultado["codigo"] == "PR-123456"
    assert len(resultado["nombre"]) == 200
    cliente_http.verificar_autorizacion_usuario_agw.assert_called_once_with(
        "token", "900100001", modulo="ventas"
    )

    with pytest.raises(ExcepcionDominio, match="150 caracteres"):
        ArticuloModelo(
            nit="900100001",
            codigo="PRD-001",
            nombre="N" * 151,
            tipo="Producto",
            costo="1",
            precio="2",
        )


def test_actualizacion_de_ventas_acepta_nombre_hasta_limite_de_bd():
    servicio = NuevoArticuloVentas()
    cliente_http = MagicMock()
    cliente_http.verificar_autorizacion_usuario_agw.return_value = {
        "id_usuario": "USR-001"
    }
    servicio._cliente_http = cliente_http
    repositorio = _stub_ventas_repo(servicio)
    repositorio.obtener_por_codigo.return_value = (
        ArticuloModeloVentas(
            nit="900100001",
            codigo="PRD-001",
            nombre="Nombre anterior",
            tipo="Producto",
            costo="1",
            precio="2",
            id_iva="IVA000001",
        )
    )
    repositorio.actualizar.return_value = True

    resultado = servicio.modificar_desde_ventas(
        "token",
        "900100001",
        "PRD-001",
        {"nombre": "N" * 346, "id_iva": "IVA000001"},
    )

    assert len(resultado["nombre"]) == 346
    assert resultado["id_iva"] == "IVA000001"


def test_creacion_de_ventas_rechaza_codigo_duplicado_por_clave_global():
    servicio = NuevoArticuloVentas()
    cliente_http = MagicMock()
    cliente_http.verificar_autorizacion_usuario_agw.return_value = {
        "id_usuario": "USR-001"
    }
    servicio._cliente_http = cliente_http
    repositorio = _stub_ventas_repo(servicio)
    repositorio.obtener_por_codigo.return_value = None
    repositorio.crear.side_effect = MySQLError(
        msg="Duplicate entry", errno=1062
    )

    with pytest.raises(ExcepcionConflicto, match="Ya existe un artículo"):
        servicio.crear_desde_ventas(
            "token",
            "900100001",
            {
                "codigo": "PRD-001",
                "nombre": "Producto",
                "tipo": "Producto",
                "costo": "1",
                "precio": "2",
                "id_iva": "IVA000001",
            },
        )
