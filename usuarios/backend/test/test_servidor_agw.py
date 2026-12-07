import json
import threading
import urllib.error
import urllib.parse
import urllib.request
import pytest
import servidor_agw
from seguridad.token_identidad import (
    generar_token_identidad,
    verificar_token_identidad,
    limpiar_revocaciones,
)


class _SinRedireccion(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_OPENER = urllib.request.build_opener(_SinRedireccion)


@pytest.fixture(scope="module")
def url_servidor():
    servidor = servidor_agw.ServidorAGW(("127.0.0.1", 0), servidor_agw.ManejadorAGWUsuarios)
    puerto = servidor.server_address[1]
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    yield f"http://127.0.0.1:{puerto}"
    servidor.shutdown()
    servidor.server_close()


def _esperar_redir_index(url: str, headers: dict | None = None) -> None:
    req = urllib.request.Request(url, headers=headers or {})
    with pytest.raises(urllib.error.HTTPError) as exc:
        _OPENER.open(req, timeout=5)
    assert exc.value.code == 302
    assert exc.value.headers.get("Location") == "/index.html"


def test_post_logout_devuelve_200_borra_cookie_y_revoca_token(url_servidor):
    limpiar_revocaciones()
    token = generar_token_identidad("USR000001", "CONTADOR", uso="SESION_WEB")
    token_header = urllib.parse.quote(token, safe=".")
    req = urllib.request.Request(
        f"{url_servidor}/agw/logout",
        data=b"{}",
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token_header}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=5) as resp:
        assert resp.status == 200
        cookie = resp.headers.get("Set-Cookie", "")
        assert "Max-Age=0" in cookie
        assert resp.headers.get("X-Content-Type-Options") == "nosniff"
        assert resp.headers.get("X-Frame-Options") == "DENY"
        assert resp.headers.get("Cache-Control") == "no-store"
        cuerpo = json.loads(resp.read().decode("utf-8"))
        assert cuerpo["ok"] is True

    assert verificar_token_identidad(token, uso_esperado="SESION_WEB") is None


def test_post_login_agw_directo_redirige_a_entrada_web(url_servidor, monkeypatch):
    destino = "http://127.0.0.1:8080/dashboard_principal.html"
    monkeypatch.setattr(
        servidor_agw,
        "autenticar_usuario_login",
        lambda *args, **kwargs: {
            "ok": True,
            "token": "token-prueba",
            "plataforma": "WEB",
        },
    )
    monkeypatch.setattr(servidor_agw, "iniciar_conexion_request", lambda: None)
    monkeypatch.setattr(servidor_agw, "cerrar_conexion_request", lambda: None)
    monkeypatch.setattr(servidor_agw, "_URL_FRONTEND_EMPRESAS", destino)
    req = urllib.request.Request(
        f"{url_servidor}/agw/login",
        data=b'{"identificacion":"123","contrasena":"clave"}',
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    with urllib.request.urlopen(req, timeout=5) as resp:
        resultado = json.loads(resp.read().decode("utf-8"))

    assert resultado["redirigir_a"].startswith(destino + "#token=")


def test_post_ruta_inexistente_devuelve_404_json(url_servidor):
    req = urllib.request.Request(
        f"{url_servidor}/agw/no-existe",
        data=b"{}",
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with pytest.raises(urllib.error.HTTPError) as exc:
        urllib.request.urlopen(req, timeout=5)
    assert exc.value.code == 404


def test_post_serializado_form_urlencoded_devuelve_415(url_servidor):
    req = urllib.request.Request(
        f"{url_servidor}/agw/verificar-codigo",
        data=b"correo_electronico=a@b.com&codigo=1234",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    with pytest.raises(urllib.error.HTTPError) as exc:
        urllib.request.urlopen(req, timeout=5)
    assert exc.value.code == 415


def test_get_path_traversal_redirige_a_index(url_servidor):
    _esperar_redir_index(f"{url_servidor}/..%2f..%2f.env")


def test_get_archivo_estatico_inexistente_redirige_a_index(url_servidor):
    _esperar_redir_index(f"{url_servidor}/js/no_existe_123.js")


def test_get_directorio_estatico_redirige_a_index(url_servidor):
    _esperar_redir_index(f"{url_servidor}/js/")


def test_get_ruta_directa_desde_barra_redirige_a_index(url_servidor):
    _esperar_redir_index(f"{url_servidor}/ruta-inventada")
    _esperar_redir_index(f"{url_servidor}/recuperar.html", {"Sec-Fetch-Site": "none"})
    _esperar_redir_index(f"{url_servidor}/nuevacontra.html", {"Sec-Fetch-Site": "none"})
    _esperar_redir_index(f"{url_servidor}/crea_usuarios.html", {"Sec-Fetch-Site": "none"})
    _esperar_redir_index(f"{url_servidor}/js/form_agw.js", {"Sec-Fetch-Mode": "navigate", "Sec-Fetch-Dest": "document"})


def test_get_codigo_html_permite_recargas_con_flujo_valido(url_servidor):
    headers = {"Sec-Fetch-Site": "same-origin", "Cookie": "agw_flujo_codigo=1"}
    for _ in range(12):
        req = urllib.request.Request(f"{url_servidor}/codigo.html", headers=headers)
        with _OPENER.open(req, timeout=5) as resp:
            assert resp.status == 200


def test_get_codigo_html_sin_flujo_redirige_a_index(url_servidor):
    _esperar_redir_index(
        f"{url_servidor}/codigo.html",
        {"Sec-Fetch-Site": "same-origin"}
    )


def test_options_cors_origen_permitido_devuelve_204(url_servidor, monkeypatch):
    monkeypatch.setenv("CORS_ORIGENES", "http://127.0.0.1:5500")
    req = urllib.request.Request(
        f"{url_servidor}/agw/login",
        headers={"Origin": "http://127.0.0.1:5500"},
        method="OPTIONS",
    )
    with urllib.request.urlopen(req, timeout=5) as resp:
        assert resp.status == 204
        assert resp.headers.get("Access-Control-Allow-Origin") == "http://127.0.0.1:5500"
        assert resp.headers.get("Access-Control-Allow-Credentials") == "true"


def test_options_cors_origen_no_autorizado_no_refleja_origen(url_servidor, monkeypatch):
    monkeypatch.setenv("CORS_ORIGENES", "http://127.0.0.1:5500")
    req = urllib.request.Request(
        f"{url_servidor}/agw/login",
        headers={"Origin": "https://sitio-externo-no-autorizado.com"},
        method="OPTIONS",
    )
    with urllib.request.urlopen(req, timeout=5) as resp:
        assert resp.status == 204
        assert resp.headers.get("Access-Control-Allow-Origin") is None
        assert resp.headers.get("Access-Control-Allow-Credentials") is None
