from urllib.parse import quote
from seguridad import guardia_agw


def test_obtener_url_agw_respeta_prioridad(monkeypatch):
    monkeypatch.delenv("AGW_URL", raising=False)
    monkeypatch.delenv("URL_AGW_USUARIOS", raising=False)
    monkeypatch.setenv("URL_BASE_AGW_USUARIOS", "http://127.0.0.1:9000/")
    assert guardia_agw.obtener_url_agw() == "http://127.0.0.1:9000/agw/verificar-acceso"

    monkeypatch.setenv("URL_AGW_USUARIOS", "http://127.0.0.1:8000/agw/verificar-acceso")
    assert guardia_agw.obtener_url_agw() == "http://127.0.0.1:8000/agw/verificar-acceso"


def test_token_braille_codificable_en_header_http():
    token_braille = "W1.⣘⠇⠬⣟⣅⠑⡮⣞⢩⢢⡂⣁⢞⢄"
    cabecera = f"Bearer {quote(token_braille, safe='.')}"
    assert cabecera.encode("latin-1")


def test_verificar_acceso_usa_modulo_iva_y_propaga_token_renovado(monkeypatch):
    llamadas = []

    def fake_consultar(token, modulo_agw):
        llamadas.append((token, modulo_agw))
        return {
            "ok": True,
            "codigo": 200,
            "id_usuario": "USR000001",
            "nombre": "Jehan Henao",
            "rol": "CONTADOR",
            "autorizado_por": "USR000001 (CONTADOR)",
            "jti": "jti-123",
            "token": "W1.renovado"
        }

    monkeypatch.setattr(guardia_agw, "_consultar_agw", fake_consultar)
    res = guardia_agw.verificar_acceso_modulo("W1.actual", "iva_gestion")
    assert res["ok"] is True
    assert res["token"] == "W1.renovado"
    assert llamadas == [("W1.actual", "iva")]


def test_verificar_acceso_fallback_a_empresas_si_agw_legado_devuelve_404(monkeypatch):
    llamadas = []

    def fake_consultar(token, modulo_agw):
        llamadas.append(modulo_agw)
        if modulo_agw == "iva":
            return {"ok": False, "codigo": 404, "error": "Modulo no registrado en el AGW."}
        return {
            "ok": True,
            "codigo": 200,
            "id_usuario": "USR000002",
            "rol": "VENDEDORES",
            "autorizado_por": "USR000002 (VENDEDORES)",
        }

    monkeypatch.setattr(guardia_agw, "_consultar_agw", fake_consultar)
    res = guardia_agw.verificar_acceso_modulo("W1.vendedor", "iva_gestion")
    assert llamadas == ["iva", "empresas"]
    assert res["ok"] is False
    assert res["codigo"] == 403
