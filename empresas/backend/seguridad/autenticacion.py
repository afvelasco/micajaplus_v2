import json
import os
import urllib.error
import urllib.request
from urllib.parse import quote
from dotenv import load_dotenv

load_dotenv()

URL_AGW_USUARIOS = os.getenv(
    "URL_AGW_USUARIOS",
    "http://127.0.0.1:8000/agw/verificar-acceso"
)


def consultar_agw_usuarios(token, modulo="empresas", nit=""):
    token_limpio = str(token or "").strip()
    if token_limpio.lower().startswith("bearer "):
        token_limpio = token_limpio[7:].strip()

    cuerpo = json.dumps({
        "token": token_limpio,
        "modulo": modulo,
        "nit": nit
    }).encode("utf-8")

    peticion = urllib.request.Request(
        URL_AGW_USUARIOS,
        data=cuerpo,
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "Authorization": f"Bearer {quote(token_limpio, safe='.')}",
        },
        method="POST"
    )

    try:
        with urllib.request.urlopen(peticion, timeout=5) as respuesta:
            return json.loads(respuesta.read().decode("utf-8"))

    except urllib.error.HTTPError as error:
        try:
            return json.loads(error.read().decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return {
                "ok": False,
                "codigo": error.code,
                "error": "El AGW devolvió una respuesta no válida."
            }

    except (urllib.error.URLError, TimeoutError):
        return {
            "ok": False,
            "codigo": 503,
            "error": "El AGW de Usuarios no está disponible."
        }