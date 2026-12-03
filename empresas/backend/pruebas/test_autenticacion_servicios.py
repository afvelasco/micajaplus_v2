import json
from unittest.mock import MagicMock
import urllib.request

import pytest

from seguridad import autenticacion
from seguridad.cliente_http_servicios import ClienteHttpServicios


def test_consultar_agw_codifica_token_en_autorizacion(monkeypatch):
    respuesta = MagicMock()
    respuesta.__enter__.return_value = respuesta
    respuesta.read.return_value = b'{"ok": true}'
    urlopen = MagicMock(return_value=respuesta)
    monkeypatch.setattr(urllib.request, "urlopen", urlopen)

    resultado = autenticacion.consultar_agw_usuarios("Bearer token/valor=")

    peticion = urlopen.call_args.args[0]
    assert peticion.get_header("Authorization") == "Bearer token%2Fvalor%3D"
    assert json.loads(peticion.data)["token"] == "token/valor="
    assert resultado == {"ok": True}


def test_cliente_http_configura_urls_y_codifica_token(monkeypatch):
    monkeypatch.setenv("URL_BASE_AGW_USUARIOS", "http://agw.test/")
    monkeypatch.setenv("URL_BASE_MS_EMPRESAS", "http://empresas.test/")

    cliente = ClienteHttpServicios()

    assert cliente._url_agw_usuarios == "http://agw.test"
    assert cliente._url_ms_empresas == "http://empresas.test"
    assert cliente._cabecera_autorizacion("Bearer token/valor=") == (
        "Bearer token%2Fvalor%3D"
    )


@pytest.mark.parametrize(
    ("metodo", "argumentos"),
    [
        (
            "vincular_usuario_creador_en_agw",
            ("Bearer token/valor=", "link", "user", "nit", "ADMIN"),
        ),
        ("consultar_empresa_remota", ("Bearer token/valor=", "nit")),
        ("notificar_bloqueo_apertura_empresa", ("Bearer token/valor=", "nit")),
    ],
)
def test_cliente_http_codifica_token_en_peticiones_salientes(
    metodo, argumentos
):
    cliente = ClienteHttpServicios()
    ejecutar = MagicMock(return_value=(200, {}))
    cliente._ejecutar_peticion_json = ejecutar

    getattr(cliente, metodo)(*argumentos)

    cabeceras = ejecutar.call_args.kwargs["cabeceras_extra"]
    assert cabeceras["Authorization"] == "Bearer token%2Fvalor%3D"
