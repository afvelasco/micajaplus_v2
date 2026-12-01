import re
from seguridad import ClienteHttpServicios
from servicios import ClasificacionMiPyMEServicio


class ClasificacionMiPyMERutas:
    """
    Gestiona el enrutamiento HTTP para el catálogo normativo MiPyME
    dentro del microservicio MS-EMPRESAS-MANAGEMENT.
    """

    def __init__(
        self,
        servicio_mipyme: ClasificacionMiPyMEServicio,
        cliente_http_servicios: ClienteHttpServicios,
    ):
        self._servicio_mipyme = servicio_mipyme
        self._cliente_http_servicios = cliente_http_servicios

    def resolver_peticion(
        self,
        metodo_http: str,
        ruta: str,
        token_sesion: str,
        cuerpo_datos: dict | None = None,
    ) -> tuple[int, dict | list | None, dict | None] | None:
        """
        Retorna (codigo_http, datos_respuesta, cabeceras_adicionales) si la ruta coincide,
        o None si no pertenece a este grupo de endpoints.
        """
        datos_entrada = cuerpo_datos or {}

        if metodo_http == "GET" and ruta == "/api/v1/mipyme":
            self._cliente_http_servicios.verificar_autorizacion_usuario_agw(token_sesion)
            catalogo = self._servicio_mipyme.listar_catalogo_mipyme()
            return 200, catalogo, None

        coincidencia_detalle = re.match(r"^/api/v1/mipyme/([^/]+)$", ruta)
        if metodo_http == "GET" and coincidencia_detalle:
            self._cliente_http_servicios.verificar_autorizacion_usuario_agw(token_sesion)
            id_clasificacion = coincidencia_detalle.group(1)
            detalle = self._servicio_mipyme.obtener_detalle_mipyme(id_clasificacion)
            return 200, detalle, None

        if metodo_http == "POST" and ruta == "/api/v1/mipyme/calcular-clasificacion":
            self._cliente_http_servicios.verificar_autorizacion_usuario_agw(token_sesion)
            resultado = self._servicio_mipyme.calcular_clasificacion_empresarial(
                actividad_economica=datos_entrada.get("actividad", ""),
                ingreso_anual=datos_entrada.get("ingreso_anual", 0),
            )
            return 200, resultado, None

        return None