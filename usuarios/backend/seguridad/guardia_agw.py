from collections.abc import Callable
import time
from functools import wraps
from .token_identidad import (
    verificar_token_identidad,
    generar_token_identidad,
    SESION_IDLE_SEGUNDOS,
    SESION_RENOVACION_SEGUNDOS
)

PERMISOS_MODULOS = {
    "empresas": frozenset({
        "CONTADOR", "AUXILIAR", "TESORERO", "FACTURADOR", "ALMACEN", "VENDEDORES"
    }),
    "ventas": frozenset({
        "CONTADOR", "AUXILIAR", "FACTURADOR", "VENDEDORES"
    }),
    "compras": frozenset({
        "CONTADOR", "AUXILIAR", "ALMACEN"
    }),
    "usuarios": frozenset({
        "CONTADOR"
    }),
    "iva": frozenset({
        "CONTADOR"
    }),
}


def verificar_acceso_modulo(
    token: str | None,
    nombre_modulo: str,
    renovar_token: bool = True
) -> dict:
    modulo = nombre_modulo.strip().lower() if isinstance(nombre_modulo, str) else ""

    if modulo not in PERMISOS_MODULOS:
        return {
            "ok": False,
            "codigo": 404,
            "error": "Modulo no registrado en el AGW.",
            "redirigir_a": "/index.html"
        }

    datos_token = verificar_token_identidad(token or "", uso_esperado="SESION")
    if not datos_token:
        return {
            "ok": False,
            "codigo": 401,
            "error": "Acceso denegado: Sesion no iniciada o token expirado.",
            "redirigir_a": "/index.html"
        }

    ahora = int(time.time())
    ultima_actividad = datos_token.get("ult", datos_token["iat"])

    if ahora - ultima_actividad >= SESION_IDLE_SEGUNDOS:
        return {
            "ok": False,
            "codigo": 401,
            "error": "Acceso denegado: sesion cerrada por inactividad.",
            "redirigir_a": "/index.html"
        }

    rol_usuario = datos_token["rol"]
    if rol_usuario not in PERMISOS_MODULOS[modulo]:
        return {
            "ok": False,
            "codigo": 403,
            "error": f"El rol '{rol_usuario}' no tiene autorizacion para '{modulo}'.",
            "redirigir_a": "/empresas"
        }

    respuesta = {
        "ok": True,
        "codigo": 200,
        "id_usuario": datos_token["sub"],
        "rol": rol_usuario,
        "autorizado_por": f"{datos_token['sub']} ({rol_usuario})",
        "jti": datos_token["jti"],
        "modulo": modulo
    }

    if renovar_token and (ahora - ultima_actividad >= SESION_RENOVACION_SEGUNDOS):
        respuesta["token"] = generar_token_identidad(
            id_usuario=datos_token["sub"],
            rol=rol_usuario,
            uso=datos_token["uso"],
            expiracion_absoluta=datos_token["exp"],
            ultima_actividad=ahora
        )

    return respuesta


def proteger_inicio_modulo(
    nombre_modulo: str,
    verificar_usuario_activo: Callable[[str], bool] | None = None
):
    def decorador(funcion_modulo):
        @wraps(funcion_modulo)
        def envoltura(token: str | None, *args, **kwargs):
            estado_acceso = verificar_acceso_modulo(token, nombre_modulo)
            if not estado_acceso["ok"]:
                return estado_acceso
            if verificar_usuario_activo is not None and not verificar_usuario_activo(estado_acceso["id_usuario"]):
                return {
                    "ok": False,
                    "codigo": 401,
                    "error": "El usuario ya no se encuentra ACTIVO en el sistema.",
                    "redirigir_a": "/index.html"
                }
            return funcion_modulo(sesion=estado_acceso, *args, **kwargs)
        return envoltura
    return decorador