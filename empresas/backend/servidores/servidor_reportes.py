from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
from logging.handlers import RotatingFileHandler
import mimetypes
import os
from pathlib import Path
import sys
from urllib.parse import parse_qs, urlparse
from dotenv import load_dotenv
from mysql.connector import Error as MySQLError

_DIR_BACKEND = Path(__file__).resolve().parent.parent
if str(_DIR_BACKEND) not in sys.path:
    sys.path.insert(0, str(_DIR_BACKEND))

from configuracion.conexion_base_datos import (
    iniciar_conexion_request,
    cerrar_conexion_request,
)
from exportadores.pdf_exportador import generar_pdf_reporte
from servicios.comerciales_servicio import (
    generar_informe_ventas,
    generar_informe_compras,
    generar_informe_ingresos_egresos,
    generar_informe_cartera,
    generar_informe_inventarios,
    generar_informe_cuentas_por_pagar,
)
from servicios.financieros_servicio import (
    generar_estado_situacion_financiera,
    generar_estado_resultados,
)

_RUTA_ENV = _DIR_BACKEND / ".env"
_RUTA_ENV_RAIZ = _DIR_BACKEND.parent.parent / ".env"
_DIR_FRONTEND = (_DIR_BACKEND.parent / "frontend").resolve()
if _RUTA_ENV.is_file():
    load_dotenv(_RUTA_ENV, override=True)
elif _RUTA_ENV_RAIZ.is_file():
    load_dotenv(_RUTA_ENV_RAIZ, override=False)

_DIR_LOGS = _DIR_BACKEND / "logs"
_DIR_LOGS.mkdir(exist_ok=True)
_LOGGER = logging.getLogger("reportes_empresas")
if not _LOGGER.handlers:
    _LOGGER.setLevel(logging.ERROR)
    _LOGGER.propagate = False
    _handler_log = RotatingFileHandler(
        _DIR_LOGS / "errores.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8"
    )
    _handler_log.setFormatter(
        logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s")
    )
    _LOGGER.addHandler(_handler_log)

RUTAS_REPORTES = {
    "/api/v1/reportes/ventas": generar_informe_ventas,
    "/api/v1/reportes/compras": generar_informe_compras,
    "/api/v1/reportes/ingresos-egresos": generar_informe_ingresos_egresos,
    "/api/v1/reportes/cartera": generar_informe_cartera,
    "/api/v1/reportes/inventarios": generar_informe_inventarios,
    "/api/v1/reportes/cuentas-por-pagar": generar_informe_cuentas_por_pagar,
    "/api/v1/reportes/estado-situacion-financiera": generar_estado_situacion_financiera,
    "/api/v1/reportes/estado-resultados": generar_estado_resultados,
}


class ManejadorReportesEmpresas(BaseHTTPRequestHandler):

    def log_error(self, format, *args) -> None:
        _LOGGER.error(format, *args)

    def _enviar_cors(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.send_header(
            "Access-Control-Allow-Headers",
            "Content-Type, Authorization, X-Company-NIT, X-Nit-Empresa",
        )

    def _responder_json(self, resultado: dict) -> None:
        copia = dict(resultado)
        codigo = int(copia.pop("codigo", 200))
        payload = json.dumps(copia, default=str, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self._enviar_cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def _responder_pdf(self, contenido_pdf: bytes, nombre_archivo: str) -> None:
        self.send_response(200)
        self._enviar_cors()
        self.send_header("Content-Type", "application/pdf")
        self.send_header("Content-Disposition", f'attachment; filename="{nombre_archivo}"')
        self.send_header("Content-Length", str(len(contenido_pdf)))
        self.end_headers()
        self.wfile.write(contenido_pdf)

    def _servir_estatico(self, ruta: str) -> bool:
        relativa = "reportes.html" if ruta in ("", "/") else ruta.lstrip("/")
        archivo = (_DIR_FRONTEND / relativa).resolve()

        if not archivo.is_relative_to(_DIR_FRONTEND) or not archivo.is_file():
            return False

        tipo_mime, _ = mimetypes.guess_type(str(archivo))
        contenido = archivo.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", tipo_mime or "application/octet-stream")
        self.send_header("Content-Length", str(len(contenido)))
        self.end_headers()
        self.wfile.write(contenido)
        return True

    def _extraer_token(self) -> str:
        auth = self.headers.get("Authorization", "").strip()
        if auth.lower().startswith("bearer "):
            return auth[7:].strip()
        return auth

    def _extraer_nit(self, query: dict) -> str:
        return (
            self.headers.get("X-Company-NIT")
            or self.headers.get("X-Nit-Empresa")
            or (query.get("nit") or [""])[0]
            or ""
        ).strip()

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self._enviar_cors()
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        ruta = parsed.path.rstrip("/")
        query = parse_qs(parsed.query)

        if ruta == "/health":
            self._responder_json({"ok": True, "codigo": 200, "servicio": "reportes_empresas"})
            return

        servicio = RUTAS_REPORTES.get(ruta)
        if not servicio:
            if not ruta.startswith("/api/") and self._servir_estatico(ruta):
                return
            self._responder_json({"ok": False, "codigo": 404, "error": "Ruta no encontrada."})
            return

        params = {k: v[0] for k, v in query.items() if v}
        token = self._extraer_token()
        nit = self._extraer_nit(query)

        try:
            iniciar_conexion_request()
            resultado = servicio(token, nit, params=params)
        except MySQLError:
            _LOGGER.exception("Error de BD en servidor de reportes")
            self._responder_json({"ok": False, "codigo": 500, "error": "Error de conexión con la base de datos."})
            return
        except Exception:
            _LOGGER.exception("Error interno en servidor de reportes")
            self._responder_json({"ok": False, "codigo": 500, "error": "Error interno en el servidor de reportes."})
            return
        finally:
            cerrar_conexion_request()

        if resultado.get("ok") and params.get("formato", "json").lower() == "pdf":
            pdf_bytes = generar_pdf_reporte(resultado)
            nombre = f"{resultado.get('reporte', 'reporte')}_{nit}.pdf"
            self._responder_pdf(pdf_bytes, nombre)
            return

        self._responder_json(resultado)


def main() -> None:
    host = os.getenv("REPORTES_HOST", "127.0.0.1").strip()
    port = int(os.getenv("PUERTO_MS_REPORTES", os.getenv("REPORTES_PORT", "8009")).strip())
    servidor = ThreadingHTTPServer((host, port), ManejadorReportesEmpresas)
    print(f"Servidor de Reportes de Empresas activo en http://{host}:{port}")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nDeteniendo servidor de reportes...")
    finally:
        servidor.server_close()


if __name__ == "__main__":
    main()