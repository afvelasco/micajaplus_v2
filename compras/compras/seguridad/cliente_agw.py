from functools import wraps
import json
import os
import urllib.error
import urllib.request

URL_AGW_USUARIOS = os.getenv(
    "URL_AGW_USUARIOS", "http://143.198.8.180:8000/agw/verificar-acceso"
)


def consultar_agw_usuarios(token: str, modulo: str, nit_empresa: str = "") -> dict:
    """Valida la sesion con el guardia de Usuarios via AGW HTTP o localmente."""
    cuerpo = json.dumps({"modulo": modulo, "nit": nit_empresa}).encode("utf-8")
    peticion = urllib.request.Request(
        URL_AGW_USUARIOS,
        data=cuerpo,
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "Authorization": f"Bearer {token or ''}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(peticion, timeout=5) as respuesta:
            return json.loads(respuesta.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        try:
            datos = json.loads(err.read().decode("utf-8"))
            if isinstance(datos, dict):
                datos.setdefault("codigo", err.code)
                return datos
        except (ValueError, json.JSONDecodeError):
            pass
        return {
            "ok": False,
            "codigo": err.code,
            "error": "Acceso denegado por el AGW de Usuarios.",
            "redirigir_a": "/index.html",
        }
    except Exception:
        try:
            from login.servicios import autorizar_peticion_agw
            return autorizar_peticion_agw(token, modulo, nit_empresa)
        except Exception:
            pass
        return {
            "ok": False,
            "codigo": 503,
            "error": "El AGW de Usuarios no responde.",
            "redirigir_a": "/index.html",
        }


def exigir_sesion_agw(nombre_modulo: str):
    """Decorador que delega autenticacion, rol y vinculo de empresa al AGW de Usuarios."""

    def decorador(funcion_del_modulo):
        @wraps(funcion_del_modulo)
        def envoltura(token: str, *args, **kwargs):
            nit = kwargs.pop("nit", "")
            autorizacion = consultar_agw_usuarios(token, nombre_modulo, nit)
            if not autorizacion.get("ok"):
                return autorizacion
            return funcion_del_modulo(sesion_agw=autorizacion, *args, **kwargs)

        return envoltura

    return decorador
