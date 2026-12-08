import time
import pytest
from seguridad import token_identidad
from seguridad.cifrado_bytes import (
    codificar_braille,
    decodificar_braille,
    generar_hash_contrasena,
    verificar_contrasena,
    validar_politica_contrasena,
)
from seguridad.token_identidad import (
    generar_token_identidad,
    verificar_token_identidad,
    revocar_token_jti,
    revocar_sesiones_usuario,
    limpiar_revocaciones,
)
from seguridad.guardia_agw import (
    verificar_acceso_modulo,
    proteger_inicio_modulo,
)


@pytest.fixture(autouse=True)
def reset_revocaciones():
    limpiar_revocaciones()
    yield
    limpiar_revocaciones()


def test_braille_ida_y_vuelta():
    original = b"MiCajaPlus-2026-\x00\xff\x7f"
    codificado = codificar_braille(original)
    assert isinstance(codificado, str)
    assert decodificar_braille(codificado) == original


def test_braille_invalido_lanza_error():
    with pytest.raises(ValueError):
        decodificar_braille("texto-no-braille-123")


def test_hash_y_verificacion_contrasena():
    clave = "ClaveSegura#2026"
    hash_generado = generar_hash_contrasena(clave)
    assert hash_generado != clave
    assert verificar_contrasena(clave, hash_generado) is True
    assert verificar_contrasena("ClaveIncorrecta#2026", hash_generado) is False


def test_politica_contrasena_rechaza_claves_cortas_o_vacias():
    with pytest.raises(ValueError):
        validar_politica_contrasena("1234567")
    with pytest.raises(ValueError):
        validar_politica_contrasena("        ")
    validar_politica_contrasena("ClaveSegura#2026")


def test_token_web_valido_y_canal_incorrecto():
    token = generar_token_identidad("USR000001", "CONTADOR", uso="SESION_WEB")
    datos = verificar_token_identidad(token, uso_esperado="SESION_WEB")
    assert datos is not None
    assert datos["sub"] == "USR000001"
    assert datos["rol"] == "CONTADOR"
    assert len(datos["jti"]) == 32

    assert verificar_token_identidad(token, uso_esperado="RECUPERACION") is None


def test_token_manipulado_es_rechazado():
    token = generar_token_identidad("USR000002", "CONTADOR", uso="SESION_WEB")
    alterado = token[:-1] + ("⠀" if token[-1] != "⠀" else "⠁")
    assert verificar_token_identidad(alterado, uso_esperado="SESION_WEB") is None


def test_token_expirado_es_rechazado(monkeypatch):
    ahora = int(time.time())
    token = generar_token_identidad(
        "USR000003",
        "AUXILIAR",
        uso="SESION_WEB",
        expiracion_absoluta=ahora + 5,
    )
    monkeypatch.setattr(token_identidad.time, "time", lambda: ahora + 60)
    assert verificar_token_identidad(token, uso_esperado="SESION_WEB") is None


def test_revocacion_jti_y_sesiones_usuario():
    token = generar_token_identidad("USR000004", "CONTADOR", uso="SESION_WEB")
    datos = verificar_token_identidad(token, uso_esperado="SESION_WEB")
    assert datos is not None

    assert revocar_token_jti(datos["jti"], datos["exp"]) is True
    assert revocar_token_jti(datos["jti"], datos["exp"]) is False
    assert verificar_token_identidad(token, uso_esperado="SESION_WEB") is None

    token2 = generar_token_identidad("USR000005", "CONTADOR", uso="SESION_WEB")
    assert verificar_token_identidad(token2, uso_esperado="SESION_WEB") is not None
    revocar_sesiones_usuario("USR000005")
    assert verificar_token_identidad(token2, uso_esperado="SESION_WEB") is None


def test_guardia_agw_rbac():
    token_contador = generar_token_identidad("USR000001", "CONTADOR", uso="SESION_WEB")
    res_ok = verificar_acceso_modulo(token_contador, "usuarios")
    assert res_ok["ok"] is True

    res_sin_token = verificar_acceso_modulo("", "usuarios")
    assert res_sin_token["ok"] is False
    assert res_sin_token["codigo"] == 401


def test_guardia_agw_permite_auxiliar_en_ventas():
    token_auxiliar = generar_token_identidad("USR000002", "AUXILIAR", uso="SESION_WEB")

    resultado = verificar_acceso_modulo(token_auxiliar, "ventas")

    assert resultado["ok"] is True
    assert resultado["rol"] == "AUXILIAR"


def test_decorador_proteger_inicio_modulo():
    @proteger_inicio_modulo("usuarios")
    def accion_protegida(sesion: dict, valor: int) -> dict:
        return {
            "ok": True,
            "codigo": 200,
            "id_usuario": sesion["id_usuario"],
            "valor": valor,
        }

    token_contador = generar_token_identidad("USR000010", "CONTADOR", uso="SESION_WEB")
    resultado = accion_protegida(token_contador, valor=42)
    assert resultado["ok"] is True
    assert resultado["id_usuario"] == "USR000010"
    assert resultado["valor"] == 42

    denegado = accion_protegida("token_falso", valor=42)
    assert denegado["ok"] is False
    assert denegado["codigo"] == 401

def test_sesion_unica_cierra_sesion_anterior_del_mismo_usuario():
    t1 = generar_token_identidad("USR000099", "CONTADOR", uso="SESION_WEB")
    assert verificar_token_identidad(t1, uso_esperado="SESION_WEB") is not None

    t2 = generar_token_identidad("USR000099", "CONTADOR", uso="SESION_WEB")
    assert verificar_token_identidad(t1, uso_esperado="SESION_WEB") is None
    assert verificar_token_identidad(t2, uso_esperado="SESION_WEB") is not None