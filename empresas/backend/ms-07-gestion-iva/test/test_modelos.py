from datetime import date
from decimal import Decimal
import pytest
from modelos import IvaModelo


def test_iva_modelo_valido_normaliza_y_calcula_factor():
    modelo = IvaModelo(
        id_iva=" iva000001 ",
        nombre="  IVA   General  19% ",
        porcentaje="19",
        fecha_inicio_vigencia="2026-01-01",
        fecha_fin_vigencia=None,
        estado="activo",
        autorizado_por="USR000001 (CONTADOR)"
    )
    assert modelo.id_iva == "IVA000001"
    assert modelo.nombre == "IVA General 19%"
    assert modelo.porcentaje == Decimal("19.0000")
    assert modelo.factor_decimal == Decimal("0.190000")
    assert modelo.fecha_inicio_vigencia == date(2026, 1, 1)
    assert modelo.fecha_fin_vigencia is None
    assert modelo.estado == "ACTIVO"


def test_iva_modelo_acepta_cero_por_ciento():
    modelo = IvaModelo("IVA000003", "IVA Exento 0%", 0, "2026-01-01", "2026-12-31")
    assert modelo.porcentaje == Decimal("0.0000")
    assert modelo.factor_decimal == Decimal("0.000000")


@pytest.mark.parametrize("valor", ["100", "-1", "abc", "", None, True])
def test_iva_modelo_rechaza_porcentaje_invalido(valor):
    with pytest.raises(ValueError):
        IvaModelo("IVA000009", "Invalido", valor, "2026-01-01")


def test_iva_modelo_rechaza_fechas_invertidas():
    with pytest.raises(ValueError):
        IvaModelo("IVA000010", "Fechas mal", "19", "2026-12-31", "2026-01-01")
