import pytest
from decimal import Decimal
from mysql.connector import Error as MySQLError
from unittest.mock import MagicMock

from modelos import (
    DetalleSaldoInicialModelo,
    SaldoInicialModelo,
    ExcepcionConflicto,
    ExcepcionDominio,
    ExcepcionEntidadNoProcesable,
    ExcepcionNoEncontrado,
    ExcepcionRecursoBloqueado,
)
from servicios import SaldoInicialServicio


def _construir_payload_saldo_valido() -> dict:
    return {
        "id_saldo_inicial": "SI-00101",
        "nit": "901548231",
        "fecha_apertura": "2026-01-01",
        "detalles": [
            {
                "id_detalle": "DET-00001",
                "subcuenta": "110505",
                "debito": "12000000.00",
                "credito": "0.00",
            },
            {
                "id_detalle": "DET-00002",
                "subcuenta": "311505",
                "debito": "0.00",
                "credito": "12000000.00",
            },
        ],
    }


def _construir_saldo_modelo(cuadrado: bool = True) -> SaldoInicialModelo:
    credito_capital = Decimal("12000000.00") if cuadrado else Decimal("10000000.00")
    detalles = [
        DetalleSaldoInicialModelo("DET-00001", "SI-00101", "110505", Decimal("12000000.00"), Decimal("0.00")),
        DetalleSaldoInicialModelo("DET-00002", "SI-00101", "311505", Decimal("0.00"), credito_capital),
    ]
    return SaldoInicialModelo(
        id_saldo_inicial="SI-00101",
        nit="901548231",
        fecha_apertura="2026-01-01",
        detalles=detalles,
    )


def test_registrar_saldo_inicial_exitoso():
    repositorio_saldos = MagicMock()
    cliente_http = MagicMock()

    cliente_http.consultar_empresa_remota.return_value = {"nit": "901548231", "apertura_bloqueada": 0}
    repositorio_saldos.obtener_saldo_inicial_por_id.return_value = None
    repositorio_saldos.verificar_existencia_saldo_activo_por_nit.return_value = False
    repositorio_saldos.verificar_existencia_subcuenta_puc.return_value = True

    servicio = SaldoInicialServicio(repositorio_saldos, cliente_http)
    resultado = servicio.registrar_saldo_inicial(_construir_payload_saldo_valido(), "token_valido")

    assert resultado["id_saldo_inicial"] == "SI-00101"
    assert resultado["total_debitos"] == 12000000.0
    assert resultado["total_creditos"] == 12000000.0
    repositorio_saldos.crear_saldo_inicial_atomico.assert_called_once()


def test_registrar_saldo_rechaza_empresa_con_apertura_bloqueada_423():
    repositorio_saldos = MagicMock()
    cliente_http = MagicMock()
    cliente_http.consultar_empresa_remota.return_value = {"nit": "901548231", "apertura_bloqueada": 1}

    servicio = SaldoInicialServicio(repositorio_saldos, cliente_http)

    with pytest.raises(ExcepcionRecursoBloqueado) as error_capturado:
        servicio.registrar_saldo_inicial(_construir_payload_saldo_valido(), "token_valido")

    assert error_capturado.value.codigo_http == 423


def test_registrar_saldo_rechaza_subcuenta_puc_inexistente():
    repositorio_saldos = MagicMock()
    cliente_http = MagicMock()

    cliente_http.consultar_empresa_remota.return_value = {"nit": "901548231", "apertura_bloqueada": 0}
    repositorio_saldos.obtener_saldo_inicial_por_id.return_value = None
    repositorio_saldos.verificar_existencia_saldo_activo_por_nit.return_value = False
    repositorio_saldos.verificar_existencia_subcuenta_puc.return_value = False

    servicio = SaldoInicialServicio(repositorio_saldos, cliente_http)

    with pytest.raises(ExcepcionDominio) as error_capturado:
        servicio.registrar_saldo_inicial(_construir_payload_saldo_valido(), "token_valido")

    assert "subcuenta PUC" in error_capturado.value.mensaje


def test_registrar_saldo_rechaza_id_duplicado_409():
    repositorio_saldos = MagicMock()
    cliente_http = MagicMock()

    cliente_http.consultar_empresa_remota.return_value = {"nit": "901548231", "apertura_bloqueada": 0}
    repositorio_saldos.obtener_saldo_inicial_por_id.return_value = _construir_saldo_modelo()

    servicio = SaldoInicialServicio(repositorio_saldos, cliente_http)

    with pytest.raises(ExcepcionConflicto) as error_capturado:
        servicio.registrar_saldo_inicial(_construir_payload_saldo_valido(), "token_valido")

    assert error_capturado.value.codigo_http == 409


def test_registrar_saldo_rechaza_nit_con_saldo_activo_409():
    repositorio_saldos = MagicMock()
    cliente_http = MagicMock()

    cliente_http.consultar_empresa_remota.return_value = {"nit": "901548231", "apertura_bloqueada": 0}
    repositorio_saldos.obtener_saldo_inicial_por_id.return_value = None
    repositorio_saldos.verificar_existencia_saldo_activo_por_nit.return_value = True

    servicio = SaldoInicialServicio(repositorio_saldos, cliente_http)

    with pytest.raises(ExcepcionConflicto) as error_capturado:
        servicio.registrar_saldo_inicial(_construir_payload_saldo_valido(), "token_valido")

    assert error_capturado.value.codigo_http == 409
    repositorio_saldos.crear_saldo_inicial_atomico.assert_not_called()


def test_registrar_saldo_convierte_colision_unica_de_base_de_datos_a_409():
    repositorio_saldos = MagicMock()
    cliente_http = MagicMock()

    cliente_http.consultar_empresa_remota.return_value = {"nit": "901548231", "apertura_bloqueada": 0}
    repositorio_saldos.obtener_saldo_inicial_por_id.return_value = None
    repositorio_saldos.verificar_existencia_saldo_activo_por_nit.return_value = False
    repositorio_saldos.verificar_existencia_subcuenta_puc.return_value = True
    repositorio_saldos.crear_saldo_inicial_atomico.side_effect = MySQLError(
        msg="Duplicate entry",
        errno=1062
    )

    servicio = SaldoInicialServicio(repositorio_saldos, cliente_http)

    with pytest.raises(ExcepcionConflicto) as error_capturado:
        servicio.registrar_saldo_inicial(_construir_payload_saldo_valido(), "token_valido")

    assert error_capturado.value.codigo_http == 409


def test_registrar_saldo_rechaza_fecha_invalida():
    repositorio_saldos = MagicMock()
    cliente_http = MagicMock()
    payload = _construir_payload_saldo_valido()
    payload["fecha_apertura"] = "2026-02-30"

    cliente_http.consultar_empresa_remota.return_value = {"nit": "901548231", "apertura_bloqueada": 0}
    repositorio_saldos.obtener_saldo_inicial_por_id.return_value = None
    repositorio_saldos.verificar_existencia_saldo_activo_por_nit.return_value = False
    repositorio_saldos.verificar_existencia_subcuenta_puc.return_value = True

    servicio = SaldoInicialServicio(repositorio_saldos, cliente_http)

    with pytest.raises(ExcepcionDominio) as error_capturado:
        servicio.registrar_saldo_inicial(payload, "token_valido")

    assert "fecha de apertura" in error_capturado.value.mensaje.lower()
    repositorio_saldos.crear_saldo_inicial_atomico.assert_not_called()


def test_consolidar_balance_cuadrado_bloquea_apertura():
    repositorio_saldos = MagicMock()
    cliente_http = MagicMock()

    repositorio_saldos.obtener_saldo_inicial_por_id.return_value = _construir_saldo_modelo(cuadrado=True)
    cliente_http.consultar_empresa_remota.return_value = {"nit": "901548231", "apertura_bloqueada": 0}
    cliente_http.notificar_bloqueo_apertura_empresa.return_value = {"apertura_bloqueada": 1}

    servicio = SaldoInicialServicio(repositorio_saldos, cliente_http)
    resultado = servicio.consolidar_balance_apertura("SI-00101", "token_valido")

    assert resultado["apertura_bloqueada"] == 1
    assert resultado["total_debitos"] == resultado["total_creditos"]
    repositorio_saldos.consolidar_totales_saldo_inicial.assert_called_once()
    cliente_http.notificar_bloqueo_apertura_empresa.assert_called_once_with(
        token_sesion="token_valido",
        nit="901548231",
    )


def test_consolidar_balance_descuadrado_lanza_422():
    repositorio_saldos = MagicMock()
    cliente_http = MagicMock()

    repositorio_saldos.obtener_saldo_inicial_por_id.return_value = _construir_saldo_modelo(cuadrado=False)
    cliente_http.consultar_empresa_remota.return_value = {"nit": "901548231", "apertura_bloqueada": 0}

    servicio = SaldoInicialServicio(repositorio_saldos, cliente_http)

    with pytest.raises(ExcepcionEntidadNoProcesable) as error_capturado:
        servicio.consolidar_balance_apertura("SI-00101", "token_valido")

    assert error_capturado.value.codigo_http == 422
    assert error_capturado.value.detalles["diferencia_delta"] == 2000000.0
    cliente_http.notificar_bloqueo_apertura_empresa.assert_not_called()


def test_consolidar_balance_falla_si_el_saldo_desaparece_antes_de_actualizar():
    repositorio_saldos = MagicMock()
    cliente_http = MagicMock()

    repositorio_saldos.obtener_saldo_inicial_por_id.return_value = _construir_saldo_modelo(cuadrado=True)
    repositorio_saldos.consolidar_totales_saldo_inicial.return_value = False
    cliente_http.consultar_empresa_remota.return_value = {"nit": "901548231", "apertura_bloqueada": 0}

    servicio = SaldoInicialServicio(repositorio_saldos, cliente_http)

    with pytest.raises(ExcepcionNoEncontrado):
        servicio.consolidar_balance_apertura("SI-00101", "token_valido")

    cliente_http.notificar_bloqueo_apertura_empresa.assert_not_called()


def test_eliminar_borrador_bloqueado_lanza_423():
    repositorio_saldos = MagicMock()
    cliente_http = MagicMock()

    repositorio_saldos.obtener_saldo_inicial_por_id.return_value = _construir_saldo_modelo()
    cliente_http.consultar_empresa_remota.return_value = {"nit": "901548231", "apertura_bloqueada": 1}

    servicio = SaldoInicialServicio(repositorio_saldos, cliente_http)

    with pytest.raises(ExcepcionRecursoBloqueado) as error_capturado:
        servicio.eliminar_borrador_saldo("SI-00101", "token_valido")

    assert error_capturado.value.codigo_http == 423
    repositorio_saldos.eliminar_saldo_inicial_borrador.assert_not_called()