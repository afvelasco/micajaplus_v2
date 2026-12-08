import os
import re
import json
from urllib.parse import urlparse, parse_qs
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from dotenv import load_dotenv
from configuracion import obtener_conexion_base_datos
from configuracion.logger import obtener_logger
from modelos import ExcepcionAccesoProhibido, ExcepcionDominio
from repositorios import EmpresaRepositorio, ClasificacionMiPyMERepositorio
from seguridad import (
    ClienteHttpServicios,
    exigir_contexto_empresa,
    exigir_rol_contador,
)
from servicios import EmpresaServicio, ClasificacionMiPyMEServicio

load_dotenv()

_LOGGER = obtener_logger("ms_empresas")
MAXIMO_BYTES_PETICION = 8192


def normalizar_ruta_compatible(ruta: str) -> str:
    if ruta == "/api/empresas" or ruta.startswith("/api/empresas/"):
        return "/api/v1" + ruta[len("/api"):]
    return ruta


def _listar_ubicaciones() -> list[dict]:
    conexion = obtener_conexion_base_datos()
    cursor = None
    try:
        cursor = conexion.cursor(dictionary=True)
        cursor.execute(
            "SELECT DISTINCT departamento, ciudad FROM deptos_ciudades ORDER BY departamento, ciudad"
        )
        filas = cursor.fetchall()
        if not filas:
            raise ExcepcionDominio(
                "El catálogo de departamentos y municipios está vacío.",
                codigo_http=503,
            )
        return filas
    finally:
        if cursor is not None:
            cursor.close()
        conexion.close()


repositorio_mipyme = ClasificacionMiPyMERepositorio()
repositorio_empresa = EmpresaRepositorio()
cliente_http = ClienteHttpServicios()

servicio_mipyme = ClasificacionMiPyMEServicio(repositorio_mipyme)
servicio_empresa = EmpresaServicio(repositorio_empresa, repositorio_mipyme, cliente_http)


class ControladorHttpEmpresas(BaseHTTPRequestHandler):
    def log_error(self, format, *args) -> None:
        _LOGGER.error(format, *args)

    def _enviar_cabeceras_cors(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, PATCH, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-Company-NIT")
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
            raise ExcepcionDominio("El cuerpo de la peticion excede el tamano maximo permitido (8 KB).", 413)
        try:
            texto_crudo = self.rfile.read(longitud).decode("utf-8")
            datos = json.loads(texto_crudo)
            if not isinstance(datos, dict):
                raise ExcepcionDominio("El payload JSON debe ser un objeto estructurado.", 400)
            return datos
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ExcepcionDominio("Formato JSON mal formado en el cuerpo de la peticion.", 400)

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

    def _exigir_nit_autorizado(self, nit_solicitado: str) -> str:
        nit_cabecera = self._extraer_nit_cabecera()
        if nit_cabecera and nit_cabecera != nit_solicitado:
            raise ExcepcionAccesoProhibido(
                "El NIT solicitado no coincide con la empresa autorizada."
            )
        return nit_cabecera or nit_solicitado

    def do_OPTIONS(self) -> None:
        self._responder_json(204)

    def do_GET(self) -> None:
        url_analizada = urlparse(self.path)
        ruta = normalizar_ruta_compatible(url_analizada.path.rstrip("/"))
        parametros_query = {
            clave: valores[0]
            for clave, valores in parse_qs(url_analizada.query).items()
        }

        try:
            token_sesion = self._extraer_token_bearer()

            if ruta == "/api/v1/ubicaciones":
                cliente_http.verificar_autorizacion_usuario_agw(token_sesion)
                self._responder_json(200, _listar_ubicaciones())
                return

            if ruta == "/api/v1/codigos-ciiu":
                cliente_http.verificar_autorizacion_usuario_agw(token_sesion)
                resultado = servicio_empresa.listar_catalogo_ciiu()
                self._responder_json(200, resultado)
                return

            if ruta == "/api/v1/permisos/empresas":
                nit = self._extraer_nit_cabecera()
                sesion_usuario = cliente_http.verificar_autorizacion_usuario_agw(
                    token_sesion, nit, modulo="empresas"
                )
                rol = str(
                    sesion_usuario.get("rol_en_empresa")
                    if nit else sesion_usuario.get("rol")
                ).strip().upper()
                puede_administrar = rol == "CONTADOR"
                self._responder_json(200, {
                    "rol": rol,
                    "puede_crear": not nit and puede_administrar,
                    "puede_editar": bool(nit) and puede_administrar,
                    "puede_eliminar": bool(nit) and puede_administrar,
                })
                return

            # GRUPO A: Clasificacion MiPyME
            if ruta == "/api/v1/mipyme":
                cliente_http.verificar_autorizacion_usuario_agw(token_sesion)
                resultado = servicio_mipyme.listar_catalogo_mipyme()
                self._responder_json(200, resultado)
                return

            coincidencia_mipyme = re.match(r"^/api/v1/mipyme/([^/]+)$", ruta)
            if coincidencia_mipyme:
                cliente_http.verificar_autorizacion_usuario_agw(token_sesion)
                id_clasificacion = coincidencia_mipyme.group(1)
                resultado = servicio_mipyme.obtener_detalle_mipyme(id_clasificacion)
                self._responder_json(200, resultado)
                return

            # GRUPO B: Gestion de Empresas
            if ruta == "/api/v1/empresas":
                sesion_usuario = cliente_http.verificar_autorizacion_usuario_agw(token_sesion)
                resultado = servicio_empresa.consultar_empresas(
                    parametros_query,
                    str(sesion_usuario.get("id_usuario", "")),
                )
                self._responder_json(200, resultado)
                return

            coincidencia_dashboard = re.match(r"^/api/v1/empresas/([0-9]+)/dashboard$", ruta)
            if coincidencia_dashboard:
                nit_solicitado = coincidencia_dashboard.group(1)
                nit_cabecera = self._exigir_nit_autorizado(nit_solicitado)
                exigir_contexto_empresa(
                    cliente_http, token_sesion, nit_cabecera, "empresas"
                )
                resultado = servicio_empresa.obtener_dashboard_empresa(nit_solicitado)
                self._responder_json(200, resultado)
                return

            coincidencia_empresa = re.match(r"^/api/v1/empresas/([0-9]+)$", ruta)
            if coincidencia_empresa:
                nit_solicitado = coincidencia_empresa.group(1)
                nit_cabecera = self._exigir_nit_autorizado(nit_solicitado)
                exigir_contexto_empresa(
                    cliente_http, token_sesion, nit_cabecera, "empresas"
                )
                resultado = servicio_empresa.obtener_ficha_empresa(nit_solicitado)
                self._responder_json(200, resultado)
                return

            self._responder_json(404, {"error": f"Endpoint '{self.path}' no encontrado en MODULO_EMPRESAS."})

        except ExcepcionDominio as error_dominio:
            cuerpo_error = {"error": error_dominio.mensaje, "message": error_dominio.mensaje}
            if error_dominio.detalles:
                cuerpo_error["detalles"] = error_dominio.detalles
            self._responder_json(error_dominio.codigo_http, cuerpo_error)
        except Exception:
            _LOGGER.exception("Error interno en GET MODULO_EMPRESAS")
            mensaje = "Error interno del servidor."
            self._responder_json(500, {"error": mensaje, "message": mensaje})

    def do_POST(self) -> None:
        ruta = normalizar_ruta_compatible(urlparse(self.path).path.rstrip("/"))

        try:
            token_sesion = self._extraer_token_bearer()
            cuerpo_datos = self._leer_cuerpo_json()

            if ruta == "/api/v1/mipyme/calcular-clasificacion":
                cliente_http.verificar_autorizacion_usuario_agw(token_sesion)
                resultado = servicio_mipyme.calcular_clasificacion_empresarial(
                    actividad_economica=cuerpo_datos.get("actividad", ""),
                    ingreso_anual=cuerpo_datos.get("ingreso_anual", 0)
                )
                self._responder_json(200, resultado)
                return

            if ruta == "/api/v1/empresas":
                sesion_usuario = cliente_http.verificar_autorizacion_usuario_agw(token_sesion)
                exigir_rol_contador(sesion_usuario)
                empresa_creada = servicio_empresa.registrar_nueva_empresa(
                    datos_peticion=cuerpo_datos,
                    sesion_usuario=sesion_usuario,
                    token_sesion=token_sesion
                )
                self._responder_json(
                    codigo_http=201,
                    datos_respuesta=empresa_creada,
                    cabeceras_adicionales={"Location": f"/api/v1/empresas/{empresa_creada['nit']}"}
                )
                return

            self._responder_json(404, {"error": f"Endpoint POST '{self.path}' no encontrado."})

        except ExcepcionDominio as error_dominio:
            self._responder_json(
                error_dominio.codigo_http,
                {"error": error_dominio.mensaje, "message": error_dominio.mensaje}
            )
        except Exception:
            _LOGGER.exception("Error interno en POST MODULO_EMPRESAS")
            mensaje = "Error interno del servidor."
            self._responder_json(500, {"error": mensaje, "message": mensaje})

    def do_PUT(self) -> None:
        ruta = normalizar_ruta_compatible(urlparse(self.path).path.rstrip("/"))

        try:
            token_sesion = self._extraer_token_bearer()
            cuerpo_datos = self._leer_cuerpo_json()

            coincidencia_empresa = re.match(r"^/api/v1/empresas/([0-9]+)$", ruta)
            if coincidencia_empresa:
                nit_solicitado = coincidencia_empresa.group(1)
                nit_cabecera = self._exigir_nit_autorizado(nit_solicitado)
                sesion_usuario = exigir_contexto_empresa(
                    cliente_http, token_sesion, nit_cabecera, "empresas"
                )
                exigir_rol_contador(sesion_usuario, por_empresa=True)
                empresa_actualizada = servicio_empresa.actualizar_informacion_empresa(
                    nit=nit_solicitado,
                    datos_actualizacion=cuerpo_datos,
                    sesion_usuario=sesion_usuario
                )
                self._responder_json(200, empresa_actualizada)
                return

            self._responder_json(404, {"error": f"Endpoint PUT '{self.path}' no encontrado."})

        except ExcepcionDominio as error_dominio:
            self._responder_json(error_dominio.codigo_http, {"error": error_dominio.mensaje})
        except Exception:
            _LOGGER.exception("Error interno en PUT MODULO_EMPRESAS")
            self._responder_json(500, {"error": "Error interno del servidor."})

    def do_PATCH(self) -> None:
        ruta = normalizar_ruta_compatible(urlparse(self.path).path.rstrip("/"))

        try:
            token_sesion = self._extraer_token_bearer()
            cuerpo_datos = self._leer_cuerpo_json()

            coincidencia_estado = re.match(r"^/api/v1/empresas/([0-9]+)/estado$", ruta)
            if coincidencia_estado:
                nit_solicitado = coincidencia_estado.group(1)
                nit_cabecera = self._exigir_nit_autorizado(nit_solicitado)
                sesion_usuario = exigir_contexto_empresa(
                    cliente_http, token_sesion, nit_cabecera, "empresas"
                )
                exigir_rol_contador(sesion_usuario, por_empresa=True)
                resultado = servicio_empresa.cambiar_estado_operativo_empresa(
                    nit=nit_solicitado,
                    datos_estado=cuerpo_datos,
                    sesion_usuario=sesion_usuario
                )
                self._responder_json(200, resultado)
                return

            coincidencia_bloqueo = re.match(r"^/api/v1/empresas/([0-9]+)/bloqueo-apertura$", ruta)
            if coincidencia_bloqueo:
                nit_solicitado = coincidencia_bloqueo.group(1)
                nit_cabecera = self._exigir_nit_autorizado(nit_solicitado)
                sesion_usuario = exigir_contexto_empresa(
                    cliente_http, token_sesion, nit_cabecera, "empresas"
                )
                exigir_rol_contador(sesion_usuario, por_empresa=True)
                resultado = servicio_empresa.ejecutar_bloqueo_apertura(
                    nit=nit_solicitado,
                    sesion_usuario=sesion_usuario
                )
                self._responder_json(200, resultado)
                return

            self._responder_json(404, {"error": f"Endpoint PATCH '{self.path}' no encontrado."})

        except ExcepcionDominio as error_dominio:
            self._responder_json(error_dominio.codigo_http, {"error": error_dominio.mensaje})
        except Exception:
            _LOGGER.exception("Error interno en PATCH MODULO_EMPRESAS")
            self._responder_json(500, {"error": "Error interno del servidor."})

    def do_DELETE(self) -> None:
        ruta = normalizar_ruta_compatible(urlparse(self.path).path.rstrip("/"))
        coincidencia_empresa = re.fullmatch(r"/api/v1/empresas/([0-9]+)", ruta)
        if not coincidencia_empresa:
            self._responder_json(404, {"error": f"Endpoint DELETE '{self.path}' no encontrado."})
            return

        try:
            token_sesion = self._extraer_token_bearer()
            nit = coincidencia_empresa.group(1)
            nit_autorizado = self._exigir_nit_autorizado(nit)
            sesion_usuario = exigir_contexto_empresa(
                cliente_http,
                token_sesion,
                nit_autorizado,
                "empresas",
            )
            exigir_rol_contador(sesion_usuario, por_empresa=True)
            resultado = servicio_empresa.eliminar_empresa(nit, sesion_usuario)
            self._responder_json(200, resultado)
        except ExcepcionDominio as error_dominio:
            self._responder_json(
                error_dominio.codigo_http,
                {"error": error_dominio.mensaje, "message": error_dominio.mensaje},
            )
        except Exception:
            _LOGGER.exception("Error interno en DELETE MODULO_EMPRESAS")
            mensaje = "Error interno del servidor."
            self._responder_json(500, {"error": mensaje, "message": mensaje})


if __name__ == "__main__":
    host_servidor = "127.0.0.1"
    puerto_servidor = int(os.getenv("PUERTO_MS_EMPRESAS", 3000))
    servidor_empresas = ThreadingHTTPServer((host_servidor, puerto_servidor), ControladorHttpEmpresas)
    print(f"Microservicio MODULO_EMPRESAS activo en http://{host_servidor}:{puerto_servidor}")
    try:
        servidor_empresas.serve_forever()
    except KeyboardInterrupt:
        print("\nApagando de forma segura...")
        servidor_empresas.server_close()