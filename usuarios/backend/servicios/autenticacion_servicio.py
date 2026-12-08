import hmac
import html
import math
import os
import secrets
import threading
import time
from urllib.parse import quote, urlparse
from mysql.connector import Error as MySQLError
from configuracion.auditoria import registrar_auditoria
from configuracion.logger import obtener_logger
from seguridad import (
    generar_hash_contrasena,
    verificar_contrasena,
    validar_politica_contrasena,
    generar_token_identidad,
    verificar_token_identidad,
    revocar_token_jti,
    revocar_sesiones_usuario,
    verificar_acceso_modulo
)
from repositorios import (
    obtener_por_id,
    obtener_por_correo,
    obtener_por_identificacion,
    actualizar_contrasena,
    listar_empresas_de_usuario,
    verificar_vinculo_activo
)
from .correo_servicio import enviar_correo

_LOGGER = obtener_logger("agw_usuarios")

CODIGO_VIGENCIA_MINUTOS = 15
CODIGO_MAX_INTENTOS = 5
CODIGO_COOLDOWN_REENVIO_SEGUNDOS = 60

VERIFICACION_CODIGO_VENTANA_SEGUNDOS = 600
VERIFICACION_CODIGO_MAX_INTENTOS = 5

RECUPERACION_VENTANA_SEGUNDOS = 3600
RECUPERACION_MAX_POR_CORREO = 5
RECUPERACION_MAX_POR_IP = 15
RECUPERACION_VENTANA_GLOBAL_SEGUNDOS = 86400
RECUPERACION_MAX_GLOBAL = 200

LOGIN_VENTANA_SEGUNDOS = 900
LOGIN_MAX_FALLOS_CUENTA = 5
LOGIN_VENTANA_IP_SEGUNDOS = 300
LOGIN_MAX_INTENTOS_IP = 20

RESPUESTA_ENLACE_ENVIADO = "Si el correo está registrado, recibirá un enlace de recuperación."
RESPUESTA_CODIGO_ENVIADO = "Si el correo está registrado, recibirá un código de recuperación."
RESPUESTA_CODIGO_INVALIDO = "El código es incorrecto o ha expirado. Solicite uno nuevo."

_ALMACEN_CODIGOS: dict[str, dict] = {}
_COOLDOWN_REENVIO: dict[str, float] = {}
_CANDADO_CODIGOS = threading.Lock()

_INTENTOS_VERIFICAR_CORREO: dict[str, list[float]] = {}
_INTENTOS_VERIFICAR_IP: dict[str, list[float]] = {}
_CANDADO_VERIFICAR = threading.Lock()

_SOLICITUDES_CORREO: dict[str, list[float]] = {}
_SOLICITUDES_IP: dict[str, list[float]] = {}
_SOLICITUDES_GLOBAL: list[float] = []
_CANDADO_LIMITE = threading.Lock()

_FALLOS_LOGIN_CUENTA: dict[str, list[float]] = {}
_INTENTOS_LOGIN_IP: dict[str, list[float]] = {}
_CANDADO_LOGIN = threading.Lock()


def _podar_mapa_ventanas(mapa: dict[str, list[float]], ahora: float, ventana: int) -> None:
    vacias = []
    for clave, marcas in mapa.items():
        activas = [m for m in marcas if ahora - m < ventana]
        if activas:
            mapa[clave] = activas
        else:
            vacias.append(clave)
    for clave in vacias:
        mapa.pop(clave, None)


def _espera_verificacion_codigo(correo_limpio: str, ip_cliente: str = "") -> int:
    ahora = time.time()
    with _CANDADO_VERIFICAR:
        _podar_mapa_ventanas(_INTENTOS_VERIFICAR_CORREO, ahora, VERIFICACION_CODIGO_VENTANA_SEGUNDOS)
        hist_correo = _INTENTOS_VERIFICAR_CORREO.get(correo_limpio, [])
        if len(hist_correo) >= VERIFICACION_CODIGO_MAX_INTENTOS:
            return max(math.ceil(VERIFICACION_CODIGO_VENTANA_SEGUNDOS - (ahora - hist_correo[0])), 1)

        if ip_cliente:
            _podar_mapa_ventanas(_INTENTOS_VERIFICAR_IP, ahora, VERIFICACION_CODIGO_VENTANA_SEGUNDOS)
            hist_ip = _INTENTOS_VERIFICAR_IP.get(ip_cliente, [])
            if len(hist_ip) >= VERIFICACION_CODIGO_MAX_INTENTOS:
                return max(math.ceil(VERIFICACION_CODIGO_VENTANA_SEGUNDOS - (ahora - hist_ip[0])), 1)
            _INTENTOS_VERIFICAR_IP.setdefault(ip_cliente, []).append(ahora)

        _INTENTOS_VERIFICAR_CORREO.setdefault(correo_limpio, []).append(ahora)

    return 0


def _espera_login_bloqueado(ident_limpia: str, ip_cliente: str) -> int:
    ahora = time.time()
    with _CANDADO_LOGIN:
        _podar_mapa_ventanas(_FALLOS_LOGIN_CUENTA, ahora, LOGIN_VENTANA_SEGUNDOS)
        fallos = _FALLOS_LOGIN_CUENTA.get(ident_limpia, [])
        if len(fallos) >= LOGIN_MAX_FALLOS_CUENTA:
            return max(math.ceil(LOGIN_VENTANA_SEGUNDOS - (ahora - fallos[0])), 1)

        if ip_cliente:
            _podar_mapa_ventanas(_INTENTOS_LOGIN_IP, ahora, LOGIN_VENTANA_IP_SEGUNDOS)
            intentos_ip = _INTENTOS_LOGIN_IP.get(ip_cliente, [])
            if len(intentos_ip) >= LOGIN_MAX_INTENTOS_IP:
                return max(math.ceil(LOGIN_VENTANA_IP_SEGUNDOS - (ahora - intentos_ip[0])), 1)
            _INTENTOS_LOGIN_IP.setdefault(ip_cliente, []).append(ahora)

    return 0


def _registrar_fallo_login(ident_limpia: str) -> None:
    ahora = time.time()
    with _CANDADO_LOGIN:
        _FALLOS_LOGIN_CUENTA.setdefault(ident_limpia, []).append(ahora)


def _limpiar_fallos_login(ident_limpia: str) -> None:
    with _CANDADO_LOGIN:
        _FALLOS_LOGIN_CUENTA.pop(ident_limpia, None)


def _reservar_reenvio(correo_electronico: str) -> int:
    ahora = time.time()
    with _CANDADO_CODIGOS:
        vencidos = [
            clave for clave, marca in _COOLDOWN_REENVIO.items()
            if ahora - marca >= CODIGO_COOLDOWN_REENVIO_SEGUNDOS
        ]
        for clave in vencidos:
            _COOLDOWN_REENVIO.pop(clave, None)

        marca = _COOLDOWN_REENVIO.get(correo_electronico)
        if marca is not None:
            restante = marca + CODIGO_COOLDOWN_REENVIO_SEGUNDOS - ahora
            if restante > 0:
                return math.ceil(restante)

        _COOLDOWN_REENVIO[correo_electronico] = ahora
        return 0


def _liberar_reenvio(correo_electronico: str) -> None:
    with _CANDADO_CODIGOS:
        _COOLDOWN_REENVIO.pop(correo_electronico, None)


def _guardar_codigo(correo_electronico: str, id_usuario: str, codigo: str) -> None:
    ahora = time.time()
    with _CANDADO_CODIGOS:
        vencidos = [clave for clave, reg in _ALMACEN_CODIGOS.items() if reg["expira"] <= ahora]
        for clave in vencidos:
            _ALMACEN_CODIGOS.pop(clave, None)

        _ALMACEN_CODIGOS[correo_electronico] = {
            "id_usuario": id_usuario,
            "codigo": codigo,
            "intentos": 0,
            "expira": ahora + (CODIGO_VIGENCIA_MINUTOS * 60)
        }


def _verificar_y_consumir_codigo(correo_electronico: str, codigo_ingresado: str) -> str | None:
    ahora = time.time()
    with _CANDADO_CODIGOS:
        registro = _ALMACEN_CODIGOS.get(correo_electronico)
        if not registro:
            return None
        if registro["expira"] <= ahora:
            _ALMACEN_CODIGOS.pop(correo_electronico, None)
            return None

        if int(registro.get("intentos") or 0) >= CODIGO_MAX_INTENTOS:
            _ALMACEN_CODIGOS.pop(correo_electronico, None)
            return None

        if not hmac.compare_digest(codigo_ingresado, str(registro["codigo"])):
            registro["intentos"] += 1
            if registro["intentos"] >= CODIGO_MAX_INTENTOS:
                _ALMACEN_CODIGOS.pop(correo_electronico, None)
            return None

        _ALMACEN_CODIGOS.pop(correo_electronico, None)
        return str(registro["id_usuario"])


def _descartar_codigo(correo_electronico: str) -> None:
    with _CANDADO_CODIGOS:
        _ALMACEN_CODIGOS.pop(correo_electronico, None)


def _espera_limite_solicitudes(correo_electronico: str, ip_cliente: str = "") -> int:
    ahora = time.time()
    with _CANDADO_LIMITE:
        _SOLICITUDES_GLOBAL[:] = [
            marca for marca in _SOLICITUDES_GLOBAL
            if ahora - marca < RECUPERACION_VENTANA_GLOBAL_SEGUNDOS
        ]
        if len(_SOLICITUDES_GLOBAL) >= RECUPERACION_MAX_GLOBAL:
            espera = RECUPERACION_VENTANA_GLOBAL_SEGUNDOS - (ahora - _SOLICITUDES_GLOBAL[0])
            return max(math.ceil(espera), 1)

        _podar_mapa_ventanas(_SOLICITUDES_CORREO, ahora, RECUPERACION_VENTANA_SEGUNDOS)
        historial = _SOLICITUDES_CORREO.get(correo_electronico, [])
        if len(historial) >= RECUPERACION_MAX_POR_CORREO:
            espera = RECUPERACION_VENTANA_SEGUNDOS - (ahora - historial[0])
            return max(math.ceil(espera), 1)

        if ip_cliente:
            _podar_mapa_ventanas(_SOLICITUDES_IP, ahora, RECUPERACION_VENTANA_SEGUNDOS)
            historial_ip = _SOLICITUDES_IP.get(ip_cliente, [])
            if len(historial_ip) >= RECUPERACION_MAX_POR_IP:
                espera = RECUPERACION_VENTANA_SEGUNDOS - (ahora - historial_ip[0])
                return max(math.ceil(espera), 1)

    return 0


def _registrar_solicitud(correo_electronico: str, ip_cliente: str = "") -> None:
    ahora = time.time()
    with _CANDADO_LIMITE:
        _SOLICITUDES_CORREO.setdefault(correo_electronico, []).append(ahora)
        if ip_cliente:
            _SOLICITUDES_IP.setdefault(ip_cliente, []).append(ahora)
        _SOLICITUDES_GLOBAL.append(ahora)


def _verificar_limites_recuperacion(correo_limpio: str, ip_cliente: str = "") -> dict | None:
    espera_cooldown = _reservar_reenvio(correo_limpio)
    if espera_cooldown > 0:
        return {
            "ok": False,
            "codigo": 429,
            "error": f"Espere {espera_cooldown} segundos antes de solicitar otra recuperación.",
            "cooldown_segundos": espera_cooldown
        }

    espera_limite = _espera_limite_solicitudes(correo_limpio, ip_cliente)
    if espera_limite > 0:
        _liberar_reenvio(correo_limpio)
        return {
            "ok": False,
            "codigo": 429,
            "error": "Se alcanzó el límite de solicitudes de recuperación. Inténtelo de nuevo más tarde.",
            "cooldown_segundos": espera_limite
        }

    return None


def _resolver_url_base_segura(url_base_cliente: str) -> str:
    base_configurada = os.getenv("FRONTEND_BASE_URL", "").strip().rstrip("/")
    origenes_crudos = os.getenv(
        "CORS_ORIGENES",
        "http://127.0.0.1:8000,http://localhost:8000,http://127.0.0.1:5500,http://localhost:5500"
    )
    origenes_permitidos = {
        origen.strip().rstrip("/")
        for origen in origenes_crudos.split(",")
        if origen.strip()
    }
    if base_configurada:
        parsed_cfg = urlparse(base_configurada)
        if parsed_cfg.scheme in ("http", "https") and parsed_cfg.netloc:
            origenes_permitidos.add(f"{parsed_cfg.scheme}://{parsed_cfg.netloc}")

    candidata = (url_base_cliente or "").strip().rstrip("/")
    if candidata:
        parsed = urlparse(candidata)
        origen_candidato = f"{parsed.scheme}://{parsed.netloc}" if parsed.scheme and parsed.netloc else ""
        if parsed.scheme in ("http", "https") and origen_candidato in origenes_permitidos:
            return f"{origen_candidato}{parsed.path}".rstrip("/")

    return base_configurada


def _renderizar_html_micajaplus(asunto: str, contenido_html: str) -> str:
    return f"""\
<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{html.escape(asunto)}</title>
</head>
<body style="margin:0;padding:0;background-color:#f9fafb;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#1f2937;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="background-color:#f9fafb;">
    <tr>
      <td align="center" style="padding:40px 16px;">
        <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0"
          style="max-width:520px;background-color:#ffffff;border:1px solid #e5e7eb;border-radius:12px;">
          <tr>
            <td align="center" style="padding:40px 40px 20px;">
              <img src="cid:micajaplus-logo" width="56" alt="Símbolo de Mi Caja+" style="display:block;width:56px;height:auto;margin:0 auto 12px;border:0;">
              <div style="color:#111827;font-size:24px;font-weight:700;letter-spacing:-0.4px;margin:0 0 6px;">Mi Caja+</div>
              <div style="font-size:12px;letter-spacing:2px;font-weight:600;color:#6b7280;text-transform:uppercase;">MI CAJA+</div>
            </td>
          </tr>
          <tr>
            <td style="padding:10px 40px 36px;font-size:15px;line-height:1.6;color:#374151;">
              {contenido_html}
              <p style="margin:32px 0 0;padding-top:20px;border-top:1px solid #f3f4f6;font-size:13px;color:#9ca3af;">
                Si no solicitó esta acción, puede ignorar este correo. Su cuenta seguirá segura.
              </p>
            </td>
          </tr>
        </table>
        <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="max-width:520px;">
          <tr>
            <td align="center" style="padding:20px 16px 0;font-size:12px;color:#9ca3af;">
              Mensaje automático de Mi Caja+. Por favor, no respondas a este correo.
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""


def _enviar_correo_recuperacion(destinatario: str, nombre: str, url_recuperacion: str) -> bool:
    asunto = "Mi Caja+ | Restablezca su contraseña"
    nombre_html = html.escape(str(nombre or ""))
    enlace_html = html.escape(url_recuperacion, quote=True)
    texto_plano = (
        f"Hola {nombre},\n\n"
        f"Ha solicitado restablecer su contraseña en Mi Caja+.\n"
        f"Abre este enlace, válido por 15 minutos, para crear una nueva contraseña:\n\n"
        f"{url_recuperacion}\n\n"
        "Si no solicitaste esta acción, ignora este correo."
    )
    contenido_html = f"""\
<h1 style="margin:0 0 14px;font-size:23px;line-height:1.3;color:#20263a;">Restablezca su contraseña</h1>
<p>Hola {nombre_html},</p>
<p>Recibimos una solicitud para crear una nueva contraseña de su cuenta de Mi Caja+.</p>
<p style="margin:25px 0;text-align:center;">
  <a href="{enlace_html}" style="display:inline-block;padding:13px 24px;border-radius:9px;background-color:#7651d6;color:#ffffff;text-decoration:none;font-weight:700;">
    Crear nueva contraseña
  </a>
</p>
<p>Este enlace vence en <strong>15 minutos</strong>. Si el botón no funciona, copie y pegue este enlace en su navegador:</p>
<p style="word-break:break-all;font-size:13px;color:#7651d6;">{enlace_html}</p>"""
    html_completo = _renderizar_html_micajaplus(asunto, contenido_html)

    ok, detalle = enviar_correo(
        destinatario=destinatario,
        asunto=asunto,
        contenido_html=html_completo,
        contenido_texto=texto_plano
    )
    if not ok:
        _LOGGER.error("Error enviando correo de recuperación: %s", detalle)
    return ok


def _enviar_correo_codigo(destinatario: str, nombre: str, codigo: str) -> bool:
    asunto = "Mi Caja+ | Código de recuperación"
    texto_plano = (
        f"Hola {nombre},\n\n"
        f"Su código de recuperación de Mi Caja+ es: {codigo}\n\n"
        f"Ingréselo en la aplicación para crear su nueva contraseña. "
        f"El codigo es valido por {CODIGO_VIGENCIA_MINUTOS} minutos.\n\n"
        f"Si no solicitaste este cambio, ignora este mensaje."
    )
    nombre_html = html.escape(str(nombre or ""))
    codigo_html = html.escape(codigo)
    contenido_html = f"""\
<h1 style="margin:0 0 14px;font-size:23px;line-height:1.3;color:#20263a;">Código de recuperación</h1>
<p>Hola {nombre_html},</p>
<p>Utilice este código para continuar con el cambio de contraseña de su cuenta:</p>
<div style="margin:24px 0;padding:18px 12px;border:1px solid #e8e3f5;border-radius:12px;background-color:#faf9fd;text-align:center;">
  <span style="font-size:34px;line-height:1.2;font-weight:700;letter-spacing:10px;color:#7651d6;">{codigo_html}</span>
</div>
<p>El código vence en <strong>{CODIGO_VIGENCIA_MINUTOS} minutos</strong> y solo puede usarse una vez.</p>"""
    html_completo = _renderizar_html_micajaplus(asunto, contenido_html)

    ok, detalle = enviar_correo(
        destinatario=destinatario,
        asunto=asunto,
        contenido_html=html_completo,
        contenido_texto=texto_plano
    )
    if not ok:
        _LOGGER.error("Error enviando correo con código: %s", detalle)
    return ok


def _validar_credencial_contrasena(contrasena_ingresada: str, clave_bd: str, id_usuario: str) -> bool:
    if verificar_contrasena(contrasena_ingresada, clave_bd):
        return True

    permitir_migracion = os.getenv("PERMITIR_MIGRACION_TEXTO_PLANO", "true").strip().lower() == "true"
    if not permitir_migracion:
        return False

    es_braille = bool(clave_bd) and all(0x2800 <= ord(c) <= 0x28FF for c in clave_bd)
    if not es_braille:
        clave_bd_limpia = clave_bd.strip()
        contrasena_limpia = contrasena_ingresada.strip()
        if hmac.compare_digest(contrasena_limpia.encode("utf-8"), clave_bd_limpia.encode("utf-8")):
            try:
                nuevo_hash = generar_hash_contrasena(contrasena_ingresada)
                actualizar_contrasena(id_usuario, nuevo_hash, f"{id_usuario} (AUTO_MIGRACION_ASCON)")
            except Exception:
                pass
            return True

    return False


def autenticar_usuario_login(
    identificacion: str,
    contrasena: str,
    plataforma: str = "WEB",
    ip_cliente: str = ""
) -> dict:
    if not (isinstance(identificacion, str) and isinstance(contrasena, str)):
        return {
            "ok": False,
            "codigo": 400,
            "error": "Formato de credenciales invalido."
        }

    ident_limpia = identificacion.strip()
    ip_limpia = ip_cliente.strip()
    if not ident_limpia or not contrasena:
        return {
            "ok": False,
            "codigo": 400,
            "error": "Debe ingresar su Cedula/NIT y contrasena."
        }

    espera = _espera_login_bloqueado(ident_limpia, ip_limpia)
    if espera > 0:
        return {
            "ok": False,
            "codigo": 429,
            "error": f"Demasiados intentos fallidos. Intente de nuevo en {espera} segundos.",
            "cooldown_segundos": espera
        }

    try:
        usuario_bd = obtener_por_identificacion(ident_limpia)
    except MySQLError:
        _LOGGER.exception("Error MySQL en login")
        return {
            "ok": False,
            "codigo": 500,
            "error": "No fue posible completar la solicitud. Inténtelo nuevamente."
        }

    if not usuario_bd:
        verificar_contrasena(contrasena, "")
        _registrar_fallo_login(ident_limpia)
        registrar_auditoria("LOGIN", actor=ident_limpia, resultado="FALLIDO", ip=ip_limpia, detalle="Usuario inexistente")
        return {
            "ok": False,
            "codigo": 401,
            "error": "Documento o contraseña incorrectos.",
            "redirigir_a": "index.html"
        }

    clave_almacenada = str(usuario_bd.get("contrasena") or "")
    if not _validar_credencial_contrasena(contrasena, clave_almacenada, str(usuario_bd["id_usuario"])):
        _registrar_fallo_login(ident_limpia)
        registrar_auditoria("LOGIN", actor=ident_limpia, objetivo=str(usuario_bd["id_usuario"]), resultado="FALLIDO", ip=ip_limpia, detalle="Clave incorrecta")
        return {
            "ok": False,
            "codigo": 401,
            "error": "Documento o contraseña incorrectos.",
            "redirigir_a": "index.html"
        }

    estado_actual = str(usuario_bd.get("estado") or "").strip().upper()
    if estado_actual != "ACTIVO":
        _registrar_fallo_login(ident_limpia)
        registrar_auditoria("LOGIN", actor=ident_limpia, objetivo=str(usuario_bd["id_usuario"]), resultado="FALLIDO", ip=ip_limpia, detalle="Usuario inactivo")
        return {
            "ok": False,
            "codigo": 401,
            "error": "Documento o contraseña incorrectos.",
            "redirigir_a": "index.html"
        }

    _limpiar_fallos_login(ident_limpia)

    canal_plataforma = str(plataforma).strip().upper() if isinstance(plataforma, str) else "WEB"
    uso_token = "SESION_MOVIL" if canal_plataforma == "MOVIL" else "SESION_WEB"

    id_usr = str(usuario_bd["id_usuario"]).strip()
    rol_usr = str(usuario_bd["rol"]).strip().upper()

    token = generar_token_identidad(
        id_usuario=id_usr,
        rol=rol_usr,
        uso=uso_token
    )
    empresas_asignadas = listar_empresas_de_usuario(
        id_usuario=id_usr,
        solo_activas=True
    )

    registrar_auditoria(
        "LOGIN",
        actor=f"{id_usr} ({rol_usr})",
        objetivo=id_usr,
        resultado="OK",
        ip=ip_limpia,
        detalle=f"plataforma={uso_token}",
    )

    return {
        "ok": True,
        "codigo": 200,
        "token": token,
        "plataforma": "MOVIL" if uso_token == "SESION_MOVIL" else "WEB",
        "usuario": {
            "id_usuario": id_usr,
            "nombre": usuario_bd["nombre"],
            "rol": rol_usr,
            "correo_electronico": usuario_bd["correo_electronico"]
        },
        "empresas": empresas_asignadas,
        "redirigir_a": "/empresas"
    }


def cerrar_sesion_token(token: str) -> None:
    if not isinstance(token, str) or not token.strip():
        return
    datos = verificar_token_identidad(token.strip(), uso_esperado="SESION")
    if datos:
        revocar_token_jti(datos["jti"], datos["exp"], datos["sub"])
        registrar_auditoria("LOGOUT", actor=f"{datos['sub']} ({datos['rol']})", objetivo=datos["sub"], resultado="OK")


def solicitar_recuperacion_clave(
    correo_electronico: str,
    url_base_cliente: str = "",
    ip_cliente: str = ""
) -> dict:
    if not isinstance(correo_electronico, str):
        return {"ok": False, "codigo": 400, "error": "Correo electrónico inválido."}

    correo_limpio = correo_electronico.strip().lower()
    if not correo_limpio:
        return {"ok": False, "codigo": 400, "error": "Ingrese su correo electrónico."}

    bloqueo = _verificar_limites_recuperacion(correo_limpio, ip_cliente.strip())
    if bloqueo is not None:
        return bloqueo

    try:
        usuario_bd = obtener_por_correo(correo_limpio)
    except MySQLError:
        _LOGGER.exception("Error MySQL en solicitud de recuperación")
        _liberar_reenvio(correo_limpio)
        return {
            "ok": False,
            "codigo": 500,
            "error": "No fue posible completar la solicitud. Inténtelo nuevamente."
        }

    _registrar_solicitud(correo_limpio, ip_cliente.strip())

    if not usuario_bd or str(usuario_bd.get("estado", "")).strip().upper() != "ACTIVO":
        return {
            "ok": True,
            "codigo": 200,
            "mensaje": RESPUESTA_ENLACE_ENVIADO,
            "cooldown_segundos": CODIGO_COOLDOWN_REENVIO_SEGUNDOS
        }

    token_recuperacion = generar_token_identidad(
        id_usuario=str(usuario_bd["id_usuario"]).strip(),
        rol=str(usuario_bd["rol"]).strip().upper(),
        uso="RECUPERACION"
    )

    token_url_seguro = quote(token_recuperacion, safe=".")
    base_url = _resolver_url_base_segura(url_base_cliente)
    if base_url:
        url_recuperacion = f"{base_url}/nuevacontra.html?token={token_url_seguro}"
    else:
        url_recuperacion = f"nuevacontra.html?token={token_url_seguro}"

    enviado = _enviar_correo_recuperacion(
        destinatario=usuario_bd["correo_electronico"],
        nombre=usuario_bd["nombre"],
        url_recuperacion=url_recuperacion
    )

    if not enviado:
        _liberar_reenvio(correo_limpio)
        return {
            "ok": False,
            "codigo": 500,
            "error": "No fue posible completar la solicitud. Inténtelo nuevamente."
        }

    return {
        "ok": True,
        "codigo": 200,
        "mensaje": RESPUESTA_ENLACE_ENVIADO,
        "cooldown_segundos": CODIGO_COOLDOWN_REENVIO_SEGUNDOS
    }


def solicitar_codigo_recuperacion(correo_electronico: str, ip_cliente: str = "") -> dict:
    if not isinstance(correo_electronico, str):
        return {"ok": False, "codigo": 400, "error": "Correo electrónico inválido."}

    correo_limpio = correo_electronico.strip().lower()
    if not correo_limpio:
        return {"ok": False, "codigo": 400, "error": "Ingrese su correo electrónico."}

    bloqueo = _verificar_limites_recuperacion(correo_limpio, ip_cliente.strip())
    if bloqueo is not None:
        return bloqueo

    try:
        usuario_bd = obtener_por_correo(correo_limpio)
    except MySQLError:
        _LOGGER.exception("Error MySQL al solicitar código de recuperación")
        _liberar_reenvio(correo_limpio)
        return {
            "ok": False,
            "codigo": 500,
            "error": "No fue posible completar la solicitud. Inténtelo nuevamente."
        }

    cuenta_valida = bool(usuario_bd) and str(usuario_bd.get("estado", "")).strip().upper() == "ACTIVO"
    codigo = ""
    if cuenta_valida:
        id_usuario = str(usuario_bd["id_usuario"]).strip()
        codigo = f"{secrets.randbelow(10000):04d}"
        _guardar_codigo(correo_limpio, id_usuario, codigo)

    _registrar_solicitud(correo_limpio, ip_cliente.strip())

    if cuenta_valida:
        enviado = _enviar_correo_codigo(
            destinatario=str(usuario_bd["correo_electronico"]),
            nombre=str(usuario_bd["nombre"]),
            codigo=codigo
        )
        if not enviado:
            _descartar_codigo(correo_limpio)
            _liberar_reenvio(correo_limpio)
            return {
                "ok": False,
                "codigo": 500,
                "error": "No fue posible completar la solicitud. Inténtelo nuevamente."
            }

    return {
        "ok": True,
        "codigo": 200,
        "mensaje": RESPUESTA_CODIGO_ENVIADO,
        "cooldown_segundos": CODIGO_COOLDOWN_REENVIO_SEGUNDOS
    }


def verificar_codigo_recuperacion(
    correo_electronico: str,
    codigo: str,
    ip_cliente: str = ""
) -> dict:
    if not (isinstance(correo_electronico, str) and isinstance(codigo, str)):
        return {"ok": False, "codigo": 400, "error": "Parametros invalidos."}

    correo_limpio = correo_electronico.strip().lower()
    codigo_limpio = codigo.strip()

    if not correo_limpio:
        return {"ok": False, "codigo": 400, "error": "Debe indicar el correo electronico."}

    espera = _espera_verificacion_codigo(correo_limpio, ip_cliente.strip())
    if espera > 0:
        return {
            "ok": False,
            "codigo": 429,
            "error": f"Se alcanzó el límite de intentos. Espere {espera} segundos.",
            "cooldown_segundos": espera
        }

    if len(codigo_limpio) != 4 or not codigo_limpio.isdigit():
        return {"ok": False, "codigo": 400, "error": "El codigo debe tener 4 digitos."}

    id_usuario = _verificar_y_consumir_codigo(correo_limpio, codigo_limpio)
    if not id_usuario:
        return {"ok": False, "codigo": 401, "error": RESPUESTA_CODIGO_INVALIDO}

    try:
        usuario_bd = obtener_por_id(id_usuario)
    except MySQLError:
        _LOGGER.exception("Error MySQL al verificar código de recuperación")
        return {
            "ok": False,
            "codigo": 500,
            "error": "No fue posible completar la solicitud. Inténtelo nuevamente."
        }

    if not usuario_bd or str(usuario_bd.get("estado", "")).strip().upper() != "ACTIVO":
        return {
            "ok": False,
            "codigo": 403,
            "error": "La cuenta no esta disponible para el cambio de contrasena."
        }

    token_recuperacion = generar_token_identidad(
        id_usuario=str(usuario_bd["id_usuario"]).strip(),
        rol=str(usuario_bd["rol"]).strip().upper(),
        uso="RECUPERACION"
    )

    return {
        "ok": True,
        "codigo": 200,
        "mensaje": "Codigo verificado correctamente.",
        "token_recuperacion": token_recuperacion
    }


def confirmar_nueva_clave(token_recuperacion: str, nueva_contrasena: str) -> dict:
    if not (isinstance(token_recuperacion, str) and isinstance(nueva_contrasena, str)):
        return {"ok": False, "codigo": 400, "error": "Parametros invalidos."}

    datos_token = verificar_token_identidad(
        token_recuperacion,
        uso_esperado="RECUPERACION"
    )
    if not datos_token:
        return {
            "ok": False,
            "codigo": 401,
            "error": "El enlace de recuperacion es invalido o ha expirado.",
            "redirigir_a": "recuperar.html"
        }

    try:
        validar_politica_contrasena(nueva_contrasena)
    except ValueError as err:
        return {"ok": False, "codigo": 400, "error": str(err)}

    id_usuario = datos_token["sub"]
    usuario_bd = obtener_por_id(id_usuario)
    if not usuario_bd or str(usuario_bd.get("estado", "")).strip().upper() != "ACTIVO":
        return {
            "ok": False,
            "codigo": 403,
            "error": "Cuenta no disponible para cambio de contrasena.",
            "redirigir_a": "index.html"
        }

    if not revocar_token_jti(datos_token["jti"], datos_token["exp"]):
        return {
            "ok": False,
            "codigo": 401,
            "error": "El enlace de recuperacion es invalido o ha expirado.",
            "redirigir_a": "recuperar.html"
        }

    nuevo_hash = generar_hash_contrasena(nueva_contrasena)
    autor = f"{id_usuario} (RECUPERACION)"
    actualizado = actualizar_contrasena(id_usuario, nuevo_hash, autor)

    if not actualizado:
        return {"ok": False, "codigo": 500, "error": "No se pudo actualizar la contrasena."}

    revocar_sesiones_usuario(id_usuario)
    registrar_auditoria("CAMBIO_CLAVE", actor=id_usuario, objetivo=id_usuario, resultado="OK")

    return {
        "ok": True,
        "codigo": 200,
        "mensaje": "Contrasena actualizada exitosamente.",
        "redirigir_a": "index.html"
    }


def autorizar_peticion_agw(token: str, modulo_destino: str, nit_empresa: str = "") -> dict:
    verificacion = verificar_acceso_modulo(token, modulo_destino)
    if not verificacion["ok"]:
        return verificacion

    id_usuario = verificacion["id_usuario"]

    usuario_bd = obtener_por_id(id_usuario)
    if not usuario_bd or str(usuario_bd.get("estado", "")).strip().upper() != "ACTIVO":
        return {
            "ok": False,
            "codigo": 401,
            "error": "El usuario ya no se encuentra ACTIVO en el sistema.",
            "redirigir_a": "index.html"
        }

    rol_actual_bd = str(usuario_bd.get("rol") or "").strip().upper()
    if rol_actual_bd != verificacion["rol"]:
        return {
            "ok": False,
            "codigo": 401,
            "error": "Los permisos del usuario cambiaron. Inicia sesion nuevamente.",
            "redirigir_a": "index.html"
        }

    nit_limpio = nit_empresa.strip() if isinstance(nit_empresa, str) else ""
    if nit_limpio:
        vinculo = verificar_vinculo_activo(id_usuario, nit_limpio)
        if not vinculo:
            return {
                "ok": False,
                "codigo": 403,
                "error": f"No tiene asignacion ACTIVA para operar en la empresa con NIT {nit_limpio}.",
                "redirigir_a": "/empresas"
            }
        verificacion["nit_autorizado"] = nit_limpio
        verificacion["rol_en_empresa"] = vinculo["rol"]

    verificacion["nombre"] = usuario_bd["nombre"]
    return verificacion