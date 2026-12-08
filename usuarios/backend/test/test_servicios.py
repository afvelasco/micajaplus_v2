import pytest
from seguridad.cifrado_bytes import generar_hash_contrasena
from seguridad.token_identidad import (
    generar_token_identidad,
    verificar_token_identidad,
    limpiar_revocaciones,
)
from servicios import autenticacion_servicio, gestion_usuario_servicio


@pytest.fixture(autouse=True)
def limpiar_estado_seguridad():
    autenticacion_servicio._ALMACEN_CODIGOS.clear()
    autenticacion_servicio._COOLDOWN_REENVIO.clear()
    autenticacion_servicio._INTENTOS_VERIFICAR_CORREO.clear()
    autenticacion_servicio._INTENTOS_VERIFICAR_IP.clear()
    autenticacion_servicio._SOLICITUDES_CORREO.clear()
    autenticacion_servicio._SOLICITUDES_IP.clear()
    autenticacion_servicio._SOLICITUDES_GLOBAL.clear()
    autenticacion_servicio._FALLOS_LOGIN_CUENTA.clear()
    autenticacion_servicio._INTENTOS_LOGIN_IP.clear()
    limpiar_revocaciones()
    yield
    autenticacion_servicio._ALMACEN_CODIGOS.clear()
    autenticacion_servicio._COOLDOWN_REENVIO.clear()
    autenticacion_servicio._INTENTOS_VERIFICAR_CORREO.clear()
    autenticacion_servicio._INTENTOS_VERIFICAR_IP.clear()
    autenticacion_servicio._SOLICITUDES_CORREO.clear()
    autenticacion_servicio._SOLICITUDES_IP.clear()
    autenticacion_servicio._SOLICITUDES_GLOBAL.clear()
    autenticacion_servicio._FALLOS_LOGIN_CUENTA.clear()
    autenticacion_servicio._INTENTOS_LOGIN_IP.clear()
    limpiar_revocaciones()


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


def test_login_bloqueo_fuerza_bruta_devuelve_429(monkeypatch):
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

    for _ in range(autenticacion_servicio.LOGIN_MAX_FALLOS_CUENTA):
        res = autenticacion_servicio.autenticar_usuario_login("1002003004", "MalaClave!", "WEB")
        assert res["codigo"] == 401

    bloqueado = autenticacion_servicio.autenticar_usuario_login("1002003004", "ClaveValida123!", "WEB")
    assert bloqueado["ok"] is False
    assert bloqueado["codigo"] == 429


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


def test_modificar_estado_usuario_datos_invalidos(monkeypatch):
    monkeypatch.setattr(
        gestion_usuario_servicio,
        "obtener_por_id",
        lambda _id: {"id_usuario": "USR000001", "rol": "CONTADOR", "estado": "ACTIVO"},
    )
    token_contador = generar_token_identidad("USR000001", "CONTADOR", uso="SESION_WEB")
    res = gestion_usuario_servicio.modificar_estado_usuario(token_contador, datos={})
    assert res["ok"] is False
    assert res["codigo"] == 400


def test_modificar_estado_usuario_bloquea_contador_inactivo(monkeypatch):
    monkeypatch.setattr(
        gestion_usuario_servicio,
        "obtener_por_id",
        lambda _id: {"id_usuario": "USR000001", "rol": "CONTADOR", "estado": "INACTIVO"},
    )
    token_contador = generar_token_identidad("USR000001", "CONTADOR", uso="SESION_WEB")
    res = gestion_usuario_servicio.modificar_estado_usuario(
        token_contador,
        datos={"id_usuario": "USR000002", "estado": "INACTIVO"},
    )
    assert res["ok"] is False
    assert res["codigo"] == 401


def test_autorizar_agw_rechaza_desfase_de_rol(monkeypatch):
    monkeypatch.setattr(
        autenticacion_servicio,
        "obtener_por_id",
        lambda _id: {"id_usuario": "USR000001", "nombre": "Ana", "rol": "AUXILIAR", "estado": "ACTIVO"},
    )
    token_viejo = generar_token_identidad("USR000001", "CONTADOR", uso="SESION_WEB")
    res = autenticacion_servicio.autorizar_peticion_agw(token_viejo, "usuarios")
    assert res["ok"] is False
    assert res["codigo"] == 401


def test_solicitar_recuperacion_bloquea_url_base_maliciosa(monkeypatch):
    usuario_falso = {
        "id_usuario": "USR000001",
        "nombre": "Contador Prueba",
        "correo_electronico": "contador@micajaplus.com",
        "rol": "CONTADOR",
        "estado": "ACTIVO",
    }
    url_capturada = {"valor": ""}

    monkeypatch.setattr(
        autenticacion_servicio,
        "obtener_por_correo",
        lambda _correo: usuario_falso,
    )

    def _capturar(destinatario, nombre, url_recuperacion):
        url_capturada["valor"] = url_recuperacion
        return True

    monkeypatch.setattr(
        autenticacion_servicio,
        "_enviar_correo_recuperacion",
        _capturar,
    )

    res = autenticacion_servicio.solicitar_recuperacion_clave(
        "contador@micajaplus.com",
        url_base_cliente="https://atacante.evil.com/phish",
    )
    assert res["ok"] is True
    assert "atacante.evil.com" not in url_capturada["valor"]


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


def test_confirmar_nueva_clave_consume_token_r1_e_invalida_sesiones(monkeypatch):
    usuario_falso = {
        "id_usuario": "USR000001",
        "nombre": "Contador Prueba",
        "correo_electronico": "contador@micajaplus.com",
        "rol": "CONTADOR",
        "estado": "ACTIVO",
    }
    monkeypatch.setattr(
        autenticacion_servicio,
        "obtener_por_id",
        lambda _id: usuario_falso,
    )
    monkeypatch.setattr(
        autenticacion_servicio,
        "actualizar_contrasena",
        lambda *_args, **_kwargs: True,
    )

    token_sesion_previa = generar_token_identidad("USR000001", "CONTADOR", uso="SESION_WEB")
    token_r1 = generar_token_identidad("USR000001", "CONTADOR", uso="RECUPERACION")

    corta = autenticacion_servicio.confirmar_nueva_clave(token_r1, "123")
    assert corta["ok"] is False
    assert corta["codigo"] == 400

    primero = autenticacion_servicio.confirmar_nueva_clave(token_r1, "NuevaClaveSegura123")
    assert primero["ok"] is True
    assert primero["codigo"] == 200

    reuso = autenticacion_servicio.confirmar_nueva_clave(token_r1, "OtraClaveSegura456")
    assert reuso["ok"] is False
    assert reuso["codigo"] == 401

    assert verificar_token_identidad(token_sesion_previa, uso_esperado="SESION_WEB") is None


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


def test_verificar_codigo_bloquea_tras_5_intentos_con_429():
    for _ in range(autenticacion_servicio.VERIFICACION_CODIGO_MAX_INTENTOS):
        res = autenticacion_servicio.verificar_codigo_recuperacion("a@b.com", "1234", ip_cliente="10.0.0.1")
        assert res["codigo"] == 401

    bloqueado = autenticacion_servicio.verificar_codigo_recuperacion("otro@b.com", "1234", ip_cliente="10.0.0.1")
    assert bloqueado["ok"] is False
    assert bloqueado["codigo"] == 429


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


def test_contador_no_puede_crear_usuario_contador(monkeypatch):
    monkeypatch.setattr(
        gestion_usuario_servicio,
        "obtener_por_id",
        lambda _id: {"id_usuario": "USR000001", "rol": "CONTADOR", "estado": "ACTIVO"},
    )
    token_contador = generar_token_identidad("USR000001", "CONTADOR", uso="SESION_WEB")
    res = gestion_usuario_servicio.registrar_nuevo_usuario(
        token_contador,
        datos={
            "id_usuario": "USR000099",
            "nombre": "Nuevo Contador",
            "identificacion": "1234567899",
            "correo_electronico": "nuevo.contador@micajaplus.com",
            "contrasena": "ClaveValida123!",
            "rol": "CONTADOR",
        },
    )
    assert res["ok"] is False
    assert res["codigo"] == 403