from functools import wraps
import json
import os
import urllib.error
import urllib.request

from compras.configuracion import cargar_variables_entorno

cargar_variables_entorno()

URL_AGW_USUARIOS = os.getenv(
    "URL_AGW_USUARIOS", "http://127.0.0.1:8000/agw/verificar-acceso"
)


def _modo_dev_sin_agw_activo() -> bool:
    return os.getenv("COMPRAS_MODO_DEV_SIN_AGW", "false").strip().lower() == "true"


def consultar_agw_usuarios(token: str, modulo: str, nit_empresa: str = "") -> dict:
    """Valida la sesion con el guardia de Usuarios via AGW HTTP o localmente."""
    cuerpo = json.dumps({"token": token, "modulo": modulo, "nit": nit_empresa}).encode("utf-8")
    peticion = urllib.request.Request(
        URL_AGW_USUARIOS,
        data=cuerpo,
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "Authorization-Cliente-Interno": "compras"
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
        if _modo_dev_sin_agw_activo():
            return {
                "ok": True,
                "codigo": 200,
                "id_usuario": "USU000001",
                "rol": "CONTADOR",
                "rol_en_empresa": "CONTADOR",
                "nit_autorizado": nit_empresa or "900100001",
                "autorizado_por": "USU000001 (CONTADOR)",
                "modulo": modulo,
            }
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
