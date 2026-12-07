from configuracion import obtener_conexion_base_datos
from modelos import EmpresaModelo


class EmpresaRepositorio:
    def listar_codigos_ciiu(self) -> list[dict]:
        consulta_sql = """
            SELECT codigo_actividad_economica, descripcion
            FROM codigo_ciiu
            WHERE estado = 'ACTIVO'
            ORDER BY codigo_actividad_economica ASC
        """
        conexion = obtener_conexion_base_datos()
        cursor = None
        try:
            cursor = conexion.cursor(dictionary=True)
            cursor.execute(consulta_sql)
            return cursor.fetchall()
        finally:
            if cursor is not None:
                cursor.close()
            conexion.close()

    def existe_codigo_ciiu_activo(self, codigo: str) -> bool:
        consulta_sql = """
            SELECT 1
            FROM codigo_ciiu
            WHERE codigo_actividad_economica = %s AND estado = 'ACTIVO'
            LIMIT 1
        """
        conexion = obtener_conexion_base_datos()
        cursor = None
        try:
            cursor = conexion.cursor()
            cursor.execute(consulta_sql, (codigo,))
            return cursor.fetchone() is not None
        finally:
            if cursor is not None:
                cursor.close()
            conexion.close()

    def crear_empresa(self, empresa: EmpresaModelo) -> bool:
        if not isinstance(empresa, EmpresaModelo):
            raise TypeError("Se requiere una instancia valida de EmpresaModelo.")

        consulta_sql = """
            INSERT INTO empresas (
                nit, digito_verificacion, nombre_comercial, razon_social,
                codigo_actividad_economica, pais, departamento, ciudad,
                direccion, telefono, email, regimen_fiscal_tributario,
                fecha_inicio_fiscal, modo_inicializacion, apertura_bloqueada,
                id_clasificacion, estado, autorizado_por, representante_legal,
                numero_identificacion_representante
            ) VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
            )
        """
        parametros = (
            empresa.nit,
            empresa.digito_verificacion,
            empresa.nombre_comercial,
            empresa.razon_social,
            empresa.codigo_actividad_economica,
            empresa.pais,
            empresa.departamento,
            empresa.ciudad,
            empresa.direccion,
            empresa.telefono,
            empresa.email,
            empresa.regimen_fiscal_tributario,
            empresa.fecha_inicio_fiscal,
            empresa.modo_inicializacion,
            1 if empresa.apertura_bloqueada else 0,
            empresa.id_clasificacion,
            empresa.estado,
            empresa.autorizado_por,
            empresa.representante_legal,
            empresa.numero_identificacion_representante
        )

        conexion = obtener_conexion_base_datos()
        cursor = None
        try:
            cursor = conexion.cursor()
            cursor.execute(consulta_sql, parametros)
            conexion.commit()
            return cursor.rowcount == 1
        except Exception:
            conexion.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            conexion.close()

    def obtener_empresa_por_nit(self, nit: str) -> EmpresaModelo | None:
        consulta_sql = """
            SELECT * FROM empresas
            WHERE nit = %s
            LIMIT 1
        """
        conexion = obtener_conexion_base_datos()
        cursor = None
        try:
            cursor = conexion.cursor(dictionary=True)
            cursor.execute(consulta_sql, (nit.strip(),))
            fila = cursor.fetchone()
            if not fila:
                return None
            return self._mapear_fila_a_modelo(fila)
        finally:
            if cursor is not None:
                cursor.close()
            conexion.close()

    def listar_empresas_filtradas(
        self,
        id_usuario: str,
        estado: str | None = None,
        regimen_fiscal: str | None = None,
        ciudad: str | None = None,
        termino_busqueda: str | None = None,
        limite: int = 20,
        desplazamiento: int = 0
    ) -> tuple[int, list[EmpresaModelo]]:
        condiciones = [
            "empresas.estado = 'ACTIVO'",
            """EXISTS (
                SELECT 1
                FROM usuarios_empresas ue
                WHERE ue.nit = empresas.nit
                  AND ue.id_usuario = %s
                  AND ue.estado = 'ACTIVO'
            )""",
        ]
        parametros = [id_usuario]

        if estado:
            condiciones.append("empresas.estado = %s")
            parametros.append(estado.strip().upper())

        if regimen_fiscal:
            condiciones.append("empresas.regimen_fiscal_tributario = %s")
            parametros.append(regimen_fiscal.strip().upper())

        if ciudad:
            condiciones.append("empresas.ciudad LIKE %s")
            parametros.append(f"%{ciudad.strip()}%")

        if termino_busqueda:
            condiciones.append(
                "(empresas.razon_social LIKE %s OR empresas.nombre_comercial LIKE %s "
                "OR empresas.nit LIKE %s)"
            )
            patron_busqueda = f"%{termino_busqueda.strip()}%"
            parametros.extend([patron_busqueda, patron_busqueda, patron_busqueda])

        clausula_where = f"WHERE {' AND '.join(condiciones)}" if condiciones else ""

        consulta_conteo = f"SELECT COUNT(*) AS total FROM empresas {clausula_where}"
        consulta_datos = f"""
            SELECT * FROM empresas
            {clausula_where}
            ORDER BY razon_social ASC
            LIMIT %s OFFSET %s
        """

        conexion = obtener_conexion_base_datos()
        cursor = None
        try:
            cursor = conexion.cursor(dictionary=True)
            cursor.execute(consulta_conteo, tuple(parametros))
            total_registros = int(cursor.fetchone()["total"])

            parametros_paginados = list(parametros) + [limite, desplazamiento]
            cursor.execute(consulta_datos, tuple(parametros_paginados))
            filas = cursor.fetchall()
            empresas = [self._mapear_fila_a_modelo(fila) for fila in filas]
            return total_registros, empresas
        finally:
            if cursor is not None:
                cursor.close()
            conexion.close()

    def actualizar_datos_empresa(self, empresa: EmpresaModelo) -> bool:
        consulta_sql = """
            UPDATE empresas
            SET nombre_comercial = %s,
                razon_social = %s,
                codigo_actividad_economica = %s,
                pais = %s,
                departamento = %s,
                ciudad = %s,
                direccion = %s,
                telefono = %s,
                email = %s,
                regimen_fiscal_tributario = %s,
                fecha_inicio_fiscal = %s,
                id_clasificacion = %s,
                representante_legal = %s,
                numero_identificacion_representante = %s,
                autorizado_por = %s
            WHERE nit = %s
        """
        parametros = (
            empresa.nombre_comercial,
            empresa.razon_social,
            empresa.codigo_actividad_economica,
            empresa.pais,
            empresa.departamento,
            empresa.ciudad,
            empresa.direccion,
            empresa.telefono,
            empresa.email,
            empresa.regimen_fiscal_tributario,
            empresa.fecha_inicio_fiscal,
            empresa.id_clasificacion,
            empresa.representante_legal,
            empresa.numero_identificacion_representante,
            empresa.autorizado_por,
            empresa.nit
        )

        conexion = obtener_conexion_base_datos()
        cursor = None
        try:
            cursor = conexion.cursor()
            cursor.execute(consulta_sql, parametros)
            conexion.commit()
            return cursor.rowcount > 0
        except Exception:
            conexion.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            conexion.close()

    def cambiar_estado_empresa(self, nit: str, nuevo_estado: str, autorizado_por: str) -> bool:
        consulta_sql = """
            UPDATE empresas
            SET estado = %s,
                autorizado_por = %s
            WHERE nit = %s
        """
        conexion = obtener_conexion_base_datos()
        cursor = None
        try:
            cursor = conexion.cursor()
            cursor.execute(consulta_sql, (nuevo_estado, autorizado_por, nit.strip()))
            conexion.commit()
            return cursor.rowcount > 0
        except Exception:
            conexion.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            conexion.close()

    def bloquear_apertura_empresa(self, nit: str, autorizado_por: str) -> bool:
        consulta_sql = """
            UPDATE empresas
            SET apertura_bloqueada = 1,
                autorizado_por = %s
            WHERE nit = %s
        """
        conexion = obtener_conexion_base_datos()
        cursor = None
        try:
            cursor = conexion.cursor()
            cursor.execute(consulta_sql, (autorizado_por, nit.strip()))
            conexion.commit()
            return cursor.rowcount > 0
        except Exception:
            conexion.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            conexion.close()

    def obtener_metricas_dashboard_empresa(self, nit: str) -> dict:
        conexion = obtener_conexion_base_datos()
        cursor = None
        try:
            cursor = conexion.cursor(dictionary=True)

            # 1. Total ingresos del mes actual en ventas
            cursor.execute(
                """
                SELECT COALESCE(SUM(total_venta), 0) AS ingresos_mes
                FROM ventas
                WHERE nit_empresa = %s
                AND MONTH(fecha) = MONTH(CURRENT_DATE())
                AND YEAR(fecha) = YEAR(CURRENT_DATE())
                """,
                (nit,)
            )
            ingresos_mes = float(cursor.fetchone()["ingresos_mes"])

            # 2. Total gastos operativos del mes actual en compras
            cursor.execute(
                """
                SELECT COALESCE(SUM(total_pagado), 0) AS gastos_mes
                FROM compras
                WHERE nit_empresa = %s
                AND MONTH(fecha_emision) = MONTH(CURRENT_DATE())
                AND YEAR(fecha_emision) = YEAR(CURRENT_DATE())
                """,
                (nit,)
            )
            gastos_mes = float(cursor.fetchone()["gastos_mes"])

            # 3. Facturas a credito pendientes
            cursor.execute(
                """
                SELECT COUNT(*) AS facturas_pendientes
                FROM ventas
                WHERE nit_empresa = %s AND forma_pago = 'CREDITO'
                """,
                (nit,)
            )
            facturas_pendientes = int(cursor.fetchone()["facturas_pendientes"])

            # 4. Balance inicial registrado
            cursor.execute(
                """
                SELECT COALESCE(SUM(total_debitos), 0) AS saldo_apertura
                FROM saldos_iniciales
                WHERE nit = %s AND estado = 'ACTIVO'
                """,
                (nit,)
            )
            saldo_apertura = float(cursor.fetchone()["saldo_apertura"])
            balance_estimado = saldo_apertura + ingresos_mes - gastos_mes

            # 5. Ultimos movimientos (Union de ventas y compras recientes)
            cursor.execute(
                """
                (SELECT CONCAT('Factura de Venta #', id_venta) AS descripcion,
                        total_venta AS monto,
                        'INGRESO' AS tipo,
                        marca_tiempo AS fecha_movimiento
            FROM ventas
            WHERE nit_empresa = %s
            ORDER BY marca_tiempo DESC LIMIT 3)
                UNION ALL
                (SELECT CONCAT('Factura de Compra #', id_compra) AS descripcion,
                        total_pagado AS monto,
                        'EGRESO' AS tipo,
                        fecha_registro AS fecha_movimiento
                FROM compras
                WHERE nit_empresa = %s
                ORDER BY fecha_registro DESC LIMIT 3)
                ORDER BY fecha_movimiento DESC
                LIMIT 5
                """,
                (nit, nit)
            )
            movimientos_recientes = cursor.fetchall()

            return {
                "ingresos_mes": ingresos_mes,
                "gastos_mes": gastos_mes,
                "facturas_pendientes": facturas_pendientes,
                "balance_general_estimado": balance_estimado,
                "ultimos_movimientos": [
                    {
                        "descripcion": movimiento["descripcion"],
                        "monto": float(movimiento["monto"]),
                        "tipo": movimiento["tipo"]
                    }
                    for movimiento in movimientos_recientes
                ]
            }
        finally:
            if cursor is not None:
                cursor.close()
            conexion.close()

    @staticmethod
    def _mapear_fila_a_modelo(fila: dict) -> EmpresaModelo:
        return EmpresaModelo(
            nit=str(fila["nit"]),
            digito_verificacion=int(fila["digito_verificacion"]),
            nombre_comercial=str(fila["nombre_comercial"]),
            razon_social=str(fila["razon_social"]),
            codigo_actividad_economica=fila.get("codigo_actividad_economica"),
            pais=str(fila["pais"]),
            departamento=str(fila["departamento"]),
            ciudad=fila.get("ciudad"),
            direccion=str(fila["direccion"]),
            telefono=str(fila["telefono"]),
            email=fila.get("email"),
            regimen_fiscal_tributario=fila.get("regimen_fiscal_tributario") or "ORDINARIO",
            fecha_inicio_fiscal=str(fila["fecha_inicio_fiscal"]) if fila.get("fecha_inicio_fiscal") else None,
            modo_inicializacion=fila.get("modo_inicializacion") or "EN_BLANCO",
            apertura_bloqueada=bool(fila.get("apertura_bloqueada", 0)),
            id_clasificacion=fila.get("id_clasificacion"),
            estado=fila.get("estado") or "ACTIVO",
            autorizado_por=fila.get("autorizado_por") or "sistema",
            representante_legal=str(fila["representante_legal"]),
            numero_identificacion_representante=str(fila["numero_identificacion_representante"])
        )