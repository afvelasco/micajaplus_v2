from decimal import Decimal
from configuracion import obtener_conexion_base_datos
from modelos import SaldoInicialModelo, DetalleSaldoInicialModelo


class SaldoInicialRepositorio:
    def verificar_existencia_subcuenta_puc(self, subcuenta: str) -> bool:
        consulta_sql = """
            SELECT subcuenta
            FROM puc
            WHERE subcuenta = %s AND estado = 'ACTIVO'
            LIMIT 1
        """
        conexion = obtener_conexion_base_datos()
        cursor = None
        try:
            cursor = conexion.cursor()
            cursor.execute(consulta_sql, (subcuenta.strip(),))
            return cursor.fetchone() is not None
        finally:
            if cursor is not None:
                cursor.close()
            conexion.close()

    def verificar_existencia_saldo_activo_por_nit(self, nit: str) -> bool:
        consulta_sql = """
            SELECT 1
            FROM saldos_iniciales
            WHERE nit = %s AND estado = 'ACTIVO'
            LIMIT 1
        """
        conexion = obtener_conexion_base_datos()
        cursor = None
        try:
            cursor = conexion.cursor()
            cursor.execute(consulta_sql, (nit.strip(),))
            return cursor.fetchone() is not None
        finally:
            if cursor is not None:
                cursor.close()
            conexion.close()

    def crear_saldo_inicial_atomico(self, saldo_inicial: SaldoInicialModelo) -> bool:
        consulta_cabecera = """
            INSERT INTO saldos_iniciales (
                id_saldo_inicial, nit, fecha_apertura,
                total_debitos, total_creditos, estado
            ) VALUES (%s, %s, %s, %s, %s, %s)
        """
        consulta_detalle = """
            INSERT INTO detalles_saldos_iniciales (
                id_detalle, id_saldo_inicial, subcuenta, debito, credito
            ) VALUES (%s, %s, %s, %s, %s)
        """

        conexion = obtener_conexion_base_datos()
        cursor = None
        try:
            conexion.start_transaction()
            cursor = conexion.cursor()

            cursor.execute(
                consulta_cabecera,
                (
                    saldo_inicial.id_saldo_inicial,
                    saldo_inicial.nit,
                    saldo_inicial.fecha_apertura,
                    saldo_inicial.calcular_total_debitos(),
                    saldo_inicial.calcular_total_creditos(),
                    saldo_inicial.estado
                )
            )

            for detalle in saldo_inicial.detalles:
                cursor.execute(
                    consulta_detalle,
                    (
                        detalle.id_detalle,
                        detalle.id_saldo_inicial,
                        detalle.subcuenta,
                        detalle.debito,
                        detalle.credito
                    )
                )

            conexion.commit()
            return True
        except Exception:
            conexion.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            conexion.close()

    def obtener_saldo_inicial_por_nit(self, nit: str) -> SaldoInicialModelo | None:
        consulta_cabecera = """
            SELECT id_saldo_inicial, nit, fecha_apertura, estado
            FROM saldos_iniciales
            WHERE nit = %s AND estado = 'ACTIVO'
            LIMIT 1
        """
        consulta_detalles = """
            SELECT id_detalle, id_saldo_inicial, subcuenta, debito, credito
            FROM detalles_saldos_iniciales
            WHERE id_saldo_inicial = %s
            ORDER BY id_detalle ASC
        """
        conexion = obtener_conexion_base_datos()
        cursor = None
        try:
            cursor = conexion.cursor(dictionary=True)
            cursor.execute(consulta_cabecera, (nit.strip(),))
            cabecera = cursor.fetchone()
            if not cabecera:
                return None

            cursor.execute(consulta_detalles, (cabecera["id_saldo_inicial"],))
            filas_detalles = cursor.fetchall()

            detalles_modelo = [
                DetalleSaldoInicialModelo(
                    id_detalle=fila["id_detalle"],
                    id_saldo_inicial=fila["id_saldo_inicial"],
                    subcuenta=fila["subcuenta"],
                    debito=fila["debito"],
                    credito=fila["credito"]
                )
                for fila in filas_detalles
            ]

            return SaldoInicialModelo(
                id_saldo_inicial=cabecera["id_saldo_inicial"],
                nit=cabecera["nit"],
                fecha_apertura=str(cabecera["fecha_apertura"]),
                detalles=detalles_modelo,
                estado=cabecera["estado"]
            )
        finally:
            if cursor is not None:
                cursor.close()
            conexion.close()

    def obtener_saldo_inicial_por_id(self, id_saldo_inicial: str) -> SaldoInicialModelo | None:
        consulta_cabecera = """
            SELECT id_saldo_inicial, nit, fecha_apertura, estado
            FROM saldos_iniciales
            WHERE id_saldo_inicial = %s
            LIMIT 1
        """
        consulta_detalles = """
            SELECT id_detalle, id_saldo_inicial, subcuenta, debito, credito
            FROM detalles_saldos_iniciales
            WHERE id_saldo_inicial = %s
            ORDER BY id_detalle ASC
        """
        conexion = obtener_conexion_base_datos()
        cursor = None
        try:
            cursor = conexion.cursor(dictionary=True)
            cursor.execute(consulta_cabecera, (id_saldo_inicial.strip(),))
            cabecera = cursor.fetchone()
            if not cabecera:
                return None

            cursor.execute(consulta_detalles, (cabecera["id_saldo_inicial"],))
            filas_detalles = cursor.fetchall()

            detalles_modelo = [
                DetalleSaldoInicialModelo(
                    id_detalle=fila["id_detalle"],
                    id_saldo_inicial=fila["id_saldo_inicial"],
                    subcuenta=fila["subcuenta"],
                    debito=fila["debito"],
                    credito=fila["credito"]
                )
                for fila in filas_detalles
            ]

            return SaldoInicialModelo(
                id_saldo_inicial=cabecera["id_saldo_inicial"],
                nit=cabecera["nit"],
                fecha_apertura=str(cabecera["fecha_apertura"]),
                detalles=detalles_modelo,
                estado=cabecera["estado"]
            )
        finally:
            if cursor is not None:
                cursor.close()
            conexion.close()

    def reemplazar_detalles_saldo_inicial(self, saldo_inicial: SaldoInicialModelo) -> bool:
        conexion = obtener_conexion_base_datos()
        cursor = None
        try:
            conexion.start_transaction()
            cursor = conexion.cursor()

            cursor.execute(
                "DELETE FROM detalles_saldos_iniciales WHERE id_saldo_inicial = %s",
                (saldo_inicial.id_saldo_inicial,)
            )

            consulta_detalle = """
                INSERT INTO detalles_saldos_iniciales (
                    id_detalle, id_saldo_inicial, subcuenta, debito, credito
                ) VALUES (%s, %s, %s, %s, %s)
            """
            for detalle in saldo_inicial.detalles:
                cursor.execute(
                    consulta_detalle,
                    (
                        detalle.id_detalle,
                        detalle.id_saldo_inicial,
                        detalle.subcuenta,
                        detalle.debito,
                        detalle.credito
                    )
                )

            cursor.execute(
                """
                UPDATE saldos_iniciales
                SET fecha_apertura = %s,
                    total_debitos = %s,
                    total_creditos = %s
                WHERE id_saldo_inicial = %s
                """,
                (
                    saldo_inicial.fecha_apertura,
                    saldo_inicial.calcular_total_debitos(),
                    saldo_inicial.calcular_total_creditos(),
                    saldo_inicial.id_saldo_inicial
                )
            )

            conexion.commit()
            return True
        except Exception:
            conexion.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            conexion.close()

    def consolidar_totales_saldo_inicial(
        self,
        id_saldo_inicial: str,
        total_debitos: Decimal,
        total_creditos: Decimal
    ) -> bool:
        consulta_sql = """
            UPDATE saldos_iniciales
            SET total_debitos = %s,
                total_creditos = %s
            WHERE id_saldo_inicial = %s
        """
        conexion = obtener_conexion_base_datos()
        cursor = None
        try:
            conexion.start_transaction()
            cursor = conexion.cursor()
            id_normalizado = id_saldo_inicial.strip()
            cursor.execute(
                "SELECT id_saldo_inicial FROM saldos_iniciales WHERE id_saldo_inicial = %s FOR UPDATE",
                (id_normalizado,)
            )
            if cursor.fetchone() is None:
                conexion.rollback()
                return False

            cursor.execute(consulta_sql, (total_debitos, total_creditos, id_normalizado))
            conexion.commit()
            return True
        except Exception:
            conexion.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            conexion.close()

    def eliminar_saldo_inicial_borrador(self, id_saldo_inicial: str) -> bool:
        conexion = obtener_conexion_base_datos()
        cursor = None
        try:
            conexion.start_transaction()
            cursor = conexion.cursor()
            cursor.execute(
                "DELETE FROM detalles_saldos_iniciales WHERE id_saldo_inicial = %s",
                (id_saldo_inicial.strip(),)
            )
            cursor.execute(
                "DELETE FROM saldos_iniciales WHERE id_saldo_inicial = %s",
                (id_saldo_inicial.strip(),)
            )
            eliminado = cursor.rowcount > 0
            conexion.commit()
            return eliminado
        except Exception:
            conexion.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            conexion.close()