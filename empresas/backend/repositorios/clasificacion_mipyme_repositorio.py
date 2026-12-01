from configuracion import obtener_conexion_base_datos
from modelos import ClasificacionMiPyMEModelo


class ClasificacionMiPyMERepositorio:
    def obtener_id_clasificacion_por_actividad_y_tamano(
        self,
        actividad: str,
        tamano: str
    ) -> str | None:
        consulta_sql = """
            SELECT id_clasificacion
            FROM clasificacion_mipyme
            WHERE LOWER(actividad) = LOWER(%s)
              AND LOWER(tamano) = LOWER(%s)
            LIMIT 1
        """
        conexion = obtener_conexion_base_datos()
        cursor = None
        try:
            cursor = conexion.cursor(dictionary=True)
            cursor.execute(consulta_sql, (actividad.strip(), tamano.strip()))
            fila = cursor.fetchone()
            return str(fila["id_clasificacion"]) if fila else None
        finally:
            if cursor is not None:
                cursor.close()
            conexion.close()

    def listar_todas_clasificaciones(self) -> list[ClasificacionMiPyMEModelo]:
        consulta_sql = """
            SELECT id_clasificacion, actividad, tamano, tipo_mipyme,
                ingreso_min, ingreso_max, fecha_inicializacion, autorizado_por
            FROM clasificacion_mipyme
            ORDER BY CAST(id_clasificacion AS UNSIGNED) ASC
        """
        conexion = obtener_conexion_base_datos()
        cursor = None
        try:
            cursor = conexion.cursor(dictionary=True)
            cursor.execute(consulta_sql)
            filas = cursor.fetchall()
            return [
                ClasificacionMiPyMEModelo(
                    id_clasificacion=fila["id_clasificacion"],
                    actividad=fila["actividad"],
                    tamano=fila["tamano"],
                    tipo_mipyme=fila["tipo_mipyme"],
                    ingreso_minimo=fila["ingreso_min"],
                    ingreso_maximo=fila["ingreso_max"],
                    fecha_inicializacion=fila["fecha_inicializacion"],
                    autorizado_por=fila["autorizado_por"] or "sistema"
                )
                for fila in filas
            ]
        finally:
            if cursor is not None:
                cursor.close()
            conexion.close()

    def obtener_clasificacion_por_id(self, id_clasificacion: str) -> ClasificacionMiPyMEModelo | None:
        consulta_sql = """
            SELECT id_clasificacion, actividad, tamano, tipo_mipyme,
                ingreso_min, ingreso_max, fecha_inicializacion, autorizado_por
            FROM clasificacion_mipyme
            WHERE id_clasificacion = %s
            LIMIT 1
        """
        conexion = obtener_conexion_base_datos()
        cursor = None
        try:
            cursor = conexion.cursor(dictionary=True)
            cursor.execute(consulta_sql, (id_clasificacion.strip(),))
            fila = cursor.fetchone()
            if not fila:
                return None
            return ClasificacionMiPyMEModelo(
                id_clasificacion=fila["id_clasificacion"],
                actividad=fila["actividad"],
                tamano=fila["tamano"],
                tipo_mipyme=fila["tipo_mipyme"],
                ingreso_minimo=fila["ingreso_min"],
                ingreso_maximo=fila["ingreso_max"],
                fecha_inicializacion=fila["fecha_inicializacion"],
                autorizado_por=fila["autorizado_por"] or "sistema"
            )
        finally:
            if cursor is not None:
                cursor.close()
            conexion.close()