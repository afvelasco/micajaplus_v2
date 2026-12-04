import re
from seguridad import ClienteHttpServicios, exigir_contexto_empresa
from servicios import SaldoInicialServicio


class SaldoInicialRutas:
    """
    Gestiona el enrutamiento HTTP para el balance de apertura y partida doble
    dentro del microservicio MS-SALDOS-INICIALES.
    """

    def __init__(
        self,
        servicio_saldos: SaldoInicialServicio,
        cliente_http_servicios: ClienteHttpServicios,
    ):
        self._servicio_saldos = servicio_saldos
        self._cliente_http_servicios = cliente_http_servicios

    def resolver_peticion(
        self,
        metodo_http: str,
        ruta: str,
        token_sesion: str,
        nit_cabecera: str = "",
        cuerpo_datos: dict | None = None,
    ) -> tuple[int, dict | list | None, dict | None] | None:
        datos_entrada = cuerpo_datos or {}

        # GET /api/v1/saldos-iniciales/empresa/{nit}
        coincidencia_empresa = re.match(
            r"^/api/v1/saldos-iniciales/empresa/([0-9]+)$", ruta
        )
        if metodo_http == "GET" and coincidencia_empresa:
            nit_solicitado = coincidencia_empresa.group(1)
            nit_validacion = nit_cabecera or nit_solicitado
            exigir_contexto_empresa(
                self._cliente_http_servicios,
                token_sesion,
                nit_validacion,
                "empresas",
            )
            resultado = self._servicio_saldos.consultar_saldo_por_empresa(nit_solicitado)
            return 200, resultado, None

        # POST /api/v1/saldos-iniciales -> Registrar borrador de saldo inicial
        if metodo_http == "POST" and ruta == "/api/v1/saldos-iniciales":
            nit_objetivo = str(datos_entrada.get("nit", "")).strip()
            nit_validacion = nit_cabecera or nit_objetivo
            exigir_contexto_empresa(
                self._cliente_http_servicios,
                token_sesion,
                nit_validacion,
                "empresas",
            )
            saldo_creado = self._servicio_saldos.registrar_saldo_inicial(
                datos_peticion=datos_entrada,
                token_sesion=token_sesion,
            )
            cabeceras = {
                "Location": f"/api/v1/saldos-iniciales/empresa/{saldo_creado['nit']}"
            }
            return 201, saldo_creado, cabeceras

        # POST /api/v1/saldos-iniciales/{id_saldo_inicial}/consolidar
        coincidencia_consolidar = re.match(
            r"^/api/v1/saldos-iniciales/([^/]+)/consolidar$", ruta
        )
        if metodo_http == "POST" and coincidencia_consolidar:
            id_saldo_inicial = coincidencia_consolidar.group(1)
            exigir_contexto_empresa(
                self._cliente_http_servicios,
                token_sesion,
                nit_cabecera,
                "empresas",
            )
            resultado = self._servicio_saldos.consolidar_balance_apertura(
                id_saldo_inicial=id_saldo_inicial,
                token_sesion=token_sesion,
            )
            return 200, resultado, None

        # PUT /api/v1/saldos-iniciales/{id_saldo_inicial} -> Editar borrador
        coincidencia_id = re.match(r"^/api/v1/saldos-iniciales/([^/]+)$", ruta)
        if metodo_http == "PUT" and coincidencia_id:
            id_saldo_inicial = coincidencia_id.group(1)
            exigir_contexto_empresa(
                self._cliente_http_servicios,
                token_sesion,
                nit_cabecera,
                "empresas",
            )
            resultado = self._servicio_saldos.actualizar_borrador_saldo(
                id_saldo_inicial=id_saldo_inicial,
                datos_peticion=datos_entrada,
                token_sesion=token_sesion,
            )
            return 200, resultado, None

        # DELETE /api/v1/saldos-iniciales/{id_saldo_inicial} -> Eliminar borrador
        if metodo_http == "DELETE" and coincidencia_id:
            id_saldo_inicial = coincidencia_id.group(1)
            exigir_contexto_empresa(
                self._cliente_http_servicios,
                token_sesion,
                nit_cabecera,
                "empresas",
            )
            self._servicio_saldos.eliminar_borrador_saldo(
                id_saldo_inicial=id_saldo_inicial,
                token_sesion=token_sesion,
            )
            return 204, None, None

        return None