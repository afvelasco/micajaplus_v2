import re
import secrets
from mysql.connector import Error as MySQLError
from modelos import (
    EmpresaModelo,
    ExcepcionDominio,
    ExcepcionNoEncontrado,
    ExcepcionConflicto,
    ExcepcionEntidadNoProcesable
)
from repositorios import EmpresaRepositorio, ClasificacionMiPyMERepositorio
from seguridad import ClienteHttpServicios


class EmpresaServicio:
    def __init__(
        self,
        repositorio_empresa: EmpresaRepositorio,
        repositorio_mipyme: ClasificacionMiPyMERepositorio,
        cliente_http: ClienteHttpServicios
    ):
        self._repositorio_empresa = repositorio_empresa
        self._repositorio_mipyme = repositorio_mipyme
        self._cliente_http = cliente_http

    def listar_catalogo_ciiu(self) -> list[dict]:
        filas = self._repositorio_empresa.listar_codigos_ciiu()
        if not filas:
            raise ExcepcionDominio("El catálogo CIIU está vacío.", codigo_http=503)
        return [
            {
                "codigo": str(fila["codigo_actividad_economica"]),
                "desc": str(fila["descripcion"]),
            }
            for fila in filas
        ]

    @staticmethod
    def _normalizar_codigo_ciiu(valor: object) -> str:
        texto = str(valor or "").strip()
        coincidencia = re.match(r"^([0-9]{1,10})\s*-", texto)
        return coincidencia.group(1) if coincidencia else texto

    def _validar_codigo_ciiu(self, valor: object) -> str | None:
        codigo = self._normalizar_codigo_ciiu(valor)
        if not codigo:
            return None
        if not self._repositorio_empresa.existe_codigo_ciiu_activo(codigo):
            raise ExcepcionEntidadNoProcesable(
                f"El código CIIU '{codigo}' no está activo en el catálogo."
            )
        return codigo

    @staticmethod
    def calcular_digito_verificacion_dian(nit: str) -> int:
        nit_numerico = "".join(filter(str.isdigit, str(nit)))
        if not nit_numerico or len(nit_numerico) > 15:
            raise ValueError("El NIT debe contener entre 1 y 15 digitos numericos.")

        factores_primos = [71, 67, 59, 53, 47, 43, 41, 37, 29, 23, 19, 17, 13, 7, 3]
        longitud_nit = len(nit_numerico)
        factores_aplicables = factores_primos[-longitud_nit:]

        acumulador_ponderado = sum(
            int(digito) * factor
            for digito, factor in zip(nit_numerico, factores_aplicables)
        )
        residuo = acumulador_ponderado % 11
        if residuo in (0, 1):
            return residuo
        return 11 - residuo

    def registrar_nueva_empresa(self, datos_peticion: dict, sesion_usuario: dict, token_sesion: str) -> dict:
        if not isinstance(datos_peticion, dict):
            raise ExcepcionDominio("El cuerpo de la peticion debe ser un objeto JSON valido.")

        modo_inicializacion = str(datos_peticion.get("modo_inicializacion") or "").strip().upper()
        hay_datos_saldo = any(
            datos_peticion.get(campo) not in (None, "")
            for campo in ("total_debitos", "total_creditos", "imagen_balance_general")
        )
        if modo_inicializacion == "CON_SALDOS" or hay_datos_saldo:
            raise ExcepcionEntidadNoProcesable(
                "El alta con saldos históricos requiere detalles por subcuenta PUC. "
                "El formulario actual solo envía totales o una imagen y esos datos no se pueden guardar de forma contable."
            )

        # Compatibilidad con nombres del formulario index.html o nombres directos de BD
        nit = str(
            datos_peticion.get("nit")
            or datos_peticion.get("numero_identificacion")
            or datos_peticion.get("numero-identificacion")
            or ""
        ).strip()
        if re.fullmatch(r"[0-9]{8,9}", nit) is None or nit in ("00000000", "000000000"):
            raise ExcepcionDominio("El NIT debe tener 8 o 9 dígitos y no puede contener solo ceros.")

        dv_recibido_crudo = datos_peticion.get(
            "digito_verificacion",
            datos_peticion.get("dv", datos_peticion.get("digito-verificacion"))
        )

        if dv_recibido_crudo is None or str(dv_recibido_crudo).strip() == "":
            raise ExcepcionDominio("El digito de verificacion es obligatorio.")
        if re.fullmatch(r"[0-9]", str(dv_recibido_crudo).strip()) is None:
            raise ExcepcionDominio("El dígito de verificación debe estar entre 0 y 9.")

        try:
            digito_verificacion = int(dv_recibido_crudo)
            dv_esperado = self.calcular_digito_verificacion_dian(nit)
        except ValueError as error_validacion:
            raise ExcepcionDominio(str(error_validacion))

        if digito_verificacion != dv_esperado:
            raise ExcepcionDominio(
                f"Digito de verificacion incorrecto para el NIT {nit}. Valor esperado segun algoritmo DIAN: {dv_esperado}."
            )

        if self._repositorio_empresa.obtener_empresa_por_nit(nit) is not None:
            raise ExcepcionConflicto(f"Ya existe una empresa registrada con el NIT {nit}.")

        id_clasificacion = datos_peticion.get("id_clasificacion")
        actividad_mipyme = datos_peticion.get("sector_economico_mipyme")
        tamano_mipyme = datos_peticion.get("clasificacion_mipyme")
        if not id_clasificacion and actividad_mipyme and tamano_mipyme:
            id_clasificacion = self._repositorio_mipyme.obtener_id_clasificacion_por_actividad_y_tamano(
                str(actividad_mipyme),
                str(tamano_mipyme)
            )
            if id_clasificacion is None:
                raise ExcepcionDominio(
                    "La clasificación MiPyME indicada no existe para el sector y tamaño seleccionados."
                )

        if id_clasificacion:
            if self._repositorio_mipyme.obtener_clasificacion_por_id(str(id_clasificacion)) is None:
                raise ExcepcionDominio(f"La clasificacion MiPyME '{id_clasificacion}' no existe.")

        try:
            nueva_empresa = EmpresaModelo(
                nit=nit,
                digito_verificacion=digito_verificacion,
                nombre_comercial=datos_peticion.get("nombre_comercial") or datos_peticion.get("nombre-comercial") or datos_peticion.get("razon_social") or datos_peticion.get("razon-social") or "",
                razon_social=datos_peticion.get("razon_social") or datos_peticion.get("razon-social") or "",
                codigo_actividad_economica=self._validar_codigo_ciiu(
                    datos_peticion.get("codigo_actividad_economica")
                    or datos_peticion.get("actividad-economica")
                ),
                pais=datos_peticion.get("pais") or "Colombia",
                departamento=datos_peticion.get("departamento") or "No especificado",
                ciudad=datos_peticion.get("ciudad"),
                direccion=datos_peticion.get("direccion") or "",
                telefono=datos_peticion.get("telefono") or "",
                email=(
                    datos_peticion.get("email")
                    or datos_peticion.get("correo_electronico")
                    or datos_peticion.get("correo-principal")
                ),
                regimen_fiscal_tributario=(
                    datos_peticion.get("regimen_fiscal_tributario")
                    or datos_peticion.get("regimen_fiscal")
                    or datos_peticion.get("regimen-fiscal")
                    or "ORDINARIO"
                ),
                fecha_inicio_fiscal=datos_peticion.get("fecha_inicio_fiscal") or datos_peticion.get("fecha-saldos"),
                modo_inicializacion=datos_peticion.get("modo_inicializacion") or "EN_BLANCO",
                apertura_bloqueada=False,
                id_clasificacion=str(id_clasificacion) if id_clasificacion else None,
                estado="ACTIVO",
                autorizado_por=sesion_usuario.get("autorizado_por", "sistema"),
                representante_legal=(
                    datos_peticion.get("representante_legal")
                    or datos_peticion.get("nombre_representante")
                    or datos_peticion.get("nombre-representante")
                    or ""
                ),
                numero_identificacion_representante=(
                    datos_peticion.get("numero_identificacion_representante")
                    or datos_peticion.get("documento_representante")
                    or datos_peticion.get("documento-representante")
                    or ""
                )
            )

            self._repositorio_empresa.crear_empresa(nueva_empresa)

            # Vinculacion automatica del usuario creador en MS-Usuarios (usuarios_empresas)
            id_vinculo_generado = f"UE{secrets.randbelow(9_000_000) + 1_000_000}"
            resultado_vinculo = self._cliente_http.vincular_usuario_creador_en_agw(
                token_sesion=token_sesion,
                id_usuario_empresa=id_vinculo_generado,
                id_usuario=sesion_usuario["id_usuario"],
                nit=nueva_empresa.nit,
                rol=sesion_usuario["rol"]
            )

            respuesta_empresa = nueva_empresa.convertir_a_diccionario()
            respuesta_empresa["vinculacion_usuario"] = resultado_vinculo
            return respuesta_empresa

        except ValueError as error_modelo:
            raise ExcepcionDominio(str(error_modelo))
        except MySQLError as error_bd:
            raise ExcepcionDominio(f"Error de persistencia en base de datos: {error_bd.msg}", codigo_http=500)

    def consultar_empresas(self, parametros_consulta: dict, id_usuario: str) -> dict:
        id_usuario = str(id_usuario or "").strip()
        if not id_usuario:
            raise ExcepcionDominio(
                "No fue posible identificar al usuario autenticado.",
                codigo_http=401,
            )
        estado = parametros_consulta.get("estado")
        regimen = parametros_consulta.get("regimen_fiscal_tributario")
        ciudad = parametros_consulta.get("ciudad")
        busqueda = parametros_consulta.get("q")

        try:
            pagina = max(1, int(parametros_consulta.get("page", 1)))
            limite = min(100, max(1, int(parametros_consulta.get("limit", 10))))
        except ValueError:
            raise ExcepcionDominio("Los parametros de paginacion 'page' y 'limit' deben ser enteros.")

        desplazamiento = (pagina - 1) * limite
        total, lista_empresas = self._repositorio_empresa.listar_empresas_filtradas(
            id_usuario=id_usuario,
            estado=estado,
            regimen_fiscal=regimen,
            ciudad=ciudad,
            termino_busqueda=busqueda,
            limite=limite,
            desplazamiento=desplazamiento
        )

        return {
            "total": total,
            "page": pagina,
            "limit": limite,
            "data": [empresa.convertir_a_diccionario() for empresa in lista_empresas]
        }

    def eliminar_empresa(self, nit: str, sesion_usuario: dict) -> dict:
        empresa = self._repositorio_empresa.obtener_empresa_por_nit(nit)
        if not empresa:
            raise ExcepcionNoEncontrado(f"No se encontro ninguna empresa con el NIT {nit}.")
        if empresa.estado == "INACTIVO":
            raise ExcepcionNoEncontrado(f"La empresa con NIT {nit} ya esta inactiva.")

        autorizado_por = sesion_usuario.get("autorizado_por", "sistema")
        self._repositorio_empresa.cambiar_estado_empresa(nit, "INACTIVO", autorizado_por)
        return {
            "nit": nit,
            "estado": "INACTIVO",
            "mensaje": "Empresa inactivada. Su historial contable se conserva.",
        }

    def obtener_ficha_empresa(self, nit: str) -> dict:
        empresa = self._repositorio_empresa.obtener_empresa_por_nit(nit)
        if not empresa:
            raise ExcepcionNoEncontrado(f"No se encontro ninguna empresa registrada con el NIT {nit}.")
        return empresa.convertir_a_diccionario()

    def obtener_dashboard_empresa(self, nit: str) -> dict:
        empresa = self._repositorio_empresa.obtener_empresa_por_nit(nit)
        if not empresa:
            raise ExcepcionNoEncontrado(f"No se encontro ninguna empresa registrada con el NIT {nit}.")
        metricas = self._repositorio_empresa.obtener_metricas_dashboard_empresa(nit)
        return {
            "empresa": empresa.convertir_a_diccionario(),
            "metricas": metricas
        }

    def actualizar_informacion_empresa(self, nit: str, datos_actualizacion: dict, sesion_usuario: dict) -> dict:
        empresa_actual = self._repositorio_empresa.obtener_empresa_por_nit(nit)
        if not empresa_actual:
            raise ExcepcionNoEncontrado(f"No se encontro ninguna empresa con el NIT {nit}.")

        try:
            if "nombre_comercial" in datos_actualizacion or "nombre-comercial" in datos_actualizacion:
                empresa_actual.nombre_comercial = datos_actualizacion.get("nombre_comercial") or datos_actualizacion.get("nombre-comercial")

            if "razon_social" in datos_actualizacion or "razon-social" in datos_actualizacion:
                empresa_actual.razon_social = datos_actualizacion.get("razon_social") or datos_actualizacion.get("razon-social")

            if "codigo_actividad_economica" in datos_actualizacion or "actividad-economica" in datos_actualizacion:
                empresa_actual.codigo_actividad_economica = self._validar_codigo_ciiu(
                    datos_actualizacion.get("codigo_actividad_economica")
                    or datos_actualizacion.get("actividad-economica")
                )

            if "pais" in datos_actualizacion:
                empresa_actual.pais = datos_actualizacion["pais"]

            if "departamento" in datos_actualizacion:
                empresa_actual.departamento = datos_actualizacion["departamento"]

            if "ciudad" in datos_actualizacion:
                empresa_actual.ciudad = datos_actualizacion["ciudad"]

            if "direccion" in datos_actualizacion:
                empresa_actual.direccion = datos_actualizacion["direccion"]

            if "telefono" in datos_actualizacion:
                empresa_actual.telefono = datos_actualizacion["telefono"]

            if "email" in datos_actualizacion or "correo-principal" in datos_actualizacion:
                empresa_actual.email = datos_actualizacion.get("email") or datos_actualizacion.get("correo-principal")

            if "regimen_fiscal_tributario" in datos_actualizacion or "regimen-fiscal" in datos_actualizacion:
                empresa_actual.regimen_fiscal_tributario = datos_actualizacion.get("regimen_fiscal_tributario") or datos_actualizacion.get("regimen-fiscal")

            if "fecha_inicio_fiscal" in datos_actualizacion or "fecha-saldos" in datos_actualizacion:
                if not empresa_actual.apertura_bloqueada:
                    empresa_actual.fecha_inicio_fiscal = datos_actualizacion.get("fecha_inicio_fiscal") or datos_actualizacion.get("fecha-saldos")

            if "representante_legal" in datos_actualizacion or "nombre-representante" in datos_actualizacion:
                empresa_actual.representante_legal = datos_actualizacion.get("representante_legal") or datos_actualizacion.get("nombre-representante")

            if "numero_identificacion_representante" in datos_actualizacion or "documento-representante" in datos_actualizacion:
                empresa_actual.numero_identificacion_representante = datos_actualizacion.get("numero_identificacion_representante") or datos_actualizacion.get("documento-representante")

            empresa_actual.autorizado_por = sesion_usuario.get("autorizado_por", "sistema")
            self._repositorio_empresa.actualizar_datos_empresa(empresa_actual)
            return empresa_actual.convertir_a_diccionario()

        except ValueError as error_modelo:
            raise ExcepcionDominio(str(error_modelo))

    def cambiar_estado_operativo_empresa(self, nit: str, datos_estado: dict, sesion_usuario: dict) -> dict:
        empresa = self._repositorio_empresa.obtener_empresa_por_nit(nit)
        if not empresa:
            raise ExcepcionNoEncontrado(f"No se encontro ninguna empresa con el NIT {nit}.")

        nuevo_estado = str(datos_estado.get("estado", "")).strip().upper()
        try:
            empresa.estado = nuevo_estado
        except ValueError as error_estado:
            raise ExcepcionEntidadNoProcesable(str(error_estado))

        autorizado_por = sesion_usuario.get("autorizado_por", "sistema")
        self._repositorio_empresa.cambiar_estado_empresa(nit, empresa.estado, autorizado_por)
        return {
            "nit": nit,
            "estado": empresa.estado,
            "motivo": datos_estado.get("motivo", "Actualizacion de estado operativo"),
            "mensaje": f"Estado de la empresa actualizado a {empresa.estado}."
        }

    def ejecutar_bloqueo_apertura(self, nit: str, sesion_usuario: dict) -> dict:
        empresa = self._repositorio_empresa.obtener_empresa_por_nit(nit)
        if not empresa:
            raise ExcepcionNoEncontrado(f"No se encontro ninguna empresa con el NIT {nit}.")

        autorizado_por = sesion_usuario.get("autorizado_por", "sistema")
        self._repositorio_empresa.bloquear_apertura_empresa(nit, autorizado_por)
        return {
            "nit": nit,
            "apertura_bloqueada": 1,
            "mensaje": "Apertura contable bloqueada definitivamente."
        }