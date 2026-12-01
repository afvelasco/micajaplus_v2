from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from modelos import ArticuloModelo, ExcepcionConflicto, ExcepcionDominio
from repositorios import ArticuloRepositorio
from servicios import ArticuloServicio
from servidores.servidor_articulos import normalizar_ruta_compatible


def _datos_articulo(**cambios) -> dict:
    datos = {
        "codigo": "PRD-001",
        "nombre": "Producto de prueba",
        "descripcion": "Descripción",
        "tipo": "Producto",
        "subcuenta": "143505",
        "costo": "10.000,00",
        "precio": "15.000,00",
        "aplica_descuento": True,
        "porcentaje_descuento": "10",
        "estado": "Activo",
    }
    datos.update(cambios)
    return datos


def test_modelo_articulo_calcula_total_con_descuento_y_montos_colombianos():
    articulo = ArticuloModelo(nit="901548231", **_datos_articulo())

    assert articulo.costo == Decimal("10000.00")
    assert articulo.precio == Decimal("15000.00")
    assert articulo.total == Decimal("13500.00")


def test_crear_articulo_usa_usuario_autorizado_por_agw():
    repositorio = MagicMock()
    cliente_http = MagicMock()
    cliente_http.verificar_autorizacion_usuario_agw.return_value = {
        "id_usuario": "USR-001",
        "autorizado_por": "nombre.usuario",
    }
    repositorio.verificar_subcuenta_activa.return_value = True
    repositorio.obtener_por_codigo.return_value = None

    def crear_y_asignar_id(articulo):
        articulo.id_articulo = 12
        return articulo

    repositorio.crear.side_effect = crear_y_asignar_id
    servicio = ArticuloServicio(repositorio, cliente_http)

    datos = _datos_articulo()
    datos["aplicaDescuento"] = datos.pop("aplica_descuento")
    datos["descuento"] = datos.pop("porcentaje_descuento")
    resultado = servicio.crear_articulo("token", "901548231", datos)

    assert resultado["id_articulo"] == 12
    assert resultado["id"] == "12"
    assert resultado["autorizado_por"] == "USR-001"
    assert resultado["aplicaDescuento"] is True
    assert resultado["descuento"] == 10.0
    cliente_http.verificar_autorizacion_usuario_agw.assert_called_once_with(
        "token", "901548231", modulo="empresas"
    )


def test_crear_articulo_rechaza_codigo_duplicado():
    repositorio = MagicMock()
    cliente_http = MagicMock()
    cliente_http.verificar_autorizacion_usuario_agw.return_value = {
        "id_usuario": "USR-001"
    }
    repositorio.verificar_subcuenta_activa.return_value = True
    repositorio.obtener_por_codigo.return_value = object()
    servicio = ArticuloServicio(repositorio, cliente_http)

    with pytest.raises(ExcepcionConflicto):
        servicio.crear_articulo("token", "901548231", _datos_articulo())

    repositorio.crear.assert_not_called()


def test_crear_articulo_rechaza_subcuenta_inactiva():
    repositorio = MagicMock()
    cliente_http = MagicMock()
    cliente_http.verificar_autorizacion_usuario_agw.return_value = {
        "id_usuario": "USR-001"
    }
    repositorio.verificar_subcuenta_activa.return_value = False
    servicio = ArticuloServicio(repositorio, cliente_http)

    with pytest.raises(ExcepcionDominio, match="no existe o está inactiva"):
        servicio.crear_articulo("token", "901548231", _datos_articulo())

    repositorio.crear.assert_not_called()


def test_normaliza_ruta_compatible_de_articulos():
    assert normalizar_ruta_compatible("/api/articulos") == "/api/v1/articulos"
    assert normalizar_ruta_compatible("/api/articulos/PRD-001") == (
        "/api/v1/articulos/PRD-001"
    )
    assert normalizar_ruta_compatible("/api/v1/articulos") == "/api/v1/articulos"


@pytest.mark.parametrize(
    "nit,costo",
    [("90A548231", "100"), ("901548231", "10000000000000000")],
)
def test_modelo_articulo_rechaza_nit_o_monto_fuera_de_rango(nit, costo):
    with pytest.raises(ExcepcionDominio):
        ArticuloModelo(nit=nit, **_datos_articulo(costo=costo))


def test_actualizar_articulo_devuelve_exito_si_fila_ya_tenia_los_mismos_valores():
    conexion = MagicMock()
    cursor = MagicMock()
    cursor.rowcount = 0
    cursor.fetchone.return_value = (1,)
    conexion.cursor.return_value = cursor
    repositorio = ArticuloRepositorio()
    articulo = ArticuloModelo(nit="901548231", **_datos_articulo())

    with patch(
        "repositorios.articulo_repositorio.obtener_conexion_base_datos",
        return_value=conexion,
    ):
        assert repositorio.actualizar(articulo) is True

    assert cursor.execute.call_count == 2
    conexion.commit.assert_called_once()
