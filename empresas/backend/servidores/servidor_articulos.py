import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

from dotenv import load_dotenv

from configuracion.logger import obtener_logger
from modelos import ExcepcionDominio
from repositorios import ArticuloRepositorio
from seguridad import ClienteHttpServicios
from servicios import ArticuloServicio

load_dotenv()

_LOGGER = obtener_logger("ms_articulos")
MAXIMO_BYTES_PETICION = 8192

cliente_http = ClienteHttpServicios()
repositorio_articulos = ArticuloRepositorio()
servicio_articulos = ArticuloServicio(repositorio_articulos, cliente_http)


def normalizar_ruta_compatible(ruta: str) -> str:
    if ruta == "/api/articulos" or ruta.startswith("/api/articulos/"):
        return "/api/v1" + ruta[len("/api"):]
    return ruta


class ControladorHttpArticulos(BaseHTTPRequestHandler):
    def log_error(self, format, *args) -> None:
        _LOGGER.error(format, *args)

    def _enviar_cabeceras_cors(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        self.send_header(
            "Access-Control-Allow-Headers",
            "Content-Type, Authorization, X-Company-NIT, Empresa-NIT",
        )
        self.send_header("Access-Control-Expose-Headers", "Location")

    def _responder_json(self, codigo_http: int, datos_respuesta=None) -> None:
        self.send_response(codigo_http)
        self._enviar_cabeceras_cors()
        if datos_respuesta is None:
            self.end_headers()
            return

        cuerpo_bytes = json.dumps(
            datos_respuesta, default=str, ensure_ascii=False
        ).encode("utf-8")
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo_bytes)))
        self.end_headers()
        self.wfile.write(cuerpo_bytes)

    def _leer_cuerpo_json(self) -> dict:
        try:
            longitud = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            raise ExcepcionDominio("Content-Length debe ser un entero válido.")
        if longitud < 0:
            raise ExcepcionDominio("Content-Length no puede ser negativo.")
        if longitud > MAXIMO_BYTES_PETICION:
            raise ExcepcionDominio(
                "El cuerpo de la petición excede el máximo permitido (8 KB).", 413
            )
        if longitud == 0:
            return {}
        try:
            datos = json.loads(self.rfile.read(longitud).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ExcepcionDominio("Formato JSON mal formado en la petición.")
        if not isinstance(datos, dict):
            raise ExcepcionDominio("El cuerpo JSON debe ser un objeto estructurado.")
        return datos

    def _extraer_token_bearer(self) -> str:
        cabecera = self.headers.get("Authorization", "").strip()
        esquema, separador, credencial = cabecera.partition(" ")
        if separador and esquema.lower() == "bearer":
            return credencial.strip()
        return cabecera

    def _extraer_nit_cabecera(self) -> str:
        nit = self.headers.get("X-Company-NIT", self.headers.get("Empresa-NIT", ""))
        return nit.strip()

    def _ruta_y_query(self) -> tuple[str, dict[str, str]]:
        url = urlparse(self.path)
        ruta = normalizar_ruta_compatible(url.path.rstrip("/"))
        query = {
            clave: valores[0]
            for clave, valores in parse_qs(url.query).items()
            if valores
        }
        return ruta, query

    def _responder_error(self, error: ExcepcionDominio) -> None:
        self._responder_json(error.codigo_http, {"error": error.mensaje})

    def do_OPTIONS(self) -> None:
        self._responder_json(204)

    def do_GET(self) -> None:
        ruta, query = self._ruta_y_query()
        nit = self._extraer_nit_cabecera()
        token = self._extraer_token_bearer()
        try:
            if ruta == "/api/v1/articulos":
                resultado = servicio_articulos.listar_articulos(
                    token,
                    nit,
                    query.get("busqueda", ""),
                    query.get("tipo", "Todos"),
                    query.get("estado", "Todos"),
                )
                self._responder_json(200, resultado)
                return

            coincidencia = re.fullmatch(r"/api/v1/articulos/([^/]+)", ruta)
            if coincidencia:
                resultado = servicio_articulos.obtener_articulo(
                    token, nit, unquote(coincidencia.group(1))
                )
                self._responder_json(200, resultado)
                return

            self._responder_json(404, {"error": "Ruta de artículos no encontrada."})
        except ExcepcionDominio as error:
            self._responder_error(error)
        except Exception:
            _LOGGER.exception("Error interno en GET MS-ARTICULOS")
            self._responder_json(500, {"error": "Error interno del servidor."})

    def do_POST(self) -> None:
        ruta, _ = self._ruta_y_query()
        try:
            datos = self._leer_cuerpo_json()
            if ruta != "/api/v1/articulos":
                self._responder_json(404, {"error": "Ruta de artículos no encontrada."})
                return

            nit = self._extraer_nit_cabecera() or str(datos.get("nit", "")).strip()
            articulo = servicio_articulos.crear_articulo(
                self._extraer_token_bearer(), nit, datos
            )
            self._responder_json(201, articulo)
        except ExcepcionDominio as error:
            self._responder_error(error)
        except Exception:
            _LOGGER.exception("Error interno en POST MS-ARTICULOS")
            self._responder_json(500, {"error": "Error interno del servidor."})

    def do_PUT(self) -> None:
        ruta, _ = self._ruta_y_query()
        try:
            datos = self._leer_cuerpo_json()
            coincidencia = re.fullmatch(r"/api/v1/articulos/([^/]+)", ruta)
            if not coincidencia:
                self._responder_json(404, {"error": "Ruta de artículos no encontrada."})
                return

            articulo = servicio_articulos.actualizar_articulo(
                self._extraer_token_bearer(),
                self._extraer_nit_cabecera(),
                unquote(coincidencia.group(1)),
                datos,
            )
            self._responder_json(200, articulo)
        except ExcepcionDominio as error:
            self._responder_error(error)
        except Exception:
            _LOGGER.exception("Error interno en PUT MS-ARTICULOS")
            self._responder_json(500, {"error": "Error interno del servidor."})

    def do_DELETE(self) -> None:
        ruta, _ = self._ruta_y_query()
        try:
            coincidencia = re.fullmatch(r"/api/v1/articulos/([^/]+)", ruta)
            if not coincidencia:
                self._responder_json(404, {"error": "Ruta de artículos no encontrada."})
                return

            resultado = servicio_articulos.eliminar_articulo(
                self._extraer_token_bearer(),
                self._extraer_nit_cabecera(),
                unquote(coincidencia.group(1)),
            )
            self._responder_json(200, resultado)
        except ExcepcionDominio as error:
            self._responder_error(error)
        except Exception:
            _LOGGER.exception("Error interno en DELETE MS-ARTICULOS")
            self._responder_json(500, {"error": "Error interno del servidor."})


if __name__ == "__main__":
    host_servidor = os.getenv("HOST_MS_ARTICULOS", "127.0.0.1")
    puerto_servidor = int(os.getenv("PUERTO_MS_ARTICULOS", 8003))
    servidor_articulos = ThreadingHTTPServer(
        (host_servidor, puerto_servidor), ControladorHttpArticulos
    )
    print(
        f"Microservicio MS-ARTICULOS activo en "
        f"http://{host_servidor}:{puerto_servidor}"
    )
    try:
        servidor_articulos.serve_forever()
    except KeyboardInterrupt:
        print("\nApagando MS-ARTICULOS de forma segura...")
        servidor_articulos.server_close()