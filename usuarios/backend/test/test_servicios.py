from seguridad.cifrado_bytes import generar_hash_contrasena
from seguridad.token_identidad import generar_token_identidad
from servicios import autenticacion_servicio, gestion_usuario_servicio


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