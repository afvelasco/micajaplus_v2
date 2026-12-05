from decimal import Decimal
from unittest.mock import MagicMock

import pytest

from modelos import (
    ClasificacionMiPyMEModelo,
    ExcepcionDominio,
    ExcepcionNoEncontrado,
)
from servicios import ClasificacionMiPyMEServicio
from repositorios import ClasificacionMiPyMERepositorio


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


def test_calcular_clasificacion_fuera_de_rango_es_grande(catalogo_mipyme_ejemplo):
    repositorio_simulado = MagicMock()
    catalogo_mipyme_ejemplo.append(ClasificacionMiPyMEModelo(
        id_clasificacion="10", actividad="Manufactura", tamano="grande",
        tipo_mipyme="Manufactura grande", ingreso_minimo=808000000, ingreso_maximo=None,
    ))
    repositorio_simulado.listar_todas_clasificaciones.return_value = catalogo_mipyme_ejemplo
    servicio = ClasificacionMiPyMEServicio(repositorio_simulado)

    resultado = servicio.calcular_clasificacion_empresarial("Manufactura", "999999999999.00")
    assert resultado["tamano"] == "grande"
    assert resultado["id_clasificacion"] == "10"


@pytest.mark.parametrize(
    "sector,limites",
    [
        ("Manufactura", [1234088562, 10736408130, 90950855310]),
        ("Servicios", [1727713512, 6910801674, 25298422716]),
        ("Comercio", [2344731606, 22583459304, 113164082808]),
    ],
)
def test_clasificacion_limites_y_centavos(sector, limites):
    repositorio = MagicMock()
    minimo = 0
    clasificaciones = []
    for indice, (tamano, maximo) in enumerate(zip(("micro", "pequeña", "mediana"), limites), 1):
        clasificaciones.append(ClasificacionMiPyMEModelo(
            id_clasificacion=str(indice), actividad=sector, tamano=tamano,
            tipo_mipyme=f"{sector} {tamano}"[:18], ingreso_minimo=minimo,
            ingreso_maximo=maximo,
        ))
        minimo = maximo
    clasificaciones.append(ClasificacionMiPyMEModelo(
        id_clasificacion="4", actividad=sector, tamano="grande",
        tipo_mipyme=f"{sector} grande", ingreso_minimo=minimo, ingreso_maximo=None,
    ))
    repositorio.listar_todas_clasificaciones.return_value = clasificaciones
    servicio = ClasificacionMiPyMEServicio(repositorio)

    assert servicio.calcular_clasificacion_empresarial(sector, 0)["tamano"] == "micro"
    for indice, limite in enumerate(limites):
        assert servicio.calcular_clasificacion_empresarial(sector, str(limite))["tamano"] == (
            "micro", "pequeña", "mediana"
        )[indice]
        assert servicio.calcular_clasificacion_empresarial(sector, str(Decimal(limite) + Decimal("0.01")))["tamano"] == (
            "pequeña", "mediana", "grande"
        )[indice]
        assert servicio.calcular_clasificacion_empresarial(sector, limite + 1)["tamano"] == (
            "pequeña", "mediana", "grande"
        )[indice]


def test_catalogo_rechaza_uvt_o_limites_sin_configurar(monkeypatch):
    conexion = MagicMock()
    cursor = conexion.cursor.return_value
    cursor.fetchall.return_value = [{"configuracion_id": None, "ingreso_min": None, "ingreso_max": None}]
    monkeypatch.setattr(
        "repositorios.clasificacion_mipyme_repositorio.obtener_conexion_base_datos",
        lambda: conexion,
    )

    with pytest.raises(ExcepcionDominio, match="UVT") as error:
        ClasificacionMiPyMERepositorio().listar_todas_clasificaciones()

    assert error.value.codigo_http == 503
    cursor.close.assert_called_once()
    conexion.close.assert_called_once()