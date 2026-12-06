from configuracion import obtener_conexion_base_datos
from modelos import ClasificacionMiPyMEModelo, ExcepcionDominio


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
            SELECT c.id_clasificacion, c.actividad, c.tamano, c.tipo_mipyme,
                v.id_clasificacion AS configuracion_id,
                v.ingreso_min, v.ingreso_max, c.fecha_inicializacion, c.autorizado_por
            FROM clasificacion_mipyme c
            LEFT JOIN clasificacion_mipyme_vigente v ON v.id_clasificacion = c.id_clasificacion
            ORDER BY CAST(c.id_clasificacion AS UNSIGNED) ASC
        """
        conexion = obtener_conexion_base_datos()
        cursor = None
        try:
            cursor = conexion.cursor(dictionary=True)
            cursor.execute(consulta_sql)
            filas = cursor.fetchall()
            if not filas or any(
                fila["configuracion_id"] is None or fila["ingreso_min"] is None
                or (fila["ingreso_max"] is None and fila["tamano"].lower() != "grande")
                for fila in filas
            ):
                raise ExcepcionDominio("Faltan los límites MiPyME o la UVT del año vigente.", codigo_http=503)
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
        return next(
            (clasificacion for clasificacion in self.listar_todas_clasificaciones()
             if clasificacion.id_clasificacion == id_clasificacion.strip()),
            None,
        )