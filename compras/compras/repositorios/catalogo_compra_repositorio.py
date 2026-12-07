from compras.modelos import CompraProductoServicioModelo, TIPOS_ITEM_COMPRA
from .base_repositorio import cursor_lectura, normalizar_paginacion, transaccion

_COLUMNAS_ITEM = """
    cps.id_codigo_item, cps.nit_empresa, cps.nombre_pro_ser, cps.tipo, cps.descripcion_pro_ser,
    cps.proveedor_documento, cps.subcuenta, sp.cod_cuenta AS codigo_cuenta,
    sp.descripcion_subcuenta,
    cps.precio_compra, cps.monto_iva,
    cps.monto_rete_iva, cps.monto_ica, cps.monto_rete_ica, cps.monto_retencion,
    cps.monto_rete_fte, cps.descuento, cps.fecha_registro, cps.autorizado_por,
    p.nombre_empresa_proveedor, p.telefono AS proveedor_telefono,
    p.email AS proveedor_email, p.ciudad AS proveedor_ciudad,
    p.estado_proveedor
"""

_COLUMNAS_ACTUALIZABLES_ITEM = frozenset({
    "nombre_pro_ser",
    "tipo",
    "descripcion_pro_ser",
    "proveedor_documento",
    "subcuenta",
    "precio_compra",
    "monto_iva",
    "monto_rete_iva",
    "monto_ica",
    "monto_rete_ica",
    "monto_retencion",
    "monto_rete_fte",
    "descuento",
})


def obtener_producto_compra_por_id(id_codigo_item: str) -> dict | None:
    if not isinstance(id_codigo_item, str):
        return None
    codigo_limpio = id_codigo_item.strip()
    if not (1 <= len(codigo_limpio) <= 9):
        return None

    sql = f"""
        SELECT {_COLUMNAS_ITEM}
        FROM compra_productos_servicios cps
        LEFT JOIN proveedores p ON cps.proveedor_documento = p.numero_documento
        LEFT JOIN subcuenta_puc sp ON cps.subcuenta = sp.cod_subcuenta
        WHERE cps.id_codigo_item = %s
        LIMIT 1
    """
    with cursor_lectura() as cursor:
        cursor.execute(sql, (codigo_limpio,))
        return cursor.fetchone()


def listar_productos_compra(
    nit_empresa: str | None = None,
    proveedor_documento: str | None = None,
    tipo: str | None = None,
    busqueda: str | None = None,
    orden: str = "precio_asc",
    limite: int = 50,
    desplazamiento: int = 0,
) -> list[dict]:
    filtros = []
    parametros: list[object] = []

    if isinstance(nit_empresa, str) and nit_empresa.strip():
        filtros.append("cps.nit_empresa = %s")
        parametros.append(nit_empresa.strip())

    if isinstance(proveedor_documento, str) and proveedor_documento.strip():
        filtros.append("cps.proveedor_documento = %s")
        parametros.append(proveedor_documento.strip())

    if isinstance(tipo, str) and tipo.strip():
        tipo_limpio = tipo.strip().upper()
        if tipo_limpio not in TIPOS_ITEM_COMPRA:
            raise ValueError(f"Tipo de item no permitido: {tipo}")
        filtros.append("cps.tipo = %s")
        parametros.append(tipo_limpio)

    if isinstance(busqueda, str) and busqueda.strip():
        termino = busqueda.strip()
        termino_limpio = termino.replace("-", "").replace(" ", "").replace("_", "")
        patron_crudo = f"%{termino}%"
        patron_limpio = f"%{termino_limpio}%"

        filtros.append("""(
            cps.id_codigo_item LIKE %s
            OR cps.nombre_pro_ser LIKE %s
            OR cps.descripcion_pro_ser LIKE %s
            OR REPLACE(REPLACE(cps.nombre_pro_ser, '-', ''), ' ', '') LIKE %s
            OR REPLACE(REPLACE(cps.descripcion_pro_ser, '-', ''), ' ', '') LIKE %s
            OR p.nombre_empresa_proveedor LIKE %s
        )""")
        parametros.extend([patron_crudo, patron_crudo, patron_crudo, patron_limpio, patron_limpio, patron_crudo])

    where_sql = f"WHERE {' AND '.join(filtros)}" if filtros else ""
    lim, desp = normalizar_paginacion(limite, desplazamiento)
    parametros.extend([lim, desp])

    orden_sql = "cps.precio_compra ASC" if orden == "precio_asc" else "cps.nombre_pro_ser ASC"

    sql = f"""
        SELECT {_COLUMNAS_ITEM}
        FROM compra_productos_servicios cps
        LEFT JOIN proveedores p ON cps.proveedor_documento = p.numero_documento
        LEFT JOIN subcuenta_puc sp ON cps.subcuenta = sp.cod_subcuenta
        {where_sql}
        ORDER BY {orden_sql}
        LIMIT %s OFFSET %s
    """
    with cursor_lectura() as cursor:
        cursor.execute(sql, tuple(parametros))
        return cursor.fetchall()


def crear_producto_compra(item: CompraProductoServicioModelo) -> bool:
    if not isinstance(item, CompraProductoServicioModelo):
        raise TypeError("Se requiere una instancia valida de CompraProductoServicioModelo.")

    sql = """
        INSERT INTO compra_productos_servicios (
            id_codigo_item, nit_empresa, nombre_pro_ser, tipo, descripcion_pro_ser,
            proveedor_documento, subcuenta, precio_compra, monto_iva,
            monto_rete_iva, monto_ica, monto_rete_ica, monto_retencion,
            monto_rete_fte, descuento, autorizado_por
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
        )
    """
    with transaccion() as cursor:
        nit_empresa = item.nit_empresa
        if not nit_empresa:
            cursor.execute(
                "SELECT nit_empresa FROM proveedores WHERE numero_documento = %s LIMIT 1",
                (item.proveedor_documento,),
            )
            fila_prov = cursor.fetchone()
            if fila_prov and fila_prov[0]:
                nit_empresa = str(fila_prov[0])
            else:
                cursor.execute("SELECT nit FROM empresas WHERE estado = 'ACTIVO' ORDER BY nit ASC LIMIT 1")
                fila_emp = cursor.fetchone()
                if not fila_emp:
                    raise ValueError("No existe ninguna empresa ACTIVA para asociar el item.")
                nit_empresa = str(fila_emp[0])

        valores = (
            item.id_codigo_item,
            nit_empresa,
            item.nombre_pro_ser,
            item.tipo,
            item.descripcion_pro_ser,
            item.proveedor_documento,
            item.subcuenta,
            item.precio_compra,
            item.monto_iva,
            item.monto_rete_iva,
            item.monto_ica,
            item.monto_rete_ica,
            item.monto_retencion,
            item.monto_rete_fte,
            item.descuento,
            item.autorizado_por,
        )
        cursor.execute(sql, valores)
        return cursor.rowcount == 1


def actualizar_producto_compra(
    id_codigo_item: str, cambios: dict, autorizado_por: str
) -> bool:
    if not isinstance(id_codigo_item, str) or not isinstance(cambios, dict) or not cambios:
        return False

    columnas_validas = [col for col in cambios if col in _COLUMNAS_ACTUALIZABLES_ITEM]
    if not columnas_validas:
        return False

    set_clauses = [f"{col} = %s" for col in columnas_validas]
    set_clauses.append("autorizado_por = %s")
    parametros = [cambios[col] for col in columnas_validas]
    parametros.append(autorizado_por)
    parametros.append(id_codigo_item.strip())

    sql = f"""
        UPDATE compra_productos_servicios
        SET {', '.join(set_clauses)}
        WHERE id_codigo_item = %s
    """
    with transaccion() as cursor:
        cursor.execute(sql, tuple(parametros))
        return cursor.rowcount == 1
