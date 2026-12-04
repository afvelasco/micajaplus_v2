from unittest.mock import MagicMock, patch

import pytest

from modelos import ExcepcionDominio
from seguridad import ClienteHttpServicios, exigir_contexto_empresa


def test_exigir_contexto_empresa_rechaza_nit_ausente_antes_de_consultar_agw():
    cliente_http = MagicMock()

    with pytest.raises(ExcepcionDominio) as error:
        exigir_contexto_empresa(cliente_http, "token", "  ", "empresas")

    assert error.value.codigo_http == 400
    cliente_http.verificar_autorizacion_usuario_agw.assert_not_called()


def test_exigir_contexto_empresa_limpia_nit_y_reenvia_modulo():
    cliente_http = MagicMock()
    sesion = {"id_usuario": "USR001"}
    cliente_http.verificar_autorizacion_usuario_agw.return_value = sesion

    resultado = exigir_contexto_empresa(
        cliente_http, "token", " 901548231 ", "ventas"
    )

    assert resultado is sesion
    cliente_http.verificar_autorizacion_usuario_agw.assert_called_once_with(
        "token", "901548231", modulo="ventas"
    )


def test_cliente_http_envia_modulo_indicado_al_agw():
    cliente_http = ClienteHttpServicios()

    with patch(
        "seguridad.cliente_http_servicios.consultar_agw_usuarios",
        return_value={"ok": True, "id_usuario": "USR001"},
    ) as consultar_agw:
        cliente_http.verificar_autorizacion_usuario_agw(
            "token", "901548231", modulo="compras"
        )

    consultar_agw.assert_called_once_with(
        token="token",
        modulo="compras",
        nit="901548231",
    )
