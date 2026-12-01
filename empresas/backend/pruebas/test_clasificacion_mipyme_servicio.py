import pytest
from empresas.modelos import ClasificacionMiPyMEModelo
from decimal import Decimal
from unittest.mock import MagicMock

from empresas.modelos import (
    ClasificacionMiPyMEModelo,
    ExcepcionDominio,
    ExcepcionNoEncontrado,
)
from empresas.servicios import ClasificacionMiPyMEServicio


@pytest.fixture
def catalogo_mipyme_ejemplo() -> list[ClasificacionMiPyMEModelo]:
    return [
        ClasificacionMiPyMEModelo(
            id_clasificacion="1",
            actividad="Manufactura",
            tamano="micro",
            tipo_mipyme="Manufactura micro",
            ingreso_minimo=Decimal("0.00"),
            ingreso_maximo=Decimal("808000000.00"),
            fecha_inicializacion="2026-01-01",
            autorizado_por="sistema",
        ),
        ClasificacionMiPyMEModelo(
            id_clasificacion="7",
            actividad="Comercio",
            tamano="micro",
            tipo_mipyme="Comercio micro",
            ingreso_minimo=Decimal("0.00"),
            ingreso_maximo=Decimal("1534000000.00"),
            fecha_inicializacion="2026-01-01",
            autorizado_por="sistema",
        ),
    ]


def test_listar_catalogo_mipyme_retorna_diccionarios(catalogo_mipyme_ejemplo):
    repositorio_simulado = MagicMock()
    repositorio_simulado.listar_todas_clasificaciones.return_value = catalogo_mipyme_ejemplo
    servicio = ClasificacionMiPyMEServicio(repositorio_simulado)

    resultado = servicio.listar_catalogo_mipyme()

    assert len(resultado) == 2
    assert resultado[0]["id_clasificacion"] == "1"
    assert resultado[1]["actividad"] == "Comercio"
    repositorio_simulado.listar_todas_clasificaciones.assert_called_once()


def test_obtener_detalle_mipyme_inexistente_lanza_404():
    repositorio_simulado = MagicMock()
    repositorio_simulado.obtener_clasificacion_por_id.return_value = None
    servicio = ClasificacionMiPyMEServicio(repositorio_simulado)

    with pytest.raises(ExcepcionNoEncontrado) as error_capturado:
        servicio.obtener_detalle_mipyme("999")

    assert error_capturado.value.codigo_http == 404
        

def test_calcular_clasificacion_empresarial_exitosa(catalogo_mipyme_ejemplo):
    repositorio_simulado = MagicMock()
    repositorio_simulado.listar_todas_clasificaciones.return_value = catalogo_mipyme_ejemplo
    servicio = ClasificacionMiPyMEServicio(repositorio_simulado)

    resultado = servicio.calcular_clasificacion_empresarial("Comercio", "500000000.00")

    assert resultado["id_clasificacion"] == "7"
    assert resultado["tamano"] == "micro"
    assert resultado["tipo_mipyme"] == "Comercio micro"


def test_calcular_clasificacion_rechaza_ingreso_negativo():
    repositorio_simulado = MagicMock()
    servicio = ClasificacionMiPyMEServicio(repositorio_simulado)

    with pytest.raises(ExcepcionDominio) as error_capturado:
        servicio.calcular_clasificacion_empresarial("Comercio", "-100.00")

    assert error_capturado.value.codigo_http == 400


def test_calcular_clasificacion_fuera_de_rango_lanza_excepcion(catalogo_mipyme_ejemplo):
    repositorio_simulado = MagicMock()
    repositorio_simulado.listar_todas_clasificaciones.return_value = catalogo_mipyme_ejemplo
    servicio = ClasificacionMiPyMEServicio(repositorio_simulado)

    with pytest.raises(ExcepcionDominio) as error_capturado:
        servicio.calcular_clasificacion_empresarial("Manufactura", "999999999999.00")

    assert "exceden los topes" in error_capturado.value.mensaje