from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from urllib.parse import parse_qs, urlparse

from .enrutador import ContextoPeticion, EnrutadorHTTP

MAX_BYTES_PETICION = 65536


def crear_manejador_http(
    nombre_servicio: str, enrutador: EnrutadorHTTP
) -> type[BaseHTTPRequestHandler]:
    """Fabrica una clase BaseHTTPRequestHandler dedicada al modulo."""

    class ManejadorModulo(BaseHTTPRequestHandler):
        def _enviar_cabeceras_cors(self) -> None:
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header(
                "Access-Control-Allow-Methods", "GET, POST, PATCH, OPTIONS"
            )
            self.send_header(
                "Access-Control-Allow-Headers", "Content-Type, Authorization"
            )

        def _responder_json(
            self, resultado: dict, cabeceras_extra: dict[str, str] | None = None
        ) -> None:
            copia = dict(resultado)
            codigo_http = int(copia.pop("codigo", 200))
            payload = json.dumps(copia, default=str).encode("utf-8")

            self.send_response(codigo_http)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            if cabeceras_extra:
                for clave, valor in cabeceras_extra.items():
                    self.send_header(clave, valor)
            self._enviar_cabeceras_cors()
            self.end_headers()
            self.wfile.write(payload)

        def _leer_cuerpo_json(self) -> dict | None:
            try:
                largo = int(self.headers.get("Content-Length", 0))
                if largo <= 0 or largo > MAX_BYTES_PETICION:
                    return None
                crudo = self.rfile.read(largo).decode("utf-8")
                datos = json.loads(crudo)
                return datos if isinstance(datos, dict) else None
            except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
                return None

        def _extraer_token_header(self) -> str:
            cabecera = self.headers.get("Authorization", "")
            if not isinstance(cabecera, str):
                return ""
            if cabecera.lower().startswith("bearer "):
                return cabecera[7:].strip()
            return cabecera.strip()

        def _despachar(self, metodo: str, requiere_cuerpo: bool) -> None:
            url = urlparse(self.path)
            handler, params_ruta, metodos_permitidos = enrutador.resolver(
                metodo, url.path
            )

            if metodos_permitidos is not None:
                permitidos = ", ".join(metodos_permitidos)
                self._responder_json(
                    {
                        "ok": False,
                        "codigo": 405,
                        "error": f"Metodo '{metodo}' no permitido para '{url.path}'.",
                    },
                    cabeceras_extra={"Allow": permitidos},
                )
                return

            if handler is None:
                self._responder_json(
                    {
                        "ok": False,
                        "codigo": 404,
                        "error": f"El endpoint '{url.path}' no existe en '{nombre_servicio}'.",
                    }
                )
                return

            cuerpo = None
            if requiere_cuerpo:
                cuerpo = self._leer_cuerpo_json()
                if cuerpo is None:
                    self._responder_json(
                        {
                            "ok": False,
                            "codigo": 400,
                            "error": "Cuerpo JSON invalido, vacio o excede 64 KB.",
                        }
                    )
                    return

            query_cruda = parse_qs(url.query, keep_blank_values=False)
            query = {
                clave: valores[0] for clave, valores in query_cruda.items() if valores
            }

            token_sesion = str(query.get("token") or "").strip()
            if not token_sesion and isinstance(cuerpo, dict):
                token_sesion = str(cuerpo.get("token") or "").strip()
            if not token_sesion:
                token_sesion = self._extraer_token_header()

            contexto = ContextoPeticion(
                token=token_sesion,
                params_ruta=params_ruta,
                query=query,
                cuerpo=cuerpo,
            )
            try:
                resultado = handler(contexto)
            except Exception:
                resultado = {
                    "ok": False,
                    "codigo": 500,
                    "error": f"Error interno inesperado en '{nombre_servicio}'.",
                }
            self._responder_json(resultado)

        def do_OPTIONS(self) -> None:
            self.send_response(204)
            self._enviar_cabeceras_cors()
            self.end_headers()

        def do_GET(self) -> None:
            self._despachar("GET", requiere_cuerpo=False)

        def do_POST(self) -> None:
            self._despachar("POST", requiere_cuerpo=True)

        def do_PATCH(self) -> None:
            self._despachar("PATCH", requiere_cuerpo=True)

    ManejadorModulo.__name__ = f"Manejador_{nombre_servicio}"
    return ManejadorModulo


def iniciar_servidor_modulo(
    nombre_servicio: str,
    enrutador: EnrutadorHTTP,
    env_host: str,
    env_puerto: str,
    puerto_defecto: int,
) -> None:
    """Inicia el servidor HTTP del modulo."""
    host = os.getenv(env_host, "127.0.0.1")
    puerto = int(os.getenv(env_puerto, str(puerto_defecto)))
    manejador = crear_manejador_http(nombre_servicio, enrutador)
    servidor = ThreadingHTTPServer((host, puerto), manejador)
    print(f"Servidor '{nombre_servicio}' activo en http://{host}:{puerto}")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print(f"\nApagando servidor '{nombre_servicio}' de forma segura...")
        servidor.server_close()

