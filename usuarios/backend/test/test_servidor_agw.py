import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
import pytest
import servidor_agw


@pytest.fixture(scope="module")
def url_servidor():
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), servidor_agw.ManejadorAGWUsuarios)
    puerto = servidor.server_address[1]
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    yield f"http://127.0.0.1:{puerto}"
    servidor.shutdown()
    servidor.server_close()


def test_post_logout_devuelve_200_y_borra_cookie(url_servidor):
    req = urllib.request.Request(
        f"{url_servidor}/agw/logout",
        data=b"{}",
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=5) as resp:
        assert resp.status == 200
        cookie = resp.headers.get("Set-Cookie", "")
        assert "Max-Age=0" in cookie
        cuerpo = json.loads(resp.read().decode("utf-8"))
        assert cuerpo["ok"] is True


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


def test_get_path_traversal_devuelve_404_opaco(url_servidor):
    with pytest.raises(urllib.error.HTTPError) as exc:
        urllib.request.urlopen(f"{url_servidor}/..%2f..%2f.env", timeout=5)
    assert exc.value.code == 404
    assert exc.value.read() == b""


def test_get_archivo_estatico_inexistente_devuelve_404_opaco(url_servidor):
    with pytest.raises(urllib.error.HTTPError) as exc:
        urllib.request.urlopen(f"{url_servidor}/js/no_existe_123.js", timeout=5)
    assert exc.value.code == 404
    assert exc.value.read() == b""


def test_get_directorio_estatico_devuelve_404_opaco(url_servidor):
    with pytest.raises(urllib.error.HTTPError) as exc:
        urllib.request.urlopen(f"{url_servidor}/js/", timeout=5)
    assert exc.value.code == 404
    assert exc.value.read() == b""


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