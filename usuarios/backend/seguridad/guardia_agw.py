from collections.abc import Callable
import threading
import time
from functools import wraps
from .token_identidad import (
    verificar_token_identidad,
    generar_token_identidad,
    SESION_IDLE_SEGUNDOS,
    SESION_RENOVACION_SEGUNDOS
)

_CANDADO_ACTIVIDAD = threading.Lock()
_ACTIVIDAD_POR_JTI: dict[str, tuple[int, int]] = {}


def _obtener_ultima_actividad(jti: str, actividad_token: int) -> int:
    with _CANDADO_ACTIVIDAD:
        registro = _ACTIVIDAD_POR_JTI.get(jti)
        if registro is None:
            return actividad_token
        return max(actividad_token, registro[0])


def _registrar_actividad(jti: str, ahora: int, expiracion: int) -> None:
    with _CANDADO_ACTIVIDAD:
        if len(_ACTIVIDAD_POR_JTI) > 500:
            expirados = [k for k, (_, exp) in _ACTIVIDAD_POR_JTI.items() if exp <= ahora]
            for k in expirados:
                _ACTIVIDAD_POR_JTI.pop(k, None)
        _ACTIVIDAD_POR_JTI[jti] = (ahora, expiracion)


def _eliminar_actividad(jti: str) -> None:
    with _CANDADO_ACTIVIDAD:
        _ACTIVIDAD_POR_JTI.pop(jti, None)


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
    jti = datos_token["jti"]
    actividad_token = datos_token.get("ult", datos_token["iat"])
    ultima_actividad = _obtener_ultima_actividad(jti, actividad_token)

    if ahora - ultima_actividad >= SESION_IDLE_SEGUNDOS:
        _eliminar_actividad(jti)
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

    _registrar_actividad(jti, ahora, int(datos_token["exp"]))

    respuesta = {
        "ok": True,
        "codigo": 200,
        "id_usuario": datos_token["sub"],
        "rol": rol_usuario,
        "autorizado_por": f"{datos_token['sub']} ({rol_usuario})",
        "jti": jti,
        "modulo": modulo
    }

    if renovar_token and (ahora - actividad_token >= SESION_RENOVACION_SEGUNDOS):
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