from datetime import date
import re
from configuracion import obtener_conexion
from modelos import IvaModelo, ESTADOS_IVA

_REGEX_CONSECUTIVO = re.compile(r"^IVA(\d{1,6})$")


def generar_siguiente_id_iva() -> str:
    """Genera consecutivo de 9 caracteres con formato IVA000001."""
    sql = """
        SELECT id_iva
        FROM iva
        WHERE id_iva LIKE 'IVA%'
        ORDER BY id_iva DESC
        LIMIT 100
    """
    conexion = obtener_conexion()
    cursor = None
    try:
        cursor = conexion.cursor()
        cursor.execute(sql)
        maximo = 0
        for (id_actual,) in cursor.fetchall():
            if isinstance(id_actual, str):
                match = _REGEX_CONSECUTIVO.match(id_actual.strip().upper())
                if match:
                    numero = int(match.group(1))
                    if numero > maximo:
                        maximo = numero
        return f"IVA{maximo + 1:06d}"
    finally:
        if cursor is not None:
            cursor.close()
        conexion.close()


def obtener_por_id(id_iva: str) -> dict | None:
    if not isinstance(id_iva, str):
        return None
    id_limpio = id_iva.strip().upper()
    if not (1 <= len(id_limpio) <= 9):
        return None

    sql = """
        SELECT id_iva, nombre, porcentaje, fecha_inicio_vigencia,
               fecha_fin_vigencia, estado, marca_tiempo, autorizado_por
        FROM iva
        WHERE id_iva = %s
        LIMIT 1
    """
    conexion = obtener_conexion()
    cursor = None
    try:
        cursor = conexion.cursor(dictionary=True)
        cursor.execute(sql, (id_limpio,))
        return cursor.fetchone()
    finally:
        if cursor is not None:
            cursor.close()
        conexion.close()


def listar_ivas(
    solo_activos: bool = False,
    solo_vigentes: bool = False,
    estado: str | None = None,
    fecha_referencia: date | None = None
) -> list[dict]:
    condiciones = []
    parametros = []

    if estado and estado.strip().upper() in ESTADOS_IVA:
        condiciones.append("estado = %s")
        parametros.append(estado.strip().upper())
    elif solo_activos:
        condiciones.append("estado = 'ACTIVO'")

    if solo_vigentes:
        if fecha_referencia is not None:
            condiciones.append("fecha_inicio_vigencia <= %s")
            condiciones.append("(fecha_fin_vigencia IS NULL OR fecha_fin_vigencia >= %s)")
            parametros.extend([fecha_referencia, fecha_referencia])
        else:
            condiciones.append("fecha_inicio_vigencia <= CURDATE()")
            condiciones.append("(fecha_fin_vigencia IS NULL OR fecha_fin_vigencia >= CURDATE())")

    clausula_where = f"WHERE {' AND '.join(condiciones)}" if condiciones else ""

    sql = f"""
        SELECT id_iva, nombre, porcentaje, fecha_inicio_vigencia,
               fecha_fin_vigencia, estado, marca_tiempo, autorizado_por
        FROM iva
        {clausula_where}
        ORDER BY FIELD(estado, 'ACTIVO', 'INACTIVO'),
                 fecha_inicio_vigencia DESC,
                 marca_tiempo DESC
    """
    conexion = obtener_conexion()
    cursor = None
    try:
        cursor = conexion.cursor(dictionary=True)
        cursor.execute(sql, tuple(parametros))
        return cursor.fetchall()
    finally:
        if cursor is not None:
            cursor.close()
        conexion.close()


def crear_iva(iva: IvaModelo) -> bool:
    """Inserta un registro inmutable en la tabla global `iva`."""
    if not isinstance(iva, IvaModelo):
        raise TypeError("Se requiere una instancia valida de IvaModelo.")

    sql = """
        INSERT INTO iva (
            id_iva, nombre, porcentaje, fecha_inicio_vigencia,
            fecha_fin_vigencia, estado, autorizado_por
        ) VALUES (%s, %s, %s, %s, %s, %s, %s)
    """
    parametros = (
        iva.id_iva,
        iva.nombre,
        iva.porcentaje,
        iva.fecha_inicio_vigencia,
        iva.fecha_fin_vigencia,
        iva.estado,
        iva.autorizado_por
    )

    conexion = obtener_conexion()
    cursor = None
    try:
        cursor = conexion.cursor()
        cursor.execute(sql, parametros)
        conexion.commit()
        return cursor.rowcount == 1
    except Exception:
        conexion.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        conexion.close()


def cambiar_estado_iva(
    id_iva: str,
    nuevo_estado: str,
    cerrar_vigencia_hoy: bool = False
) -> bool:
    """
    Actualiza unicamente `estado` (y opcionalmente `fecha_fin_vigencia` al desactivar).
    Nunca modifica porcentaje, nombre, fecha_inicio_vigencia ni auditoria de creacion.
    """
    if not (isinstance(id_iva, str) and isinstance(nuevo_estado, str)):
        raise ValueError("Los parametros deben ser texto (str).")

    id_limpio = id_iva.strip().upper()
    estado_limpio = nuevo_estado.strip().upper()

    if not (1 <= len(id_limpio) <= 9):
        raise ValueError("id_iva invalido.")
    if estado_limpio not in ESTADOS_IVA:
        raise ValueError(f"Estado de IVA no permitido: {nuevo_estado}")

    if estado_limpio == "INACTIVO" and cerrar_vigencia_hoy:
        sql = """
            UPDATE iva
            SET estado = %s,
                fecha_fin_vigencia = CASE
                    WHEN fecha_fin_vigencia IS NULL AND CURDATE() >= fecha_inicio_vigencia
                    THEN CURDATE()
                    ELSE fecha_fin_vigencia
                END
            WHERE id_iva = %s
        """
    else:
        sql = """
            UPDATE iva
            SET estado = %s
            WHERE id_iva = %s
        """

    conexion = obtener_conexion()
    cursor = None
    try:
        cursor = conexion.cursor()
        cursor.execute(sql, (estado_limpio, id_limpio))
        conexion.commit()
        return cursor.rowcount > 0
    except Exception:
        conexion.rollback()
        raise
    finally:
        if cursor is not None:
            cursor.close()
        conexion.close()
