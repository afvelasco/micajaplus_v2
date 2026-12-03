import pytest
from seguridad.cifrado_bytes import generar_hash_contrasena
from seguridad.token_identidad import (
    generar_token_identidad,
    verificar_token_identidad,
)
from servicios import autenticacion_servicio, gestion_usuario_servicio


@pytest.fixture(autouse=True)
def limpiar_estado_recuperacion():
    autenticacion_servicio._ALMACEN_CODIGOS.clear()
    autenticacion_servicio._COOLDOWN_REENVIO.clear()
    autenticacion_servicio._SOLICITUDES_CORREO.clear()
    autenticacion_servicio._SOLICITUDES_GLOBAL.clear()
    yield
    autenticacion_servicio._ALMACEN_CODIGOS.clear()
    autenticacion_servicio._COOLDOWN_REENVIO.clear()
    autenticacion_servicio._SOLICITUDES_CORREO.clear()
    autenticacion_servicio._SOLICITUDES_GLOBAL.clear()


def test_login_exitoso_web(monkeypatch):
    hash_real = generar_hash_contrasena("ClaveValida123!")
    usuario_falso = {
        "id_usuario": "USR000001",
        "nombre": "Contador Prueba",
        "identificacion": "1002003004",
        "correo_electronico": "contador@micajaplus.com",
        "contrasena": hash_real,
        "rol": "CONTADOR",
        "estado": "ACTIVO",
    }

    monkeypatch.setattr(
        autenticacion_servicio,
        "obtener_por_identificacion",
        lambda *_args, **_kwargs: usuario_falso,
    )
    monkeypatch.setattr(
        autenticacion_servicio,
        "listar_empresas_de_usuario",
        lambda *_args, **_kwargs: [
            {"nit": "900123456", "rol": "CONTADOR", "estado": "ACTIVO"}
        ],
    )

    res = autenticacion_servicio.autenticar_usuario_login(
        "1002003004", "ClaveValida123!", "WEB"
    )
    assert res["ok"] is True
    assert res["codigo"] == 200
    assert res["plataforma"] == "WEB"
    assert res["token"]
    assert res["usuario"]["id_usuario"] == "USR000001"


def test_login_contrasena_incorrecta(monkeypatch):
    hash_real = generar_hash_contrasena("ClaveValida123!")
    usuario_falso = {
        "id_usuario": "USR000001",
        "nombre": "Contador Prueba",
        "identificacion": "1002003004",
        "correo_electronico": "contador@micajaplus.com",
        "contrasena": hash_real,
        "rol": "CONTADOR",
        "estado": "ACTIVO",
    }

    monkeypatch.setattr(
        autenticacion_servicio,
        "obtener_por_identificacion",
        lambda *_args, **_kwargs: usuario_falso,
    )

    res = autenticacion_servicio.autenticar_usuario_login(
        "1002003004", "ClaveMala999", "WEB"
    )
    assert res["ok"] is False
    assert res["codigo"] == 401


def test_login_usuario_inactivo(monkeypatch):
    hash_real = generar_hash_contrasena("ClaveValida123!")
    usuario_inactivo = {
        "id_usuario": "USR000002",
        "nombre": "Usuario Inactivo",
        "identificacion": "2003004005",
        "correo_electronico": "inactivo@micajaplus.com",
        "contrasena": hash_real,
        "rol": "CONTADOR",
        "estado": "INACTIVO",
    }

    monkeypatch.setattr(
        autenticacion_servicio,
        "obtener_por_identificacion",
        lambda *_args, **_kwargs: usuario_inactivo,
    )

    res = autenticacion_servicio.autenticar_usuario_login(
        "2003004005", "ClaveValida123!", "WEB"
    )
    assert res["ok"] is False
    assert res["codigo"] == 401


def test_modificar_estado_usuario_datos_invalidos():
    token_contador = generar_token_identidad("USR000001", "CONTADOR", uso="SESION_WEB")
    res = gestion_usuario_servicio.modificar_estado_usuario(token_contador, datos={})
    assert res["ok"] is False
    assert res["codigo"] == 400


def test_solicitar_recuperacion_enlace_respeta_cooldown(monkeypatch):
    usuario_falso = {
        "id_usuario": "USR000001",
        "nombre": "Contador Prueba",
        "correo_electronico": "contador@micajaplus.com",
        "rol": "CONTADOR",
        "estado": "ACTIVO",
    }

    monkeypatch.setattr(
        autenticacion_servicio,
        "obtener_por_correo",
        lambda _correo: usuario_falso,
    )
    monkeypatch.setattr(
        autenticacion_servicio,
        "_enviar_correo_recuperacion",
        lambda **_kwargs: True,
    )

    primero = autenticacion_servicio.solicitar_recuperacion_clave(
        "contador@micajaplus.com"
    )
    segundo = autenticacion_servicio.solicitar_recuperacion_clave(
        "contador@micajaplus.com"
    )

    assert primero["ok"] is True
    assert primero["codigo"] == 200
    assert segundo["ok"] is False
    assert segundo["codigo"] == 429
    assert segundo["cooldown_segundos"] > 0


def test_solicitar_y_verificar_codigo_recuperacion_exitoso(monkeypatch):
    usuario_falso = {
        "id_usuario": "USR000001",
        "nombre": "Contador Prueba",
        "correo_electronico": "contador@micajaplus.com",
        "rol": "CONTADOR",
        "estado": "ACTIVO",
    }
    capturado = {}

    monkeypatch.setattr(
        autenticacion_servicio,
        "obtener_por_correo",
        lambda _correo: usuario_falso,
    )
    monkeypatch.setattr(
        autenticacion_servicio,
        "obtener_por_id",
        lambda _id: usuario_falso,
    )

    def _simular_envio(destinatario, nombre, codigo):
        capturado["destinatario"] = destinatario
        capturado["codigo"] = codigo
        return True

    monkeypatch.setattr(
        autenticacion_servicio,
        "_enviar_correo_codigo",
        _simular_envio,
    )

    res_solicitud = autenticacion_servicio.solicitar_codigo_recuperacion(
        "contador@micajaplus.com"
    )
    assert res_solicitud["ok"] is True
    assert res_solicitud["codigo"] == 200
    assert len(capturado["codigo"]) == 4
    assert capturado["codigo"].isdigit()

    res_verificacion = autenticacion_servicio.verificar_codigo_recuperacion(
        "contador@micajaplus.com", capturado["codigo"]
    )
    assert res_verificacion["ok"] is True
    assert res_verificacion["codigo"] == 200
    assert res_verificacion["token_recuperacion"]

    datos_token = verificar_token_identidad(
        res_verificacion["token_recuperacion"], uso_esperado="RECUPERACION"
    )
    assert datos_token is not None
    assert datos_token["sub"] == "USR000001"


def test_solicitar_codigo_respeta_cooldown(monkeypatch):
    usuario_falso = {
        "id_usuario": "USR000001",
        "nombre": "Contador Prueba",
        "correo_electronico": "contador@micajaplus.com",
        "rol": "CONTADOR",
        "estado": "ACTIVO",
    }

    monkeypatch.setattr(
        autenticacion_servicio,
        "obtener_por_correo",
        lambda _correo: usuario_falso,
    )
    monkeypatch.setattr(
        autenticacion_servicio,
        "_enviar_correo_codigo",
        lambda **_kwargs: True,
    )

    primero = autenticacion_servicio.solicitar_codigo_recuperacion(
        "contador@micajaplus.com"
    )
    segundo = autenticacion_servicio.solicitar_codigo_recuperacion(
        "contador@micajaplus.com"
    )

    assert primero["ok"] is True
    assert segundo["ok"] is False
    assert segundo["codigo"] == 429
    assert segundo["cooldown_segundos"] > 0


def test_verificar_codigo_incorrecto_devuelve_401(monkeypatch):
    usuario_falso = {
        "id_usuario": "USR000001",
        "nombre": "Contador Prueba",
        "correo_electronico": "contador@micajaplus.com",
        "rol": "CONTADOR",
        "estado": "ACTIVO",
    }
    codigo_real = {"valor": ""}

    monkeypatch.setattr(
        autenticacion_servicio,
        "obtener_por_correo",
        lambda _correo: usuario_falso,
    )

    def _simular_envio(destinatario, nombre, codigo):
        codigo_real["valor"] = codigo
        return True

    monkeypatch.setattr(
        autenticacion_servicio,
        "_enviar_correo_codigo",
        _simular_envio,
    )

    autenticacion_servicio.solicitar_codigo_recuperacion("contador@micajaplus.com")
    codigo_erroneo = "0000" if codigo_real["valor"] != "0000" else "9999"

    res = autenticacion_servicio.verificar_codigo_recuperacion(
        "contador@micajaplus.com", codigo_erroneo
    )
    assert res["ok"] is False
    assert res["codigo"] == 401


def test_solicitar_codigo_correo_inexistente_respuesta_opaca(monkeypatch):
    envio_llamado = {"llamado": False}

    monkeypatch.setattr(
        autenticacion_servicio,
        "obtener_por_correo",
        lambda _correo: None,
    )

    def _no_debe_enviarse(**_kwargs):
        envio_llamado["llamado"] = True
        return True

    monkeypatch.setattr(
        autenticacion_servicio,
        "_enviar_correo_codigo",
        _no_debe_enviarse,
    )

    res = autenticacion_servicio.solicitar_codigo_recuperacion("noexiste@micajaplus.com")
    assert res["ok"] is True
    assert res["codigo"] == 200
    assert res["mensaje"] == autenticacion_servicio.RESPUESTA_CODIGO_ENVIADO
    assert envio_llamado["llamado"] is False