from mysql.connector import Error as MySQLError
from modelos import (
    SaldoInicialModelo,
    DetalleSaldoInicialModelo,
    ExcepcionDominio,
    ExcepcionNoEncontrado,
    ExcepcionConflicto,
    ExcepcionRecursoBloqueado,
    ExcepcionEntidadNoProcesable
)
from repositorios import SaldoInicialRepositorio
from seguridad import ClienteHttpServicios


class SaldoInicialServicio:
    def __init__(
        self,
        repositorio_saldos: SaldoInicialRepositorio,
        cliente_http: ClienteHttpServicios
    ):
        self._repositorio_saldos = repositorio_saldos
        self._cliente_http = cliente_http

    def _construir_detalles_validados(
        self,
        id_saldo_inicial: str,
        lista_detalles_crudos: list[dict]
    ) -> list[DetalleSaldoInicialModelo]:
        if not isinstance(lista_detalles_crudos, list) or not lista_detalles_crudos:
            raise ExcepcionDominio("Debe proporcionar una lista no vacia de detalles contables.")

        detalles_validados = []
        for item in lista_detalles_crudos:
            if not isinstance(item, dict):
                raise ExcepcionDominio("Cada linea de detalle debe ser un objeto JSON valido.")

            detalle = DetalleSaldoInicialModelo(
                id_detalle=item.get("id_detalle", ""),
                id_saldo_inicial=id_saldo_inicial,
                subcuenta=item.get("subcuenta", ""),
                debito=item.get("debito", 0),
                credito=item.get("credito", 0)
            )

            # Validar que la subcuenta exista y este ACTIVA en el catalogo PUC
            if not self._repositorio_saldos.verificar_existencia_subcuenta_puc(detalle.subcuenta):
                raise ExcepcionDominio(
                    f"La subcuenta PUC '{detalle.subcuenta}' no existe o se encuentra INACTIVA."
                )

            detalles_validados.append(detalle)

        return detalles_validados

    def registrar_saldo_inicial(self, datos_peticion: dict, token_sesion: str) -> dict:
        if not isinstance(datos_peticion, dict):
            raise ExcepcionDominio("Cuerpo JSON invalido.")

        id_saldo_inicial = str(datos_peticion.get("id_saldo_inicial", "")).strip()
        nit = str(datos_peticion.get("nit", "")).strip()
        fecha_apertura = str(datos_peticion.get("fecha_apertura", "")).strip()

        # 1. Consultar estado de bloqueo de apertura contable de la empresa 
        datos_empresa = self._cliente_http.consultar_empresa_remota(token_sesion, nit)
        if int(datos_empresa.get("apertura_bloqueada", 0)) == 1:
            raise ExcepcionRecursoBloqueado(
                f"La empresa con NIT {nit} tiene la apertura contable bloqueada. No se permiten nuevos saldos iniciales."
            )

        if self._repositorio_saldos.obtener_saldo_inicial_por_id(id_saldo_inicial) is not None:
            raise ExcepcionConflicto(f"Ya existe un saldo inicial con identificador '{id_saldo_inicial}'.")
        if self._repositorio_saldos.verificar_existencia_saldo_activo_por_nit(nit):
            raise ExcepcionConflicto(f"Ya existe un saldo inicial activo para el NIT '{nit}'.")

        try:
            detalles_modelo = self._construir_detalles_validados(
                id_saldo_inicial,
                datos_peticion.get("detalles", [])
            )
            saldo_modelo = SaldoInicialModelo(
                id_saldo_inicial=id_saldo_inicial,
                nit=nit,
                fecha_apertura=fecha_apertura,
                detalles=detalles_modelo,
                estado="ACTIVO"
            )
            self._repositorio_saldos.crear_saldo_inicial_atomico(saldo_modelo)
            return saldo_modelo.convertir_a_diccionario()

        except ValueError as error_validacion:
            raise ExcepcionDominio(str(error_validacion))
        except MySQLError as error_bd:
            if getattr(error_bd, "errno", None) == 1062:
                raise ExcepcionConflicto(
                    "Ya existe un saldo inicial con ese identificador o con un saldo activo para este NIT."
                ) from error_bd
            raise ExcepcionDominio(f"Error de base de datos al registrar el saldo inicial: {error_bd.msg}", codigo_http=500)

    def consultar_saldo_por_empresa(self, nit: str) -> dict:
        saldo = self._repositorio_saldos.obtener_saldo_inicial_por_nit(nit)
        if not saldo:
            raise ExcepcionNoEncontrado(f"No existen saldos iniciales activos registrados para el NIT {nit}.")
        return saldo.convertir_a_diccionario()

    def actualizar_borrador_saldo(self, id_saldo_inicial: str, datos_peticion: dict, token_sesion: str) -> dict:
        saldo_existente = self._repositorio_saldos.obtener_saldo_inicial_por_id(id_saldo_inicial)
        if not saldo_existente:
            raise ExcepcionNoEncontrado(f"El saldo inicial '{id_saldo_inicial}' no existe.")

        datos_empresa = self._cliente_http.consultar_empresa_remota(token_sesion, saldo_existente.nit)
        if int(datos_empresa.get("apertura_bloqueada", 0)) == 1:
            raise ExcepcionRecursoBloqueado(
                "No es posible modificar el borrador porque la apertura de la empresa ya fue bloqueada."
            )

        try:
            fecha_apertura = str(datos_peticion.get("fecha_apertura", saldo_existente.fecha_apertura)).strip()
            detalles_actualizados = self._construir_detalles_validados(
                id_saldo_inicial,
                datos_peticion.get("detalles", [])
            )
            saldo_actualizado = SaldoInicialModelo(
                id_saldo_inicial=id_saldo_inicial,
                nit=saldo_existente.nit,
                fecha_apertura=fecha_apertura,
                detalles=detalles_actualizados,
                estado=saldo_existente.estado
            )
            self._repositorio_saldos.reemplazar_detalles_saldo_inicial(saldo_actualizado)
            return saldo_actualizado.convertir_a_diccionario()

        except ValueError as error_validacion:
            raise ExcepcionDominio(str(error_validacion))

    def consolidar_balance_apertura(self, id_saldo_inicial: str, token_sesion: str) -> dict:
        saldo = self._repositorio_saldos.obtener_saldo_inicial_por_id(id_saldo_inicial)
        if not saldo:
            raise ExcepcionNoEncontrado(f"El saldo inicial '{id_saldo_inicial}' no existe.")

        datos_empresa = self._cliente_http.consultar_empresa_remota(token_sesion, saldo.nit)
        if int(datos_empresa.get("apertura_bloqueada", 0)) == 1:
            raise ExcepcionRecursoBloqueado("La apertura contable ya fue consolidada y bloqueada previamente.")

        # Regla de Partida Doble: Sumatoria de debitos == Sumatoria de creditos
        if not saldo.verificar_partida_doble():
            total_debitos = float(saldo.calcular_total_debitos())
            total_creditos = float(saldo.calcular_total_creditos())
            diferencia = float(saldo.calcular_diferencia_contable())
            raise ExcepcionEntidadNoProcesable(
                mensaje="Descuadre contable detectado: la suma de debitos no coincide con la suma de creditos.",
                detalles={
                    "total_debitos": total_debitos,
                    "total_creditos": total_creditos,
                    "diferencia_delta": diferencia
                }
            )

        # Asentar totales definitivos en saldos_iniciales
        totales_actualizados = self._repositorio_saldos.consolidar_totales_saldo_inicial(
            id_saldo_inicial=saldo.id_saldo_inicial,
            total_debitos=saldo.calcular_total_debitos(),
            total_creditos=saldo.calcular_total_creditos()
        )
        if not totales_actualizados:
            raise ExcepcionNoEncontrado(
                f"El saldo inicial '{id_saldo_inicial}' ya no existe."
            )

        # Emitir orden HTTP PATCH hacia MS-EMPRESAS-MANAGEMENT para congelar edicion
        respuesta_bloqueo = self._cliente_http.notificar_bloqueo_apertura_empresa(
            token_sesion=token_sesion,
            nit=saldo.nit
        )

        return {
            "id_saldo_inicial": saldo.id_saldo_inicial,
            "nit": saldo.nit,
            "total_debitos": float(saldo.calcular_total_debitos()),
            "total_creditos": float(saldo.calcular_total_creditos()),
            "apertura_bloqueada": respuesta_bloqueo.get("apertura_bloqueada", 1),
            "mensaje": "Balance inicial cuadrado y consolidado con exito."
        }

    def eliminar_borrador_saldo(self, id_saldo_inicial: str, token_sesion: str) -> None:
        saldo = self._repositorio_saldos.obtener_saldo_inicial_por_id(id_saldo_inicial)
        if not saldo:
            raise ExcepcionNoEncontrado(f"El saldo inicial '{id_saldo_inicial}' no existe.")

        datos_empresa = self._cliente_http.consultar_empresa_remota(token_sesion, saldo.nit)
        if int(datos_empresa.get("apertura_bloqueada", 0)) == 1:
            raise ExcepcionRecursoBloqueado(
                "No se puede eliminar un saldo inicial cuya apertura contable ya esta bloqueada."
            )

        self._repositorio_saldos.eliminar_saldo_inicial_borrador(id_saldo_inicial)