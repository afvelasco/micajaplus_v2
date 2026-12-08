import json
import os
import re
import smtplib
import urllib.error
import urllib.request
from email.mime.image import MIMEImage
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from dotenv import load_dotenv

_RUTA_ENV = Path(__file__).resolve().parent.parent / ".env"
_RUTA_ENV_RAIZ = Path(__file__).resolve().parents[3] / ".env"
load_dotenv(_RUTA_ENV, override=False)
load_dotenv(_RUTA_ENV_RAIZ, override=False)

_URL_BREVO = "https://api.brevo.com/v3/smtp/email"
_RUTA_LOGO = (
    Path(__file__).resolve().parents[2]
    / "frontend"
    / "model"
    / "insumos"
    / "simbolo_micajaplus.png"
)
_CID_LOGO = "micajaplus-logo"


def _leer_logo() -> bytes | None:
    try:
        return _RUTA_LOGO.read_bytes()
    except OSError:
        return None


def _obtener_url_logo() -> str:
    url_configurada = os.getenv("EMAIL_LOGO_URL", "").strip()
    if url_configurada.startswith(("https://", "http://")):
        return url_configurada

    base_frontend = os.getenv("FRONTEND_BASE_URL", "").strip().rstrip("/")
    if base_frontend.startswith(("https://", "http://")):
        return f"{base_frontend}/insumos/simbolo_micajaplus.png"
    return ""


def _preparar_html_brevo(contenido_html: str) -> str:
    url_logo = _obtener_url_logo()
    if not url_logo:
        return re.sub(
            rf'<img\b(?=[^>]*\bsrc=["\']cid:{re.escape(_CID_LOGO)}["\'])[^>]*>',
            "",
            contenido_html,
            count=1,
            flags=re.IGNORECASE
        )
    return contenido_html.replace(f"cid:{_CID_LOGO}", url_logo)


def _enviar_por_brevo(
    destinatario: str,
    asunto: str,
    contenido_html: str,
    contenido_texto: str = "",
) -> tuple[bool, str]:
    api_key = os.getenv("BREVO_API_KEY", "").strip()
    remitente_email = (
        os.getenv("BREVO_REMITENTE_EMAIL", "").strip()
        or os.getenv("SMTP_USER", "").strip()
    )
    remitente_nombre = os.getenv("BREVO_REMITENTE_NOMBRE", "MiCaja+").strip()

    if not api_key or not remitente_email:
        return False, "Faltan BREVO_API_KEY o BREVO_REMITENTE_EMAIL en .env."

    payload = {
        "sender": {"name": remitente_nombre, "email": remitente_email},
        "to": [{"email": destinatario.strip()}],
        "subject": asunto,
        "htmlContent": _preparar_html_brevo(contenido_html),
    }
    if contenido_texto:
        payload["textContent"] = contenido_texto

    datos = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    peticion = urllib.request.Request(
        _URL_BREVO,
        data=datos,
        headers={
            "accept": "application/json",
            "api-key": api_key,
            "content-type": "application/json; charset=utf-8",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(peticion, timeout=10) as respuesta:
            if 200 <= respuesta.status < 300:
                return True, "Correo enviado correctamente vía Brevo."
            return False, f"Brevo respondió con estado HTTP {respuesta.status}."
    except urllib.error.HTTPError as error:
        detalle = error.read().decode("utf-8", errors="ignore")
        return False, f"Error HTTP {error.code} en Brevo: {detalle}"
    except (urllib.error.URLError, TimeoutError) as error:
        return False, f"No se pudo conectar con Brevo: {error}"


def _enviar_por_smtp(
    destinatario: str,
    asunto: str,
    contenido_html: str,
    contenido_texto: str = "",
) -> tuple[bool, str]:
    host = os.getenv("SMTP_HOST", "").strip()
    puerto_texto = os.getenv("SMTP_PORT", "587").strip() or "587"
    usuario = os.getenv("SMTP_USER", "").strip()
    contrasena = os.getenv("SMTP_PASSWORD", "").strip()

    if not host or not usuario or not contrasena:
        return False, "Faltan credenciales SMTP en .env."

    try:
        puerto = int(puerto_texto)
    except ValueError:
        return False, f"Puerto SMTP invalido: {puerto_texto}"

    logo = _leer_logo()
    mensaje = MIMEMultipart("related" if logo else "alternative")
    mensaje["Subject"] = asunto
    mensaje["From"] = usuario
    mensaje["To"] = destinatario.strip()

    alternativa = MIMEMultipart("alternative") if logo else mensaje
    if logo:
        mensaje.attach(alternativa)

    if contenido_texto:
        alternativa.attach(MIMEText(contenido_texto, "plain", "utf-8"))
    alternativa.attach(MIMEText(contenido_html, "html", "utf-8"))

    if logo:
        imagen = MIMEImage(logo, _subtype="png")
        imagen.add_header("Content-ID", f"<{_CID_LOGO}>")
        imagen.add_header("Content-Disposition", "inline", filename=_RUTA_LOGO.name)
        mensaje.attach(imagen)

    try:
        if puerto == 465:
            with smtplib.SMTP_SSL(host, puerto, timeout=10) as servidor:
                servidor.login(usuario, contrasena)
                servidor.sendmail(usuario, [destinatario.strip()], mensaje.as_string())
        else:
            with smtplib.SMTP(host, puerto, timeout=10) as servidor:
                servidor.starttls()
                servidor.login(usuario, contrasena)
                servidor.sendmail(usuario, [destinatario.strip()], mensaje.as_string())
        return True, "Correo enviado correctamente vía SMTP."
    except Exception as error:
        return False, f"Error enviando por SMTP: {error}"


def enviar_correo(
    destinatario: str,
    asunto: str,
    contenido_html: str,
    contenido_texto: str = "",
) -> tuple[bool, str]:
    if os.getenv("BREVO_API_KEY", "").strip():
        ok, detalle = _enviar_por_brevo(
            destinatario, asunto, contenido_html, contenido_texto
        )
        if ok:
            return True, detalle

        if os.getenv("SMTP_HOST", "").strip() and os.getenv("SMTP_USER", "").strip():
            ok_smtp, detalle_smtp = _enviar_por_smtp(
                destinatario, asunto, contenido_html, contenido_texto
            )
            if ok_smtp:
                return True, detalle_smtp
            return False, f"{detalle} | Respaldo SMTP: {detalle_smtp}"

        return False, detalle

    return _enviar_por_smtp(destinatario, asunto, contenido_html, contenido_texto)
