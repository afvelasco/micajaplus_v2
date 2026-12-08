import os
import re
import json
from urllib.parse import urlparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from dotenv import load_dotenv

from configuracion import obtener_conexion_base_datos
from configuracion.logger import obtener_logger
from modelos import ExcepcionDominio
from repositorios import SaldoInicialRepositorio
from seguridad import ClienteHttpServicios, exigir_contexto_empresa
from servicios import SaldoInicialServicio

load_dotenv()

_LOGGER = obtener_logger("ms_saldos")
MAXIMO_BYTES_PETICION = 8192

cliente_http_servicios = ClienteHttpServicios()
repositorio_saldos = SaldoInicialRepositorio()
servicio_saldos = SaldoInicialServicio(repositorio_saldos, cliente_http_servicios)


def _listar_subcuentas_activas() -> list[dict]:
    conexion = obtener_conexion_base_datos()
    cursor = None
    try:
        cursor = conexion.cursor(dictionary=True)
        cursor.execute(
            "SELECT subcuenta, descrip_subc FROM puc WHERE estado = 'ACTIVO' ORDER BY subcuenta"
        )
        return cursor.fetchall()
    finally:
        if cursor is not None:
            cursor.close()
        conexion.close()


class ControladorHttpSaldosIniciales(BaseHTTPRequestHandler):
    def log_error(self, format, *args) -> None:
        _LOGGER.error(format, *args)

    def _enviar_cabeceras_cors(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Company-NIT, Empresa-NIT")
        self.send_header("Access-Control-Expose-Headers", "Location")

    def _responder_json(
        self,
        codigo_http: int,
        datos_respuesta: dict | list | None = None,
        cabeceras_adicionales: dict | None = None
    ) -> None:
        self.send_response(codigo_http)
        self._enviar_cabeceras_cors()

        if cabeceras_adicionales:
            for clave, valor in cabeceras_adicionales.items():
                self.send_header(clave, valor)

        if datos_respuesta is None:
            self.end_headers()
            return

        cuerpo_bytes = json.dumps(datos_respuesta, default=str, ensure_ascii=False).encode("utf-8")
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo_bytes)))
        self.end_headers()
        self.wfile.write(cuerpo_bytes)

    def _leer_cuerpo_json(self) -> dict:
        longitud = int(self.headers.get("Content-Length", 0))
        if longitud <= 0:
            return {}
        if longitud > MAXIMO_BYTES_PETICION:
            raise ExcepcionDominio("El payload excede el tamano maximo permitido (8 KB).", 413)
        try:
            texto_crudo = self.rfile.read(longitud).decode("utf-8")
            datos = json.loads(texto_crudo)
            if not isinstance(datos, dict):
                raise ExcepcionDominio("El cuerpo JSON debe ser un objeto estructurado.", 400)
            return datos
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ExcepcionDominio("Formato JSON mal formado en la peticion.", 400)

    def _extraer_token_bearer(self) -> str:
        cabecera_auth = self.headers.get("Authorization", "")
        if not isinstance(cabecera_auth, str):
            return ""
        esquema, separador, credencial = cabecera_auth.strip().partition(" ")
        if separador and esquema.lower() == "bearer":
            return credencial.strip()
        return cabecera_auth.strip()

    def _extraer_nit_cabecera(self) -> str:
        cabecera_nit = self.headers.get("X-Company-NIT", self.headers.get("Empresa-NIT", ""))
        return cabecera_nit.strip() if isinstance(cabecera_nit, str) else ""

    def do_OPTIONS(self) -> None:
        self._responder_json(204)

    def do_GET(self) -> None:
        ruta = urlparse(self.path).path.rstrip("/")

        try:
            token_sesion = self._extraer_token_bearer()

            if ruta == "/api/v1/saldos-iniciales/subcuentas":
                cliente_http_servicios.verificar_autorizacion_usuario_agw(token_sesion)
                self._responder_json(200, _listar_subcuentas_activas())
                return

            coincidencia_empresa = re.match(r"^/api/v1/saldos-iniciales/empresa/([0-9]+)$", ruta)
            if coincidencia_empresa:
                nit_solicitado = coincidencia_empresa.group(1)
                nit_cabecera = self._extraer_nit_cabecera() or nit_solicitado
                exigir_contexto_empresa(
                    cliente_http_servicios, token_sesion, nit_cabecera, "empresas"
                )
                resultado = servicio_saldos.consultar_saldo_por_empresa(nit_solicitado)
                self._responder_json(200, resultado)
                return

            self._responder_json(404, {"error": f"Endpoint GET '{self.path}' no encontrado en MS-SALDOS-INICIALES."})

        except ExcepcionDominio as error_dominio:
            self._responder_json(error_dominio.codigo_http, {"error": error_dominio.mensaje})
        except Exception:
            _LOGGER.exception("Error interno en GET MS-SALDOS-INICIALES")
            self._responder_json(500, {"error": "Error interno del servidor."})

    def do_POST(self) -> None:
        ruta = urlparse(self.path).path.rstrip("/")

        try:
            token_sesion = self._extraer_token_bearer()
            cuerpo_datos = self._leer_cuerpo_json()

            if ruta == "/api/v1/saldos-iniciales":
                nit_objetivo = str(cuerpo_datos.get("nit", "")).strip()
                nit_cabecera = self._extraer_nit_cabecera() or nit_objetivo
                exigir_contexto_empresa(
                    cliente_http_servicios, token_sesion, nit_cabecera, "empresas"
                )

                saldo_creado = servicio_saldos.registrar_saldo_inicial(cuerpo_datos, token_sesion)
                self._responder_json(
                    codigo_http=201,
                    datos_respuesta=saldo_creado,
                    cabeceras_adicionales={"Location": f"/api/v1/saldos-iniciales/empresa/{saldo_creado['nit']}"}
                )
                return

            coincidencia_consolidar = re.match(r"^/api/v1/saldos-iniciales/([^/]+)/consolidar$", ruta)
            if coincidencia_consolidar:
                id_saldo_inicial = coincidencia_consolidar.group(1)
                nit_cabecera = self._extraer_nit_cabecera()
                exigir_contexto_empresa(
                    cliente_http_servicios, token_sesion, nit_cabecera, "empresas"
                )

                resultado = servicio_saldos.consolidar_balance_apertura(id_saldo_inicial, token_sesion)
                self._responder_json(200, resultado)
                return

            self._responder_json(404, {"error": f"Endpoint POST '{self.path}' no encontrado."})

        except ExcepcionDominio as error_dominio:
            cuerpo_error = {"error": error_dominio.mensaje}
            if error_dominio.detalles:
                cuerpo_error["detalles"] = error_dominio.detalles
            self._responder_json(error_dominio.codigo_http, cuerpo_error)
        except Exception:
            _LOGGER.exception("Error interno en POST MS-SALDOS-INICIALES")
            self._responder_json(500, {"error": "Error interno del servidor."})

    def do_PUT(self) -> None:
        ruta = urlparse(self.path).path.rstrip("/")

        try:
            token_sesion = self._extraer_token_bearer()
            cuerpo_datos = self._leer_cuerpo_json()

            coincidencia_actualizar = re.match(r"^/api/v1/saldos-iniciales/([^/]+)$", ruta)
            if coincidencia_actualizar:
                id_saldo_inicial = coincidencia_actualizar.group(1)
                nit_cabecera = self._extraer_nit_cabecera()
                exigir_contexto_empresa(
                    cliente_http_servicios, token_sesion, nit_cabecera, "empresas"
                )

                resultado = servicio_saldos.actualizar_borrador_saldo(
                    id_saldo_inicial=id_saldo_inicial,
                    datos_peticion=cuerpo_datos,
                    token_sesion=token_sesion
                )
                self._responder_json(200, resultado)
                return

            self._responder_json(404, {"error": f"Endpoint PUT '{self.path}' no encontrado."})

        except ExcepcionDominio as error_dominio:
            self._responder_json(error_dominio.codigo_http, {"error": error_dominio.mensaje})
        except Exception:
            _LOGGER.exception("Error interno en PUT MS-SALDOS-INICIALES")
            self._responder_json(500, {"error": "Error interno del servidor."})

    def do_DELETE(self) -> None:
        ruta = urlparse(self.path).path.rstrip("/")

        try:
            token_sesion = self._extraer_token_bearer()

            coincidencia_eliminar = re.match(r"^/api/v1/saldos-iniciales/([^/]+)$", ruta)
            if coincidencia_eliminar:
                id_saldo_inicial = coincidencia_eliminar.group(1)
                nit_cabecera = self._extraer_nit_cabecera()
                exigir_contexto_empresa(
                    cliente_http_servicios, token_sesion, nit_cabecera, "empresas"
                )

                servicio_saldos.eliminar_borrador_saldo(id_saldo_inicial, token_sesion)
                self._responder_json(204)
                return

            self._responder_json(404, {"error": f"Endpoint DELETE '{self.path}' no encontrado."})

        except ExcepcionDominio as error_dominio:
            self._responder_json(error_dominio.codigo_http, {"error": error_dominio.mensaje})
        except Exception:
            _LOGGER.exception("Error interno en DELETE MS-SALDOS-INICIALES")
            self._responder_json(500, {"error": "Error interno del servidor."})


if __name__ == "__main__":
    host_servidor = "127.0.0.1"
    puerto_servidor = int(os.getenv("PUERTO_MS_SALDOS", 8002))
    servidor_saldos = ThreadingHTTPServer((host_servidor, puerto_servidor), ControladorHttpSaldosIniciales)
    print(f"Microservicio MS-SALDOS-INICIALES activo en http://{host_servidor}:{puerto_servidor}")
    try:
        servidor_saldos.serve_forever()
    except KeyboardInterrupt:
        print("\nApagando MS-SALDOS-INICIALES de forma segura...")
        servidor_saldos.server_close()