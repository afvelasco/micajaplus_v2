from compras.modelos import NotaContableCompraModelo
from .base_repositorio import cursor_lectura, transaccion


def obtener_nota_contable_por_id(id_nota: str) -> dict | None:
    if not isinstance(id_nota, str) or not (1 <= len(id_nota.strip()) <= 9):
        return None

    sql = """
        SELECT id_nota, id_venta, id_compra, tipo_nota,
               valor_modificacion, fecha, marca_tiempo, autorizado_por
        FROM notas_contables
        WHERE id_nota = %s
        LIMIT 1
    """
    with cursor_lectura() as cursor:
        cursor.execute(sql, (id_nota.strip(),))
        return cursor.fetchone()


def listar_notas_por_compra(id_compra: str) -> list[dict]:
    if not isinstance(id_compra, str) or not (1 <= len(id_compra.strip()) <= 9):
        return []

    sql = """
        SELECT id_nota, id_compra, tipo_nota, valor_modificacion,
               fecha, marca_tiempo, autorizado_por
        FROM notas_contables
        WHERE id_compra = %s
        ORDER BY fecha DESC, marca_tiempo DESC
    """
    with cursor_lectura() as cursor:
        cursor.execute(sql, (id_compra.strip(),))
        return cursor.fetchall()


def registrar_nota_contable_compra(nota: NotaContableCompraModelo) -> bool:
    if not isinstance(nota, NotaContableCompraModelo):
        raise TypeError("Se requiere una instancia valida de NotaContableCompraModelo.")

    sql = """
        INSERT INTO notas_contables (
            id_nota, id_compra, tipo_nota, valor_modificacion, fecha, autorizado_por
        ) VALUES (%s, %s, %s, %s, %s, %s)
    """
    params = (
        nota.id_nota,
        nota.id_compra,
        nota.tipo_nota,
        nota.valor_modificacion,
        nota.fecha,
        nota.autorizado_por,
    )
    with transaccion() as cursor:
        cursor.execute(sql, params)
        return cursor.rowcount == 1

