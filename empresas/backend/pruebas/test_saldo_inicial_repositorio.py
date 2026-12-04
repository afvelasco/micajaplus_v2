from decimal import Decimal
from unittest.mock import MagicMock

from repositorios import SaldoInicialRepositorio
from repositorios import saldo_inicial_repositorio


def test_consolidar_totales_devuelve_true_si_el_registro_existe_y_ya_tenia_esos_totales(monkeypatch):
    conexion = MagicMock()
    cursor = MagicMock()
    conexion.cursor.return_value = cursor
    cursor.fetchone.return_value = ("SI-00101",)
    monkeypatch.setattr(
        saldo_inicial_repositorio,
        "obtener_conexion_base_datos",
        lambda: conexion
    )

    resultado = SaldoInicialRepositorio().consolidar_totales_saldo_inicial(
        "SI-00101",
        Decimal("100.00"),
        Decimal("100.00")
    )

    assert resultado is True
    conexion.commit.assert_called_once()
    cursor.execute.assert_any_call(
        "SELECT id_saldo_inicial FROM saldos_iniciales WHERE id_saldo_inicial = %s FOR UPDATE",
        ("SI-00101",)
    )


def test_consolidar_totales_devuelve_false_si_el_saldo_no_existe(monkeypatch):
    conexion = MagicMock()
    cursor = MagicMock()
    conexion.cursor.return_value = cursor
    cursor.fetchone.return_value = None
    monkeypatch.setattr(
        saldo_inicial_repositorio,
        "obtener_conexion_base_datos",
        lambda: conexion
    )

    resultado = SaldoInicialRepositorio().consolidar_totales_saldo_inicial(
        "SI-00101",
        Decimal("100.00"),
        Decimal("100.00")
    )

    assert resultado is False
    conexion.rollback.assert_called_once()
    conexion.commit.assert_not_called()
    assert cursor.execute.call_count == 1
