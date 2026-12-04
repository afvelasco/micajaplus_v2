from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
import socket
import subprocess
import sys
import traceback
from pathlib import Path
from urllib.parse import quote, unquote, urlparse
from mysql.connector import Error as MySQLError
from configuracion import iniciar_conexion_request, cerrar_conexion_request
from seguridad.token_identidad import TIEMPO_EXPIRACION
from servicios import (
    autenticar_usuario_login,
    solicitar_recuperacion_clave,
    solicitar_codigo_recuperacion,
    verificar_codigo_recuperacion,
    confirmar_nueva_clave,
    autorizar_peticion_agw,
    registrar_nuevo_usuario,
    vincular_usuario_empresa,
    modificar_estado_usuario,
    modificar_estado_vinculo_empresa
)

_DIR_BASE = Path(__file__).resolve().parent.parent
_RAIZ_PROYECTO = _DIR_BASE.parent
_FRONTEND_DIR = (
    _DIR_BASE / "frontend" / "model"
    if (_DIR_BASE / "frontend" / "model").is_dir()
    else _DIR_BASE / "frontend" / "usuarios"
    if (_DIR_BASE / "frontend" / "usuarios").is_dir()
    else _DIR_BASE / "model"
    if (_DIR_BASE / "model").is_dir()
    else _DIR_BASE
)

MAX_BYTES_PETICION = 8192

_PUERTO_MS_EMPRESAS = int(os.getenv("PUERTO_MS_EMPRESAS", "3000"))
_URL_FRONTEND_EMPRESAS = os.getenv(
    "URL_FRONTEND_EMPRESAS",
    "http://127.0.0.1:5500/empresas/frontend/dashboard_principal.html"
).strip()
_CORS_ORIGENES_DEFECTO = (
    "http://127.0.0.1:8000,http://localhost:8000,"
    "http://127.0.0.1:5500,http://localhost:5500"
)

_RUTAS_PUBLICAS = frozenset({
    "",
    "index.html",
    "login.html",
    "recuperar.html",
    "codigo.html",
    "nuevacontra.html"
})
_PREFIJOS_ESTATICOS = ("complementos/", "insumos/", "js/")
_ARCHIVOS_HTML_PUBLICOS = frozenset({
    "index.html",
    "recuperar.html",
    "codigo.html",
    "nuevacontra.html",
    "crea_usuarios.html",
    "vincular_usuario.html"
})
_MODULOS_POR_RUTA = {
    "empresas": "empresas",
    "ventas": "ventas",
    "compras": "compras"
}


def _origenes_cors_permitidos() -> frozenset[str]:
    crudo = os.getenv("CORS_ORIGENES", _CORS_ORIGENES_DEFECTO)
    return frozenset(
        origen.strip().rstrip("/")
        for origen in crudo.split(",")
        if origen.strip()
    )


def _puerto_activo(host: str, puerto: int) -> bool:
    try:
        with socket.create_connection((host, puerto), timeout=0.5):
            return True
    except OSError:
        return False


def _encender_modulo_empresas() -> None:
    if _puerto_activo("127.0.0.1", _PUERTO_MS_EMPRESAS):
        return

    dir_empresas_backend = _RAIZ_PROYECTO / "empresas" / "backend"
    script_empresas = dir_empresas_backend / "servidores" / "servidor_empresas.py"
    if not script_empresas.is_file():
        return

    entorno = os.environ.copy()
    pythonpath_actual = entorno.get("PYTHONPATH", "")
    entorno["PYTHONPATH"] = (
        f"{dir_empresas_backend}{os.pathsep}{pythonpath_actual}"
        if pythonpath_actual
        else str(dir_empresas_backend)
    )

    opciones = {
        "cwd": str(dir_empresas_backend),
        "env": entorno,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
    }
    if os.name == "nt":
        opciones["creationflags"] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        opciones["start_new_session"] = True

    try:
        subprocess.Popen([sys.executable, str(script_empresas)], **opciones)
    except Exception:
        traceback.print_exc()


def _crear_handler_admin(funcion):
    def _handler(manejador: "ManejadorAGWUsuarios", cuerpo: dict) -> None:
        token = manejador._extraer_token(cuerpo)
        acceso = autorizar_peticion_agw(token, "usuarios")
        if not acceso.get("ok"):
            manejador._responder_json(acceso)
            return

        cookie = None
        if acceso.get("token"):
            token_seguro = quote(acceso["token"], safe=".")
            cookie = f"agw_sesion={token_seguro}; Path=/; Max-Age={TIEMPO_EXPIRACION}; HttpOnly; SameSite=Lax"

        manejador._responder_json(funcion(token, datos=cuerpo), cookie_header=cookie)
    return _handler


def _resolver_archivo_publico(ruta_relativa: str) -> Path | None:
    if ruta_relativa == "login.html":
        ruta_archivo = _FRONTEND_DIR / "login.html"
        if not ruta_archivo.is_file():
            ruta_archivo = _FRONTEND_DIR / "index.html"
    elif ruta_relativa in _ARCHIVOS_HTML_PUBLICOS:
        ruta_archivo = _FRONTEND_DIR / ruta_relativa
    else:
        prefijo = next(
            (prefijo for prefijo in _PREFIJOS_ESTATICOS if ruta_relativa.startswith(prefijo)),
            None
        )
        if prefijo is None:
            return None
        directorio = (_FRONTEND_DIR / prefijo.rstrip("/")).resolve()
        ruta_archivo = (directorio / ruta_relativa[len(prefijo):]).resolve()
        if not ruta_archivo.is_relative_to(directorio):
            return None

    ruta_archivo = ruta_archivo.resolve()
    if not ruta_archivo.is_relative_to(_FRONTEND_DIR.resolve()) or not ruta_archivo.is_file():
        return None
    return ruta_archivo


class ManejadorAGWUsuarios(BaseHTTPRequestHandler):

    def send_error(self, code, message=None, explain=None) -> None:
        try:
            self._responder_404_opaco()
        except Exception:
            pass

    def _enviar_cabeceras_cors(self) -> None:
        origen = self.headers.get("Origin")
        if origen:
            origen_limpio = origen.strip().rstrip("/")
            if origen_limpio in _origenes_cors_permitidos():
                self.send_header("Access-Control-Allow-Origin", origen_limpio)
                self.send_header("Access-Control-Allow-Credentials", "true")
            self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")

    def _responder_json(self, resultado: dict, cookie_header: str | None = None) -> None:
        copia_respuesta = dict(resultado)
        codigo_http = int(copia_respuesta.pop("codigo", 200))
        payload = json.dumps(copia_respuesta, default=str, ensure_ascii=False).encode("utf-8")

        self.send_response(codigo_http)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        if cookie_header:
            self.send_header("Set-Cookie", cookie_header)
        self._enviar_cabeceras_cors()
        self.end_headers()
        self.wfile.write(payload)

    def _responder_404_opaco(self) -> None:
        self.send_response(404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", "0")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()

    def _leer_cuerpo_json(self, permitir_vacio: bool = False) -> dict | None:
        try:
            largo = int(self.headers.get("Content-Length", 0))
            if largo == 0 and permitir_vacio:
                return {}
            if largo <= 0 or largo > MAX_BYTES_PETICION:
                return None
            datos = json.loads(self.rfile.read(largo).decode("utf-8"))
            return datos if isinstance(datos, dict) else None
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
            return None

    def _extraer_token_cookie(self) -> str:
        cabecera_cookie = self.headers.get("Cookie", "")
        if not cabecera_cookie:
            return ""
        cookies = SimpleCookie()
        try:
            cookies.load(cabecera_cookie)
        except Exception:
            return ""
        morsel = cookies.get("agw_sesion")
        return unquote(morsel.value) if morsel else ""

    def _extraer_token(self, cuerpo: dict | None = None) -> str:
        if isinstance(cuerpo, dict) and isinstance(cuerpo.get("token"), str) and cuerpo["token"].strip():
            return unquote(cuerpo["token"].strip())

        cabecera = self.headers.get("Authorization", "")
        if isinstance(cabecera, str) and cabecera.strip():
            limpio = cabecera.removeprefix("Bearer ").strip()
            try:
                limpio = limpio.encode("latin-1").decode("utf-8")
            except (UnicodeEncodeError, UnicodeDecodeError):
                pass
            return unquote(limpio)

        return ""

    def _resolver_modulo_ruta(self, ruta_relativa: str) -> str:
        raiz = ruta_relativa.split("/", 1)[0].split(".", 1)[0].lower()
        return _MODULOS_POR_RUTA.get(raiz, "usuarios")

    def _es_ruta_publica(self, ruta_relativa: str) -> bool:
        return ruta_relativa in _RUTAS_PUBLICAS or ruta_relativa.startswith(_PREFIJOS_ESTATICOS)

    def _ruta_segura(self, ruta_relativa: str) -> bool:
        if not ruta_relativa or len(ruta_relativa) > 255 or "\\" in ruta_relativa:
            return False
        if any(ord(caracter) < 32 or ord(caracter) == 127 for caracter in ruta_relativa):
            return False
        decodificada = unquote(ruta_relativa)
        if "\x00" in decodificada or "\\" in decodificada:
            return False
        return all(segmento not in ("..", ".") for segmento in decodificada.split("/"))

    def _acceso_pagina_permitido(self, ruta_relativa: str) -> bool:
        if self._es_ruta_publica(ruta_relativa):
            return True

        token = self._extraer_token_cookie()
        if not token:
            return False

        modulo = self._resolver_modulo_ruta(ruta_relativa)
        try:
            iniciar_conexion_request()
            acceso = autorizar_peticion_agw(token, modulo)
        except Exception:
            return False
        finally:
            cerrar_conexion_request()

        return bool(acceso.get("ok"))

    def _post_login(self, cuerpo: dict) -> None:
        identificacion = str(cuerpo.get("identificacion") or cuerpo.get("credencial") or "")
        contrasena = str(cuerpo.get("contrasena", ""))
        plataforma = str(cuerpo.get("plataforma", "WEB"))
        resultado = autenticar_usuario_login(identificacion, contrasena, plataforma)

        cookie = None
        if resultado.get("ok") and resultado.get("token"):
            token_seguro = quote(resultado["token"], safe=".")
            cookie = f"agw_sesion={token_seguro}; Path=/; Max-Age={TIEMPO_EXPIRACION}; HttpOnly; SameSite=Lax"
            _encender_modulo_empresas()
            if resultado.get("plataforma") == "WEB" and _URL_FRONTEND_EMPRESAS:
                resultado = dict(resultado)
                resultado["redirigir_a"] = f"{_URL_FRONTEND_EMPRESAS}#token={token_seguro}"
        self._responder_json(resultado, cookie_header=cookie)

    def _post_logout(self, _cuerpo: dict) -> None:
        self._responder_json(
            {"ok": True, "codigo": 200, "redirigir_a": "/index.html"},
            cookie_header="agw_sesion=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax"
        )

    def _post_recuperar(self, cuerpo: dict) -> None:
        correo = str(cuerpo.get("correo_electronico", ""))
        url_base = str(cuerpo.get("url_base", ""))
        self._responder_json(solicitar_recuperacion_clave(correo, url_base))

    def _post_enviar_codigo(self, cuerpo: dict) -> None:
        correo = str(cuerpo.get("correo_electronico", ""))
        self._responder_json(solicitar_codigo_recuperacion(correo))

    def _post_verificar_codigo(self, cuerpo: dict) -> None:
        correo = str(cuerpo.get("correo_electronico", ""))
        codigo = str(cuerpo.get("codigo", ""))
        self._responder_json(verificar_codigo_recuperacion(correo, codigo))

    def _post_nueva_clave(self, cuerpo: dict) -> None:
        token_rec = unquote(str(cuerpo.get("token_recuperacion", "")).strip())
        nueva_clave = str(cuerpo.get("nueva_contrasena", ""))
        self._responder_json(confirmar_nueva_clave(token_rec, nueva_clave))

    def _post_verificar_acceso(self, cuerpo: dict) -> None:
        token = self._extraer_token(cuerpo)
        modulo = str(cuerpo.get("modulo", ""))
        nit = str(cuerpo.get("nit", ""))
        resultado = autorizar_peticion_agw(token, modulo, nit)

        cookie = None
        if resultado.get("ok") and resultado.get("token"):
            token_seguro = quote(resultado["token"], safe=".")
            cookie = f"agw_sesion={token_seguro}; Path=/; Max-Age={TIEMPO_EXPIRACION}; HttpOnly; SameSite=Lax"

        self._responder_json(resultado, cookie_header=cookie)

    def do_GET(self) -> None:
        ruta = urlparse(self.path).path.rstrip("/")
        if ruta.startswith(("/agw/", "/usuarios/")):
            self._responder_404_opaco()
            return

        ruta_relativa = urlparse(self.path).path.lstrip("/") or "index.html"

        if not self._ruta_segura(ruta_relativa):
            self._responder_404_opaco()
            return

        if not self._acceso_pagina_permitido(ruta_relativa):
            self._responder_404_opaco()
            return

        ruta_archivo = _resolver_archivo_publico(ruta_relativa)
        if ruta_archivo is None:
            self._responder_404_opaco()
            return

        try:
            contenido = ruta_archivo.read_bytes()
        except OSError:
            self._responder_404_opaco()
            return

        mime, _ = mimetypes.guess_type(str(ruta_archivo))

        self.send_response(200)
        self.send_header("Content-Type", mime or "application/octet-stream")
        self.send_header("Content-Length", str(len(contenido)))
        self.send_header("Cache-Control", "no-store")
        self._enviar_cabeceras_cors()
        self.end_headers()
        self.wfile.write(contenido)

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self._enviar_cabeceras_cors()
        self.end_headers()

    def do_POST(self) -> None:
        ruta = urlparse(self.path).path.rstrip("/")
        definicion = _RUTAS_POST.get(ruta)
        if definicion is None:
            self._responder_json({
                "ok": False,
                "codigo": 404,
                "error": "El recurso solicitado no existe."
            })
            return

        handler, requiere_bd = definicion
        cuerpo = self._leer_cuerpo_json(permitir_vacio=not requiere_bd)
        if cuerpo is None:
            self._responder_json({
                "ok": False,
                "codigo": 400,
                "error": "Cuerpo JSON invalido, vacio o excede 8 KB."
            })
            return

        try:
            if requiere_bd:
                iniciar_conexion_request()
            handler(self, cuerpo)
        except (MySQLError, Exception):
            traceback.print_exc()
            self._responder_json({
                "ok": False,
                "codigo": 500,
                "error": "No fue posible completar la solicitud. Inténtalo nuevamente."
            })
        finally:
            if requiere_bd:
                cerrar_conexion_request()


_RUTAS_POST = {
    "/agw/login": (ManejadorAGWUsuarios._post_login, True),
    "/agw/logout": (ManejadorAGWUsuarios._post_logout, False),
    "/agw/recuperar": (ManejadorAGWUsuarios._post_recuperar, True),
    "/agw/enviar-codigo": (ManejadorAGWUsuarios._post_enviar_codigo, True),
    "/agw/verificar-codigo": (ManejadorAGWUsuarios._post_verificar_codigo, True),
    "/agw/nueva-clave": (ManejadorAGWUsuarios._post_nueva_clave, True),
    "/agw/verificar-acceso": (ManejadorAGWUsuarios._post_verificar_acceso, True),
    "/usuarios/crear": (_crear_handler_admin(registrar_nuevo_usuario), True),
    "/usuarios/vincular-empresa": (_crear_handler_admin(vincular_usuario_empresa), True),
    "/usuarios/estado": (_crear_handler_admin(modificar_estado_usuario), True),
    "/usuarios/estado-vinculo": (_crear_handler_admin(modificar_estado_vinculo_empresa), True)
}


if __name__ == "__main__":
    host = "0.0.0.0"
    puerto = 8000
    servidor = ThreadingHTTPServer((host, puerto), ManejadorAGWUsuarios)
    print(f"Servidor AGW de Usuarios activo en http://{host}:{puerto}")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nApagando el Servidor AGW de forma segura...")
        servidor.server_close()