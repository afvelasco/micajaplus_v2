from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import re
import traceback
from urllib.parse import parse_qs, quote, unquote, urlparse
from mysql.connector import Error as MySQLError
from configuracion import cargar_entorno, iniciar_conexion_request, cerrar_conexion_request
from servicios import (
    listar_catalogo_iva,
    obtener_detalle_iva,
    validar_tarifa_iva_aplicable,
    registrar_nuevo_iva,
    modificar_estado_iva
)

cargar_entorno()

MAX_BYTES_PETICION = 8192

_CORS_ORIGENES_DEFECTO = (
    "http://127.0.0.1:8000,http://localhost:8000,"
    "http://127.0.0.1:8080,http://localhost:8080,"
    "http://127.0.0.1:5500,http://localhost:5500"
)

_PATRON_IVA_ID = re.compile(r"^/api/v1/iva/([^/]+)$")
_PATRON_IVA_ESTADO = re.compile(r"^/api/v1/iva/([^/]+)/estado$")
_PATRON_IVA_VALIDAR = re.compile(r"^/api/v1/iva/([^/]+)/validar$")


def _bool_query(query: dict, clave: str, defecto: bool = False) -> bool:
    valores = query.get(clave)
    if not valores:
        return defecto
    return valores[0].strip().lower() in ("1", "true", "si", "yes")


def _origenes_cors_permitidos() -> frozenset[str]:
    crudo = os.getenv("CORS_ORIGENES", _CORS_ORIGENES_DEFECTO)
    return frozenset(
        origen.strip().rstrip("/")
        for origen in crudo.split(",")
        if origen.strip()
    )


def _construir_cookie_sesion(valor: str) -> str:
    max_age = int(os.getenv("TOKEN_EXPIRACION_SEGUNDOS", "28800"))
    cookie = f"agw_sesion={valor}; Path=/; Max-Age={max_age}; HttpOnly; SameSite=Lax"
    if os.getenv("COOKIE_SECURE", "false").strip().lower() == "true":
        cookie += "; Secure"
    return cookie


class ServidorIVA(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class ManejadorMicroservicioIVA(BaseHTTPRequestHandler):
    timeout = 10

    def _enviar_cabeceras_seguridad(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "same-origin")
        self.send_header("Permissions-Policy", "geolocation=(), microphone=(), camera=()")

    def _enviar_cabeceras_cors(self) -> None:
        permitidos = _origenes_cors_permitidos()
        origen = self.headers.get("Origin")
        if "*" in permitidos:
            self.send_header("Access-Control-Allow-Origin", "*")
        elif origen:
            origen_limpio = origen.strip().rstrip("/")
            if origen_limpio in permitidos:
                self.send_header("Access-Control-Allow-Origin", origen_limpio)
                self.send_header("Access-Control-Allow-Credentials", "true")
            self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PATCH, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Nit-Empresa, X-Company-NIT")

    def _responder_json(self, resultado: dict) -> None:
        copia = dict(resultado)
        codigo_http = int(copia.pop("codigo", 200))
        token_renovado = copia.pop("_token_renovado", None)
        payload = json.dumps(copia, default=str, ensure_ascii=False).encode("utf-8")

        self.send_response(codigo_http)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        if isinstance(token_renovado, str) and token_renovado.strip():
            token_seguro = quote(token_renovado.strip(), safe=".")
            self.send_header("Set-Cookie", _construir_cookie_sesion(token_seguro))
        self._enviar_cabeceras_seguridad()
        self._enviar_cabeceras_cors()
        self.end_headers()
        self.wfile.write(payload)

    def _es_json(self) -> bool:
        tipo = (self.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
        return tipo == "application/json"

    def _leer_cuerpo_json(self, permitir_vacio: bool = False) -> dict | None:
        try:
            largo = int(self.headers.get("Content-Length", 0))
            if largo == 0 and permitir_vacio:
                return {}
            if largo <= 0 or largo > MAX_BYTES_PETICION:
                return None
            crudo = self.rfile.read(largo).decode("utf-8")
            datos = json.loads(crudo)
            return datos if isinstance(datos, dict) else None
        except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
            return None

    def _leer_cookie(self, nombre: str) -> str:
        cabecera_cookie = self.headers.get("Cookie", "")
        if not cabecera_cookie:
            return ""
        cookies = SimpleCookie()
        try:
            cookies.load(cabecera_cookie)
        except Exception:
            return ""
        morsel = cookies.get(nombre)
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

        return self._leer_cookie("agw_sesion")

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self._enviar_cabeceras_seguridad()
        self._enviar_cabeceras_cors()
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        ruta = parsed.path.rstrip("/")
        query = parse_qs(parsed.query)

        if ruta in ("/salud", "/iva/salud", "/api/v1/iva/salud"):
            self._responder_json({
                "ok": True,
                "codigo": 200,
                "servicio": "ms-07-gestion-iva",
                "alcance": "GLOBAL",
                "estado": "ACTIVO"
            })
            return

        try:
            iniciar_conexion_request()
            token = self._extraer_token()

            # 1. GET /api/v1/iva/activos -> tarifas activas y vigentes (consumo Ventas/Compras/Movil)
            if ruta == "/api/v1/iva/activos":
                solo_vigentes = _bool_query(query, "solo_vigentes", defecto=True)
                resultado = listar_catalogo_iva(
                    token,
                    filtros={
                        "solo_activos": True,
                        "solo_vigentes": solo_vigentes,
                        "fecha": query.get("fecha", [None])[0]
                    }
                )
                self._responder_json(resultado)
                return

            # 2. GET /api/v1/iva -> listado general historico con filtros opcionales
            if ruta == "/api/v1/iva":
                filtros = {
                    "solo_activos": _bool_query(query, "solo_activos", defecto=False),
                    "solo_vigentes": _bool_query(query, "solo_vigentes", defecto=False),
                    "estado": query.get("estado", [None])[0],
                    "fecha": query.get("fecha", [None])[0]
                }
                resultado = listar_catalogo_iva(token, filtros=filtros)
                self._responder_json(resultado)
                return

            # 3. GET /api/v1/iva/<id_iva>/validar -> verifica aplicabilidad para factura en fecha dada
            match_validar = _PATRON_IVA_VALIDAR.match(ruta)
            if match_validar:
                id_iva = unquote(match_validar.group(1))
                fecha = query.get("fecha", [None])[0]
                resultado = validar_tarifa_iva_aplicable(token, id_iva=id_iva, fecha=fecha)
                self._responder_json(resultado)
                return

            # 4. GET /api/v1/iva/<id_iva> -> consulta individual
            match_id = _PATRON_IVA_ID.match(ruta)
            if match_id:
                id_iva = unquote(match_id.group(1))
                resultado = obtener_detalle_iva(token, id_iva=id_iva)
                self._responder_json(resultado)
                return

            self._responder_json({
                "ok": False,
                "codigo": 404,
                "error": "El recurso solicitado no existe en ms-07-gestion-iva."
            })

        except (MySQLError, Exception):
            traceback.print_exc()
            self._responder_json({
                "ok": False,
                "codigo": 500,
                "error": "No fue posible completar la solicitud. Intentalo nuevamente."
            })
        finally:
            cerrar_conexion_request()

    def do_POST(self) -> None:
        ruta = urlparse(self.path).path.rstrip("/")
        if ruta not in ("/api/v1/iva", "/iva/crear", "/iva/listar", "/iva/estado"):
            self._responder_json({
                "ok": False,
                "codigo": 404,
                "error": "El recurso solicitado no existe en ms-07-gestion-iva."
            })
            return

        if not self._es_json():
            self._responder_json({
                "ok": False,
                "codigo": 415,
                "error": "Solo se aceptan peticiones application/json."
            })
            return

        cuerpo = self._leer_cuerpo_json(permitir_vacio=(ruta == "/iva/listar"))
        if cuerpo is None:
            self._responder_json({
                "ok": False,
                "codigo": 400,
                "error": "Cuerpo JSON invalido, vacio o excede 8 KB."
            })
            return

        try:
            iniciar_conexion_request()
            token = self._extraer_token(cuerpo)

            if ruta in ("/api/v1/iva", "/iva/crear"):
                resultado = registrar_nuevo_iva(token, datos=cuerpo)
            elif ruta == "/iva/listar":
                resultado = listar_catalogo_iva(token, filtros=cuerpo)
            else:
                resultado = modificar_estado_iva(token, datos=cuerpo)

            self._responder_json(resultado)

        except (MySQLError, Exception):
            traceback.print_exc()
            self._responder_json({
                "ok": False,
                "codigo": 500,
                "error": "No fue posible completar la solicitud. Intentalo nuevamente."
            })
        finally:
            cerrar_conexion_request()

    def do_PATCH(self) -> None:
        ruta = urlparse(self.path).path.rstrip("/")
        match_estado = _PATRON_IVA_ESTADO.match(ruta)

        if not match_estado:
            self._responder_json({
                "ok": False,
                "codigo": 404,
                "error": "El recurso solicitado no existe en ms-07-gestion-iva."
            })
            return

        if not self._es_json():
            self._responder_json({
                "ok": False,
                "codigo": 415,
                "error": "Solo se aceptan peticiones application/json."
            })
            return

        cuerpo = self._leer_cuerpo_json()
        if cuerpo is None:
            self._responder_json({
                "ok": False,
                "codigo": 400,
                "error": "Cuerpo JSON invalido, vacio o excede 8 KB."
            })
            return

        try:
            iniciar_conexion_request()
            token = self._extraer_token(cuerpo)
            datos = dict(cuerpo)
            datos["id_iva"] = unquote(match_estado.group(1))
            resultado = modificar_estado_iva(token, datos=datos)
            self._responder_json(resultado)
        except (MySQLError, Exception):
            traceback.print_exc()
            self._responder_json({
                "ok": False,
                "codigo": 500,
                "error": "No fue posible completar la solicitud. Intentalo nuevamente."
            })
        finally:
            cerrar_conexion_request()

    def do_PUT(self) -> None:
        self._responder_json({
            "ok": False,
            "codigo": 405,
            "error": "Operacion bloqueada por inmutabilidad historica. Para cambiar una tarifa, cree un nuevo IVA y desactive el anterior."
        })

    def do_DELETE(self) -> None:
        self._responder_json({
            "ok": False,
            "codigo": 405,
            "error": "No se permite eliminar tarifas de IVA. Use PATCH /api/v1/iva/{id_iva}/estado con estado='INACTIVO'."
        })


if __name__ == "__main__":
    host = os.getenv("IVA_HOST", "0.0.0.0").strip()
    puerto = int((os.getenv("IVA_PORT") or os.getenv("PUERTO_MS_IVA") or "8008").strip())
    servidor = ServidorIVA((host, puerto), ManejadorMicroservicioIVA)
    print(f"Microservicio MS-07 Gestion de IVA activo en http://{host}:{puerto}")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nApagando MS-07 Gestion de IVA de forma segura...")
        servidor.server_close()
