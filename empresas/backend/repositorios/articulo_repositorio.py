from configuracion import obtener_conexion_base_datos
from modelos import ArticuloModelo


class ArticuloRepositorio:
    def verificar_subcuenta_activa(self, subcuenta: str) -> bool:
        consulta_sql = """
            SELECT 1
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

    def crear(self, articulo: ArticuloModelo) -> ArticuloModelo:
        consulta_sql = """
            INSERT INTO articulos (
                nit, codigo, nombre, descripcion, tipo, subcuenta,
                costo, precio, aplica_descuento, porcentaje_descuento,
                total, estado, autorizado_por
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        parametros = (
            articulo.nit,
            articulo.codigo,
            articulo.nombre,
            articulo.descripcion,
            articulo.tipo,
            articulo.subcuenta or None,
            articulo.costo,
            articulo.precio,
            1 if articulo.aplica_descuento else 0,
            articulo.porcentaje_descuento,
            articulo.total,
            articulo.estado,
            articulo.autorizado_por,
        )
        conexion = obtener_conexion_base_datos()
        cursor = None
        try:
            cursor = conexion.cursor()
            cursor.execute(consulta_sql, parametros)
            articulo.id_articulo = cursor.lastrowid
            conexion.commit()
            return articulo
        except Exception:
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
        condiciones = ["nit = %s"]
        parametros: list[object] = [nit]

        if busqueda:
            condiciones.append("(nombre LIKE %s OR codigo LIKE %s)")
            patron = f"%{busqueda.strip()}%"
            parametros.extend((patron, patron))

        if tipo and tipo != "Todos":
            condiciones.append("tipo = %s")
            parametros.append(tipo)

        if estado and estado != "Todos":
            condiciones.append("estado = %s")
            parametros.append(estado)

        consulta_sql = f"""
            SELECT id_articulo, nit, codigo, nombre, descripcion, tipo, subcuenta,
                   costo, precio, aplica_descuento, porcentaje_descuento,
                   estado, autorizado_por
            FROM articulos
            WHERE {' AND '.join(condiciones)}
            ORDER BY id_articulo DESC
        """
        conexion = obtener_conexion_base_datos()
        cursor = None
        try:
            cursor = conexion.cursor(dictionary=True)
            cursor.execute(consulta_sql, tuple(parametros))
            return [self._mapear_fila(fila) for fila in cursor.fetchall()]
        finally:
            if cursor is not None:
                cursor.close()
            conexion.close()

    def obtener_por_codigo(self, nit: str, codigo: str) -> ArticuloModelo | None:
        consulta_sql = """
            SELECT id_articulo, nit, codigo, nombre, descripcion, tipo, subcuenta,
                   costo, precio, aplica_descuento, porcentaje_descuento,
                   estado, autorizado_por
            FROM articulos
            WHERE nit = %s AND codigo = %s
            LIMIT 1
        """
        conexion = obtener_conexion_base_datos()
        cursor = None
        try:
            cursor = conexion.cursor(dictionary=True)
            cursor.execute(consulta_sql, (nit.strip(), codigo.strip().upper()))
            fila = cursor.fetchone()
            return self._mapear_fila(fila) if fila else None
        finally:
            if cursor is not None:
                cursor.close()
            conexion.close()

    def actualizar(self, articulo: ArticuloModelo) -> bool:
        consulta_sql = """
            UPDATE articulos
            SET nombre = %s, descripcion = %s, tipo = %s, subcuenta = %s,
                costo = %s, precio = %s, aplica_descuento = %s,
                porcentaje_descuento = %s, total = %s, estado = %s,
                autorizado_por = %s
            WHERE nit = %s AND codigo = %s
        """
        parametros = (
            articulo.nombre,
            articulo.descripcion,
            articulo.tipo,
            articulo.subcuenta or None,
            articulo.costo,
            articulo.precio,
            1 if articulo.aplica_descuento else 0,
            articulo.porcentaje_descuento,
            articulo.total,
            articulo.estado,
            articulo.autorizado_por,
            articulo.nit,
            articulo.codigo,
        )
        conexion = obtener_conexion_base_datos()
        cursor = None
        try:
            cursor = conexion.cursor()
            cursor.execute(consulta_sql, parametros)
            actualizado = cursor.rowcount > 0
            if not actualizado:
                cursor.execute(
                    "SELECT 1 FROM articulos WHERE nit = %s AND codigo = %s LIMIT 1",
                    (articulo.nit, articulo.codigo),
                )
                actualizado = cursor.fetchone() is not None
            conexion.commit()
            return actualizado
        except Exception:
            conexion.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            conexion.close()

    def eliminar(self, nit: str, codigo: str) -> bool:
        conexion = obtener_conexion_base_datos()
        cursor = None
        try:
            cursor = conexion.cursor()
            cursor.execute(
                "DELETE FROM articulos WHERE nit = %s AND codigo = %s",
                (nit.strip(), codigo.strip().upper()),
            )
            conexion.commit()
            return cursor.rowcount > 0
        except Exception:
            conexion.rollback()
            raise
        finally:
            if cursor is not None:
                cursor.close()
            conexion.close()

    @staticmethod
    def _mapear_fila(fila: dict) -> ArticuloModelo:
        return ArticuloModelo(
            id_articulo=int(fila["id_articulo"]),
            nit=fila["nit"],
            codigo=fila["codigo"],
            nombre=fila["nombre"],
            descripcion=fila["descripcion"] or "",
            tipo=fila["tipo"],
            subcuenta=fila["subcuenta"] or "",
            costo=fila["costo"],
            precio=fila["precio"],
            aplica_descuento=bool(fila["aplica_descuento"]),
            porcentaje_descuento=fila["porcentaje_descuento"],
            estado=fila["estado"],
            autorizado_por=fila["autorizado_por"] or "sistema",
        )
