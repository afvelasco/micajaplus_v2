from email import policy
from email.parser import BytesParser
import json
import urllib.error
from servicios import correo_servicio


class _RespuestaHttpFalsa:
    def __init__(self, status: int = 201):
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        return False


class _ServidorSmtpFalso:
    def __init__(self, host, puerto, timeout=10):
        self.host = host
        self.puerto = puerto
        self.timeout = timeout
        self.tls_iniciado = False
        self.logueado = False
        self.enviado = False

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        return False

    def starttls(self):
        self.tls_iniciado = True

    def login(self, usuario, contrasena):
        self.logueado = True

    def sendmail(self, remitente, destinatarios, mensaje):
        self.enviado = True


def test_enviar_correo_por_brevo_exitoso(monkeypatch):
    monkeypatch.setenv("BREVO_API_KEY", "xkeysib-prueba-123")
    monkeypatch.setenv("BREVO_REMITENTE_EMAIL", "no-reply@micajaplus.com")
    monkeypatch.setenv("BREVO_REMITENTE_NOMBRE", "MiCaja+")
    monkeypatch.delenv("SMTP_HOST", raising=False)
    monkeypatch.delenv("SMTP_USER", raising=False)

    monkeypatch.setattr(
        correo_servicio.urllib.request,
        "urlopen",
        lambda _req, timeout=10: _RespuestaHttpFalsa(201),
    )

    ok, detalle = correo_servicio.enviar_correo(
        destinatario="usuario@ejemplo.com",
        asunto="Prueba Brevo",
        contenido_html="<p>Hola</p>",
        contenido_texto="Hola",
    )

    assert ok is True
    assert "Brevo" in detalle


def test_brevo_reemplaza_logo_cid_por_url_publica(monkeypatch):
    monkeypatch.setenv("BREVO_API_KEY", "xkeysib-prueba-123")
    monkeypatch.setenv("BREVO_REMITENTE_EMAIL", "no-reply@micajaplus.com")
    monkeypatch.setenv("EMAIL_LOGO_URL", "https://micajaplus.example/imagenes/logo.png")
    solicitud = {}

    def _capturar_solicitud(req, timeout=10):
        solicitud["payload"] = json.loads(req.data.decode("utf-8"))
        return _RespuestaHttpFalsa(201)

    monkeypatch.setattr(correo_servicio.urllib.request, "urlopen", _capturar_solicitud)

    ok, _ = correo_servicio._enviar_por_brevo(
        destinatario="usuario@ejemplo.com",
        asunto="Prueba logo",
        contenido_html='<img src="cid:micajaplus-logo" alt="Mi Caja+">',
    )

    assert ok is True
    assert solicitud["payload"]["htmlContent"] == (
        '<img src="https://micajaplus.example/imagenes/logo.png" alt="Mi Caja+">'
    )


def test_url_publica_del_logo_usa_base_frontend(monkeypatch):
    monkeypatch.delenv("EMAIL_LOGO_URL", raising=False)
    monkeypatch.setenv("FRONTEND_BASE_URL", "https://micajaplus.example/x/")

    assert correo_servicio._obtener_url_logo() == (
        "https://micajaplus.example/x/insumos/simbolo_micajaplus.png"
    )


def test_smtp_incluye_logo_como_imagen_inline(monkeypatch):
    monkeypatch.delenv("BREVO_API_KEY", raising=False)
    monkeypatch.setenv("SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_USER", "correo@micajaplus.com")
    monkeypatch.setenv("SMTP_PASSWORD", "clave-app-prueba")
    mensajes = []

    class ServidorSmtpCaptura(_ServidorSmtpFalso):
        def sendmail(self, remitente, destinatarios, mensaje):
            mensajes.append(mensaje)
            super().sendmail(remitente, destinatarios, mensaje)

    monkeypatch.setattr(correo_servicio.smtplib, "SMTP", ServidorSmtpCaptura)

    ok, _ = correo_servicio.enviar_correo(
        destinatario="usuario@ejemplo.com",
        asunto="Prueba logo",
        contenido_html='<img src="cid:micajaplus-logo" alt="Mi Caja+">',
        contenido_texto="Mi Caja+",
    )

    correo = BytesParser(policy=policy.default).parsebytes(mensajes[0].encode("ascii"))
    imagenes = [parte for parte in correo.walk() if parte.get_content_maintype() == "image"]
    html = next(parte.get_content() for parte in correo.walk() if parte.get_content_type() == "text/html")

    assert ok is True
    assert correo.get_content_type() == "multipart/related"
    assert any(parte["Content-ID"] == "<micajaplus-logo>" for parte in imagenes)
    assert 'src="cid:micajaplus-logo"' in html


def test_brevo_falla_y_usa_respaldo_smtp(monkeypatch):
    monkeypatch.setenv("BREVO_API_KEY", "xkeysib-prueba-123")
    monkeypatch.setenv("BREVO_REMITENTE_EMAIL", "no-reply@micajaplus.com")
    monkeypatch.setenv("SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_USER", "respaldo@micajaplus.com")
    monkeypatch.setenv("SMTP_PASSWORD", "clave-app-prueba")

    def _fallar_brevo(_req, timeout=10):
        raise urllib.error.URLError("Sin conexión con Brevo")

    monkeypatch.setattr(correo_servicio.urllib.request, "urlopen", _fallar_brevo)
    monkeypatch.setattr(correo_servicio.smtplib, "SMTP", _ServidorSmtpFalso)

    ok, detalle = correo_servicio.enviar_correo(
        destinatario="usuario@ejemplo.com",
        asunto="Prueba Respaldo",
        contenido_html="<p>Código: 1234</p>",
        contenido_texto="Código: 1234",
    )

    assert ok is True
    assert "SMTP" in detalle


def test_brevo_falla_sin_respaldo_smtp_devuelve_false(monkeypatch):
    monkeypatch.setenv("BREVO_API_KEY", "xkeysib-prueba-123")
    monkeypatch.setenv("BREVO_REMITENTE_EMAIL", "no-reply@micajaplus.com")
    monkeypatch.delenv("SMTP_HOST", raising=False)
    monkeypatch.delenv("SMTP_USER", raising=False)
    monkeypatch.delenv("SMTP_PASSWORD", raising=False)

    def _fallar_brevo(_req, timeout=10):
        raise urllib.error.URLError("Tiempo de espera agotado")

    monkeypatch.setattr(correo_servicio.urllib.request, "urlopen", _fallar_brevo)

    ok, detalle = correo_servicio.enviar_correo(
        destinatario="usuario@ejemplo.com",
        asunto="Prueba Fallo",
        contenido_html="<p>Hola</p>",
    )

    assert ok is False
    assert "Brevo" in detalle


def test_sin_brevo_usa_smtp_directamente(monkeypatch):
    monkeypatch.delenv("BREVO_API_KEY", raising=False)
    monkeypatch.setenv("SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_USER", "correo@micajaplus.com")
    monkeypatch.setenv("SMTP_PASSWORD", "clave-app-prueba")

    monkeypatch.setattr(correo_servicio.smtplib, "SMTP", _ServidorSmtpFalso)

    ok, detalle = correo_servicio.enviar_correo(
        destinatario="usuario@ejemplo.com",
        asunto="Solo SMTP",
        contenido_html="<p>Hola</p>",
    )

    assert ok is True
    assert "SMTP" in detalle


def test_sin_credenciales_devuelve_false(monkeypatch):
    monkeypatch.delenv("BREVO_API_KEY", raising=False)
    monkeypatch.delenv("SMTP_HOST", raising=False)
    monkeypatch.delenv("SMTP_USER", raising=False)
    monkeypatch.delenv("SMTP_PASSWORD", raising=False)

    ok, detalle = correo_servicio.enviar_correo(
        destinatario="usuario@ejemplo.com",
        asunto="Sin config",
        contenido_html="<p>Hola</p>",
    )

    assert ok is False
    assert "Faltan credenciales SMTP" in detalle
