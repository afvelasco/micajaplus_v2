from contextlib import contextmanager
from contextvars import ContextVar
from decimal import Decimal

from mysql.connector import Error as MySQLError

from conexion_ventas import obtener_conexion
from modelos import ArticuloModelo, ExcepcionDominio


class ArticuloModeloVentas(ArticuloModelo):
    def __init__(self, id_iva: str | None = None, **datos):
        super().__init__(**datos)
        self.id_iva = str(id_iva or "").strip().upper()

    def a_diccionario(self) -> dict:
        datos = super().a_diccionario()
        datos["id_iva"] = self.id_iva
        return datos


class ArticuloRepositorioVentas:
    def __init__(self):
        self._id_iva_actual = ContextVar(
            "id_iva_articulo_" + str(id(self)),
            default=None,
        )

    @contextmanager
    def usar_iva(self, id_iva: str | None):
        token = self._id_iva_actual.set(id_iva)
        try:
            yield
        finally:
            self._id_iva_actual.reset(token)

    def verificar_subcuenta_activa(self, subcuenta: str) -> bool:
        consulta = """
            SELECT 1
            FROM subcuenta_puc
            WHERE cod_subcuenta = %s AND estado = 'ACTIVO'
            LIMIT 1
        """
        conexion = obtener_conexion()
        cursor = None
        try:
            cursor = conexion.cursor()
            cursor.execute(consulta, (subcuenta.strip(),))
            return cursor.fetchone() is not None
        finally:
            if cursor is not None:
                cursor.close()
            conexion.close()

    def crear(self, articulo: ArticuloModelo) -> ArticuloModelo:
        self._validar_codigo(articulo.codigo)
        id_iva = self._id_iva_actual.get()
        consulta = """
            INSERT INTO venta_producto_servicio (
                codigo_item, nit_empresa, nombre_pro_ser, descripcion_pro_ser,
                tipo, subcuenta, precio_cuanto_costo, aplica_descuento,
                descuento, total, precio_venta, id_iva, estado, autorizado_por
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        conexion = obtener_conexion()
        cursor = None
        try:
            cursor = conexion.cursor()
            self._validar_iva_activo(cursor, id_iva)
            cursor.execute(consulta, self._parametros(articulo))
            conexion.commit()
            return articulo
        except MySQLError:
            conexion.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            conexion.close()

    def listar(
        self,
        nit: str,
        busqueda: str = "",
        tipo: str = "Todos",
        estado: str = "Todos",
    ) -> list[ArticuloModelo]:
        condiciones = ["nit_empresa = %s"]
        parametros: list[object] = [nit.strip()]

        if busqueda.strip():
            condiciones.append(
                "(nombre_pro_ser LIKE %s OR codigo_item LIKE %s)"
            )
            patron = f"%{busqueda.strip()}%"
            parametros.extend((patron, patron))

        if tipo and tipo.strip().upper() != "TODOS":
            condiciones.append("tipo = %s")
            parametros.append(tipo.strip().upper())

        if estado and estado.strip().upper() != "TODOS":
            condiciones.append("estado = %s")
            parametros.append(estado.strip().upper())

        consulta = f"""
            SELECT codigo_item, nit_empresa, nombre_pro_ser, descripcion_pro_ser,
                   tipo, subcuenta, precio_cuanto_costo, aplica_descuento,
                   descuento, precio_venta, id_iva, estado, autorizado_por
            FROM venta_producto_servicio
            WHERE {' AND '.join(condiciones)}
            ORDER BY marca_tiempo DESC, codigo_item ASC
        """
        conexion = obtener_conexion()
        cursor = None
        try:
            cursor = conexion.cursor(dictionary=True)
            cursor.execute(consulta, tuple(parametros))
            return [self._mapear_fila(fila) for fila in cursor.fetchall()]
        finally:
            if cursor is not None:
                cursor.close()
            conexion.close()

    def obtener_por_codigo(self, nit: str, codigo: str) -> ArticuloModelo | None:
        consulta = """
            SELECT codigo_item, nit_empresa, nombre_pro_ser, descripcion_pro_ser,
                   tipo, subcuenta, precio_cuanto_costo, aplica_descuento,
                   descuento, precio_venta, id_iva, estado, autorizado_por
            FROM venta_producto_servicio
            WHERE nit_empresa = %s AND codigo_item = %s
            LIMIT 1
        """
        conexion = obtener_conexion()
        cursor = None
        try:
            cursor = conexion.cursor(dictionary=True)
            cursor.execute(consulta, (nit.strip(), codigo.strip().upper()))
            fila = cursor.fetchone()
            return self._mapear_fila(fila) if fila else None
        finally:
            if cursor is not None:
                cursor.close()
            conexion.close()

    def actualizar(self, articulo: ArticuloModelo) -> bool:
        id_iva = self._id_iva_actual.get()
        consulta = """
            UPDATE venta_producto_servicio
            SET nombre_pro_ser = %s, descripcion_pro_ser = %s, tipo = %s,
                subcuenta = %s, precio_cuanto_costo = %s,
                aplica_descuento = %s, descuento = %s, total = %s,
                precio_venta = %s, id_iva = %s, estado = %s, autorizado_por = %s
            WHERE nit_empresa = %s AND codigo_item = %s
        """
        conexion = obtener_conexion()
        cursor = None
        try:
            cursor = conexion.cursor()
            self._validar_iva_activo(cursor, id_iva)
            cursor.execute(
                consulta,
                self._parametros(articulo)[2:] + (
                    articulo.nit,
                    articulo.codigo,
                ),
            )
            actualizado = cursor.rowcount > 0
            if not actualizado:
                cursor.execute(
                    """
                    SELECT 1 FROM venta_producto_servicio
                    WHERE nit_empresa = %s AND codigo_item = %s
                    LIMIT 1
                    """,
                    (articulo.nit, articulo.codigo),
                )
                actualizado = cursor.fetchone() is not None
            conexion.commit()
            return actualizado
        except MySQLError:
            conexion.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            conexion.close()

    def eliminar(self, nit: str, codigo: str) -> bool:
        conexion = obtener_conexion()
        cursor = None
        try:
            cursor = conexion.cursor()
            cursor.execute(
                """
                DELETE FROM venta_producto_servicio
                WHERE nit_empresa = %s AND codigo_item = %s
                """,
                (nit.strip(), codigo.strip().upper()),
            )
            eliminado = cursor.rowcount > 0
            conexion.commit()
            return eliminado
        except MySQLError:
            conexion.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            conexion.close()

    @staticmethod
    def _validar_codigo(codigo: str) -> None:
        if len(codigo) > 9:
            raise ExcepcionDominio("El código del artículo no puede superar 9 caracteres.")

    @staticmethod
    def _validar_iva_activo(cursor, id_iva: str | None) -> None:
        if not id_iva:
            return
        if len(id_iva) > 9:
            raise ExcepcionDominio("El código del IVA no puede superar 9 caracteres.")
        cursor.execute(
            """
            SELECT id_iva FROM iva
            WHERE id_iva = %s
              AND estado = 'ACTIVO'
              AND fecha_inicio_vigencia <= CURDATE()
              AND (fecha_fin_vigencia IS NULL OR fecha_fin_vigencia >= CURDATE())
            LIMIT 1
            """,
            (id_iva,),
        )
        if not cursor.fetchone():
            raise ExcepcionDominio(
                f"La tarifa de IVA '{id_iva}' no está activa o vigente."
            )

    def _parametros(self, articulo: ArticuloModelo) -> tuple:
        descuento = articulo.porcentaje_descuento / Decimal("100")
        return (
            articulo.codigo,
            articulo.nit,
            articulo.nombre,
            articulo.descripcion or None,
            articulo.tipo.upper(),
            articulo.subcuenta or None,
            articulo.costo,
            1 if articulo.aplica_descuento else 0,
            descuento,
            articulo.total,
            articulo.precio,
            self._id_iva_actual.get(),
            articulo.estado.upper(),
            articulo.autorizado_por,
        )

    @staticmethod
    def _mapear_fila(fila: dict) -> ArticuloModeloVentas:
        porcentaje_descuento = Decimal(str(fila.get("descuento") or "0")) * 100
        return ArticuloModeloVentas(
            id_iva=fila.get("id_iva"),
            nit=fila["nit_empresa"],
            codigo=fila["codigo_item"],
            nombre=fila["nombre_pro_ser"],
            descripcion=fila.get("descripcion_pro_ser") or "",
            tipo=str(fila["tipo"]).strip().capitalize(),
            subcuenta=fila.get("subcuenta") or "",
            costo=fila["precio_cuanto_costo"],
            precio=fila["precio_venta"],
            aplica_descuento=fila.get("aplica_descuento", False),
            porcentaje_descuento=porcentaje_descuento,
            estado=str(fila["estado"]).strip().capitalize(),
            autorizado_por=fila.get("autorizado_por") or "sistema",
        )
