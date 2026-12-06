from functools import wraps
import json
import os
import urllib.error
import urllib.request
from urllib.parse import quote
from configuracion import cargar_entorno

cargar_entorno()

ROLES_PERMITIDOS = frozenset({
    "CONTADOR", "AUXILIAR", "TESORERO", "FACTURADOR", "ALMACEN", "VENDEDORES"
})

# El catalogo de IVA es global:
# - iva_gestion (crear tarifas / cambiar estado ACTIVO-INACTIVO): exclusivo CONTADOR
#   (se valida directamente contra modulo='iva' en el AGW actualizado de usuarios/backend).
# - iva_lectura (consultar catalogo y tarifas vigentes para Ventas/Compras/Empresas/Movil):
#   todos los roles activos (validado contra modulo='empresas' en el AGW).
PERMISOS_MODULOS = {
    "iva_gestion": frozenset({"CONTADOR"}),
    "iva_lectura": ROLES_PERMITIDOS,
}

_MODULO_AGW_POR_OPERACION = {
    "iva_gestion": "iva",
    "iva_lectura": "empresas",
}


def obtener_url_agw() -> str:
    """
    Resuelve la URL de verificacion del AGW soportando las convenciones de todo el monorepo:
    1. AGW_URL
    2. URL_AGW_USUARIOS (ventas/Backend, empresas/backend, compras)
    3. URL_BASE_AGW_USUARIOS (empresas/backend/php/entrada_web.php)
    """
    url_directa = (os.getenv("AGW_URL") or os.getenv("URL_AGW_USUARIOS") or "").strip()
    if url_directa:
        limpia = url_directa.rstrip("/")
        if limpia.endswith("/agw/verificar-acceso"):
            return limpia
        return f"{limpia}/agw/verificar-acceso"

    url_base = (os.getenv("URL_BASE_AGW_USUARIOS") or "http://127.0.0.1:8000").strip().rstrip("/")
    if url_base.endswith("/agw/verificar-acceso"):
        return url_base
    return f"{url_base}/agw/verificar-acceso"


def _consultar_agw(token: str, modulo_agw: str) -> dict:
    url_agw = obtener_url_agw()
    timeout = float(os.getenv("AGW_TIMEOUT_SEGUNDOS", "5").strip())

    cuerpo = json.dumps({
        "token": token,
        "modulo": modulo_agw,
        "nit": ""
    }, ensure_ascii=False).encode("utf-8")

    # Los tokens usan caracteres Braille (UTF-8); se codifican con quote() en el header
    # para cumplir latin-1 de HTTP mientras el JSON envia el token completo en UTF-8.
    token_header = quote(token, safe=".")

    peticion = urllib.request.Request(
        url_agw,
        data=cuerpo,
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "Authorization": f"Bearer {token_header}"
        },
        method="POST"
    )

    try:
        with urllib.request.urlopen(peticion, timeout=timeout) as resp:
            datos = json.loads(resp.read().decode("utf-8"))
            if isinstance(datos, dict):
                datos.setdefault("codigo", resp.status)
                return datos
            return {
                "ok": False,
                "codigo": 502,
                "error": "Respuesta invalida del AGW de Usuarios."
            }
    except urllib.error.HTTPError as err:
        try:
            datos_err = json.loads(err.read().decode("utf-8"))
            if isinstance(datos_err, dict):
                datos_err.setdefault("ok", False)
                datos_err.setdefault("codigo", err.code)
                return datos_err
        except Exception:
            pass
        return {
            "ok": False,
            "codigo": err.code,
            "error": "Acceso denegado por el AGW de Usuarios.",
            "redirigir_a": "/index.html"
        }
    except Exception:
        return {
            "ok": False,
            "codigo": 503,
            "error": "El servidor AGW de Usuarios no responde en este momento.",
            "redirigir_a": "/index.html"
        }


def verificar_acceso_modulo(token: str | None, nombre_modulo: str) -> dict:
    modulo = nombre_modulo.strip().lower() if isinstance(nombre_modulo, str) else ""

    if modulo not in PERMISOS_MODULOS:
        return {
            "ok": False,
            "codigo": 404,
            "error": "Operacion no registrada en el guardia del microservicio de IVA.",
            "redirigir_a": "/empresas"
        }

    token_limpio = token.strip() if isinstance(token, str) else ""
    if not token_limpio:
        return {
            "ok": False,
            "codigo": 401,
            "error": "Acceso denegado: Sesion no iniciada o token ausente.",
            "redirigir_a": "/index.html"
        }

    modulo_agw = _MODULO_AGW_POR_OPERACION[modulo]
    estado_agw = _consultar_agw(token_limpio, modulo_agw)

    # Compatibilidad con copias legadas de ms-01 que aun no registran 'iva' en PERMISOS_MODULOS
    if not estado_agw.get("ok") and modulo_agw == "iva" and int(estado_agw.get("codigo", 0)) == 404:
        estado_agw = _consultar_agw(token_limpio, "empresas")

    if not estado_agw.get("ok"):
        return {
            "ok": False,
            "codigo": int(estado_agw.get("codigo", 401)),
            "error": estado_agw.get("error", "Sesion invalida o expirada."),
            "redirigir_a": estado_agw.get("redirigir_a", "/index.html")
        }

    rol_usuario = str(estado_agw.get("rol", "")).strip().upper()
    if rol_usuario not in PERMISOS_MODULOS[modulo]:
        return {
            "ok": False,
            "codigo": 403,
            "error": f"El rol '{rol_usuario}' no tiene autorizacion para '{modulo}'. Solo CONTADOR puede gestionar tarifas de IVA.",
            "redirigir_a": "/empresas"
        }

    id_usuario = str(estado_agw.get("id_usuario", "")).strip()
    autorizado_por = str(estado_agw.get("autorizado_por") or f"{id_usuario} ({rol_usuario})").strip()

    sesion = {
        "ok": True,
        "codigo": 200,
        "id_usuario": id_usuario,
        "nombre": str(estado_agw.get("nombre", "")).strip(),
        "rol": rol_usuario,
        "autorizado_por": autorizado_por,
        "jti": estado_agw.get("jti", ""),
        "modulo": modulo
    }

    # Propaga la renovacion deslizante de token emitida por usuarios/backend/seguridad/guardia_agw.py
    if isinstance(estado_agw.get("token"), str) and estado_agw["token"].strip():
        sesion["token"] = estado_agw["token"].strip()

    return sesion


def proteger_inicio_modulo(nombre_modulo: str):
    def decorador(funcion_modulo):
        @wraps(funcion_modulo)
        def envoltura(token: str | None, *args, **kwargs):
            estado_acceso = verificar_acceso_modulo(token, nombre_modulo)
            if not estado_acceso["ok"]:
                return estado_acceso
            resultado = funcion_modulo(sesion=estado_acceso, *args, **kwargs)
            if isinstance(resultado, dict) and estado_acceso.get("token"):
                resultado = dict(resultado)
                resultado["_token_renovado"] = estado_acceso["token"]
            return resultado
        return envoltura
    return decorador
