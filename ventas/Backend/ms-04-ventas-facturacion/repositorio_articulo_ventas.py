from contextlib import contextmanager
from contextvars import ContextVar
from decimal import Decimal, ROUND_HALF_UP

from mysql.connector import Error as MySQLError

from conexion_ventas import obtener_conexion
from modelos import (
    ArticuloModelo,
    ESTADOS_ARTICULO_PERMITIDOS,
    ExcepcionDominio,
    TIPOS_ARTICULO_PERMITIDOS,
)


class ArticuloModeloVentas:
    def __init__(self, id_iva: str | None = None, **datos):
        self.id_articulo = datos.get("id_articulo")
        self.nit = ArticuloModelo._validar_texto_obligatorio(
            datos.get("nit", ""), "nit", 11
        )
        if not self.nit.isdigit():
            raise ExcepcionDominio("El NIT debe contener solo dígitos.")

        self.codigo = ArticuloModelo._validar_texto_obligatorio(
            datos.get("codigo", ""), "codigo", 9
        ).upper()
        if len(self.codigo) > 9:
            raise ExcepcionDominio(
                "El campo 'codigo' supera el máximo de 9 caracteres."
            )
        self.nombre = ArticuloModelo._validar_texto_obligatorio(
            datos.get("nombre", ""), "nombre", 346
        )
        self.descripcion = str(datos.get("descripcion") or "").strip()
        self.subcuenta = str(datos.get("subcuenta") or "").strip()
        self.autorizado_por = str(
            datos.get("autorizado_por") or "sistema"
        ).strip()[:346]

        tipo = str(datos.get("tipo") or "").strip()
        if tipo not in TIPOS_ARTICULO_PERMITIDOS:
            raise ExcepcionDominio("El tipo debe ser 'Producto' o 'Servicio'.")
        self.tipo = tipo

        estado = str(datos.get("estado") or "Activo").strip()
        if estado not in ESTADOS_ARTICULO_PERMITIDOS:
            raise ExcepcionDominio("El estado debe ser 'Activo' o 'Inactivo'.")
        self.estado = estado

        if self.subcuenta and (
            len(self.subcuenta) != 6 or not self.subcuenta.isdigit()
        ):
            raise ExcepcionDominio("La subcuenta debe contener exactamente 6 dígitos.")

        self.costo = ArticuloModelo._validar_decimal(
            datos.get("costo", 0),
            "costo",
            Decimal("0"),
            Decimal("99999999.99"),
        )
        self.precio = ArticuloModelo._validar_decimal(
            datos.get("precio", 0),
            "precio",
            Decimal("0"),
            Decimal("9999999999.99"),
        )
        self.aplica_descuento = ArticuloModelo._validar_booleano(
            datos.get("aplica_descuento", False)
        )
        if self.aplica_descuento:
            self.porcentaje_descuento = ArticuloModelo._validar_decimal(
                datos.get("porcentaje_descuento", 0),
                "porcentaje_descuento",
                Decimal("0"),
                Decimal("100"),
            )
        else:
            self.porcentaje_descuento = Decimal("0.00")

        factor = Decimal("1") - (
            self.porcentaje_descuento / Decimal("100")
        )
        self.total = (self.precio * factor).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

        self.id_iva = str(id_iva or "").strip().upper()
        if len(self.id_iva) > 9:
            raise ExcepcionDominio("El código del IVA no puede superar 9 caracteres.")

    def a_diccionario(self) -> dict:
        datos = {
            "id_articulo": self.id_articulo,
            "id": str(self.id_articulo) if self.id_articulo is not None else None,
            "nit": self.nit,
            "codigo": self.codigo,
            "nombre": self.nombre,
            "descripcion": self.descripcion,
            "tipo": self.tipo,
            "subcuenta": self.subcuenta,
            "costo": float(self.costo),
            "precio": float(self.precio),
            "aplica_descuento": self.aplica_descuento,
            "aplicaDescuento": self.aplica_descuento,
            "porcentaje_descuento": float(self.porcentaje_descuento),
            "descuento": float(self.porcentaje_descuento),
            "total": float(self.total),
            "estado": self.estado,
            "autorizado_por": self.autorizado_por,
        }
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

    def crear(
        self, articulo: ArticuloModelo | ArticuloModeloVentas
    ) -> ArticuloModelo | ArticuloModeloVentas:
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
    ) -> list[ArticuloModeloVentas]:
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

    def obtener_por_codigo(
        self, nit: str, codigo: str
    ) -> ArticuloModeloVentas | None:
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

    def actualizar(self, articulo: ArticuloModelo | ArticuloModeloVentas) -> bool:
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

    def _parametros(
        self, articulo: ArticuloModelo | ArticuloModeloVentas
    ) -> tuple:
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
