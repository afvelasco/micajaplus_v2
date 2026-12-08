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


ROL_ADMINISTRADOR_COMPRAS = "CONTADOR"
ROLES_PERMITIDOS_COMPRAS = frozenset({"CONTADOR", "AUXILIAR", "ALMACEN"})


def rol_efectivo(sesion_agw: dict) -> str:
    """Rol con el que opera el usuario en la empresa autorizada (o el rol global si no hay empresa)."""
    return str(
        (sesion_agw or {}).get("rol_en_empresa") or (sesion_agw or {}).get("rol") or ""
    ).strip().upper()


def exigir_rol_contador(sesion_agw: dict) -> dict | None:
    """Devuelve una respuesta 403 si el usuario no es CONTADOR; None si esta autorizado."""
    if rol_efectivo(sesion_agw) == ROL_ADMINISTRADOR_COMPRAS:
        return None
    return {
        "ok": False,
        "codigo": 403,
        "error": "Solo el rol CONTADOR puede realizar esta accion en el modulo de Compras.",
    }


def resolver_nit_sesion(sesion_agw: dict, nit_solicitado: object = None) -> tuple[str | None, dict | None]:
    """Fija la empresa de trabajo a la autorizada por el AGW e impide operar sobre otra distinta."""
    nit_sesion = str((sesion_agw or {}).get("nit_autorizado") or "").strip()
    nit_pedido = str(nit_solicitado or "").strip()
    if nit_sesion and nit_pedido and nit_pedido != nit_sesion:
        return None, {
            "ok": False,
            "codigo": 403,
            "error": "La empresa indicada no coincide con la empresa autorizada para la sesion.",
            "redirigir_a": "/dashboard_principal.html",
        }
    return (nit_sesion or nit_pedido or None), None


def registro_pertenece_a_empresa(registro: dict | None, sesion_agw: dict) -> bool:
    """True si el registro (proveedor, item o compra) pertenece a la empresa autorizada en la sesion."""
    if not isinstance(registro, dict):
        return False
    nit_sesion = str((sesion_agw or {}).get("nit_autorizado") or "").strip()
    nit_registro = registro.get("nit_empresa")
    if not nit_sesion or nit_registro is None:
        return True
    return str(nit_registro).strip() == nit_sesion


def exigir_sesion_agw(nombre_modulo: str):
    """Decorador que delega autenticacion, rol y vinculo de empresa al AGW de Usuarios."""

    def decorador(funcion_del_modulo):
        @wraps(funcion_del_modulo)
        def envoltura(token: str, *args, **kwargs):
            nit = str(kwargs.pop("nit", "") or "").strip()
            requerir_nit = bool(kwargs.pop("requerir_nit", False))
            autorizacion = consultar_agw_usuarios(token, nombre_modulo, nit)
            if not autorizacion.get("ok"):
                return autorizacion
            if nombre_modulo == "compras" and rol_efectivo(autorizacion) not in ROLES_PERMITIDOS_COMPRAS:
                return {
                    "ok": False,
                    "codigo": 403,
                    "error": f"El rol '{rol_efectivo(autorizacion)}' no tiene autorizacion para operar en Compras en esta empresa.",
                    "redirigir_a": "/dashboard_principal.html",
                }
            if requerir_nit and not nit:
                return {
                    "ok": False,
                    "codigo": 400,
                    "error": "Debe seleccionar una empresa activa (nit_empresa) antes de operar en Compras.",
                    "redirigir_a": "/dashboard_principal.html",
                }
            return funcion_del_modulo(sesion_agw=autorizacion, *args, **kwargs)

        return envoltura

    return decorador
