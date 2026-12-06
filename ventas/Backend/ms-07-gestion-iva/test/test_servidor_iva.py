import json
import threading
import urllib.error
import urllib.request
import pytest
import servidor_iva


@pytest.fixture(scope="module")
def url_servidor():
    servidor = servidor_iva.ServidorIVA(("127.0.0.1", 0), servidor_iva.ManejadorMicroservicioIVA)
    puerto = servidor.server_address[1]
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    yield f"http://127.0.0.1:{puerto}"
    servidor.shutdown()
    servidor.server_close()


def test_salud_devuelve_200_y_cabeceras_seguridad(url_servidor):
    with urllib.request.urlopen(f"{url_servidor}/salud", timeout=5) as resp:
        assert resp.status == 200
        assert resp.headers.get("X-Content-Type-Options") == "nosniff"
        assert resp.headers.get("X-Frame-Options") == "DENY"
        assert resp.headers.get("Cache-Control") == "no-store"
        cuerpo = json.loads(resp.read().decode("utf-8"))
        assert cuerpo["ok"] is True
        assert cuerpo["servicio"] == "ms-07-gestion-iva"


def test_put_y_delete_bloqueados_405(url_servidor):
    for metodo in ("PUT", "DELETE"):
        req = urllib.request.Request(f"{url_servidor}/api/v1/iva/IVA000001", method=metodo)
        with pytest.raises(urllib.error.HTTPError) as exc:
            urllib.request.urlopen(req, timeout=5)
        assert exc.value.code == 405


def test_post_sin_content_type_json_devuelve_415(url_servidor):
    req = urllib.request.Request(
        f"{url_servidor}/api/v1/iva",
        data=b"nombre=IVA&porcentaje=19",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    with pytest.raises(urllib.error.HTTPError) as exc:
        urllib.request.urlopen(req, timeout=5)
    assert exc.value.code == 415


def test_options_cors_origen_permitido_con_credenciales(url_servidor, monkeypatch):
    monkeypatch.setenv("CORS_ORIGENES", "http://127.0.0.1:8080")
    req = urllib.request.Request(
        f"{url_servidor}/api/v1/iva",
        headers={"Origin": "http://127.0.0.1:8080"},
        method="OPTIONS",
    )
    with urllib.request.urlopen(req, timeout=5) as resp:
        assert resp.status == 204
        assert resp.headers.get("Access-Control-Allow-Origin") == "http://127.0.0.1:8080"
        assert resp.headers.get("Access-Control-Allow-Credentials") == "true"


def test_get_acepta_cookie_agw_sesion_y_propaga_renovacion(url_servidor, monkeypatch):
    monkeypatch.setattr(servidor_iva, "iniciar_conexion_request", lambda: None)
    monkeypatch.setattr(servidor_iva, "cerrar_conexion_request", lambda: None)

    tokens_recibidos = []

    def fake_listar(token, filtros=None):
        tokens_recibidos.append(token)
        return {
            "ok": True,
            "codigo": 200,
            "alcance": "GLOBAL",
            "puede_administrar": True,
            "total": 0,
            "ivas": [],
            "_token_renovado": "W1.renovado_braille_⣘"
        }

    monkeypatch.setattr(servidor_iva, "listar_catalogo_iva", fake_listar)

    req = urllib.request.Request(
        f"{url_servidor}/api/v1/iva",
        headers={"Cookie": "agw_sesion=W1.cookie_token"},
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=5) as resp:
        assert resp.status == 200
        assert tokens_recibidos == ["W1.cookie_token"]
        cookie_hdr = resp.headers.get("Set-Cookie", "")
        assert "agw_sesion=W1.renovado_braille_" in cookie_hdr
        assert "HttpOnly" in cookie_hdr
        cuerpo = json.loads(resp.read().decode("utf-8"))
        assert "_token_renovado" not in cuerpo
