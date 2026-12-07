from functools import wraps
from seguridad.autenticacion import consultar_agw_usuarios

ROLES_PERMITIDOS = frozenset({"CONTADOR"})


def verificar_acceso_reportes(token: str, nit: str) -> dict:
    token_limpio = (token or "").strip()
    nit_limpio = (nit or "").strip()

    if not token_limpio:
        return {"ok": False, "codigo": 401, "error": "Token de autenticación requerido."}
    if not nit_limpio:
        return {"ok": False, "codigo": 400, "error": "El NIT de la empresa es obligatorio."}

    datos = consultar_agw_usuarios(token_limpio, modulo="empresas", nit=nit_limpio)
    if not datos.get("ok"):
        return {
            "ok": False,
            "codigo": int(datos.get("codigo", 403)),
            "error": datos.get("error") or "Acceso denegado.",
        }

    rol = str(
        datos.get("rol_en_empresa")
        or datos.get("rol")
        or datos.get("usuario", {}).get("rol")
        or ""
    ).strip().upper()
    if rol not in ROLES_PERMITIDOS:
        return {
            "ok": False,
            "codigo": 403,
            "error": "Solo el rol CONTADOR tiene permiso para consultar reportes de empresas.",
        }

    return {
        "ok": True,
        "codigo": 200,
        "sesion": {
            "id_usuario": datos.get("id_usuario") or datos.get("usuario", {}).get("id_usuario"),
            "nombre": datos.get("nombre") or datos.get("usuario", {}).get("nombre"),
            "rol": rol,
            "nit": nit_limpio,
        },
    }


def proteger_reporte(funcion):
    @wraps(funcion)
    def envoltura(token: str, nit: str, *args, **kwargs):
        validacion = verificar_acceso_reportes(token, nit)
        if not validacion["ok"]:
            return validacion
        return funcion(validacion["sesion"], *args, **kwargs)

    return envoltura