from compras.modelos import ESTADOS_PROVEEDOR, ProveedorModelo, TIPOS_ITEM_COMPRA
from .base_repositorio import cursor_lectura, normalizar_paginacion, transaccion

_COLUMNAS_PROVEEDOR = """
    tipo_documento, numero_documento, nit_empresa, nombre_empresa_proveedor,
    razon_social_socidades, regimen_fiscal_tributario, pais, departamento,
    ciudad, codigo_dane, direccion, telefono, email, tipo_entidad_pago, nombre_banco,
    tipo_cuenta, numero_cuenta, titular_cuenta, nombre_representante_legal,
    telefono_rprtte_legal, estado_proveedor, fecha_registro, autorizado_por
"""

_COLUMNAS_ACTUALIZABLES = frozenset({
    "tipo_documento",
    "nombre_empresa_proveedor",
    "razon_social_socidades",
    "regimen_fiscal_tributario",
    "pais",
    "departamento",
    "ciudad",
    "codigo_dane",
    "direccion",
    "telefono",
    "email",
    "tipo_entidad_pago",
    "nombre_banco",
    "tipo_cuenta",
    "numero_cuenta",
    "titular_cuenta",
    "nombre_representante_legal",
    "telefono_rprtte_legal",
})


def obtener_proveedor_por_documento(numero_documento: str) -> dict | None:
    if not isinstance(numero_documento, str):
        return None
    doc_limpio = numero_documento.strip()
    if not (1 <= len(doc_limpio) <= 15):
        return None

    sql = f"""
        SELECT {_COLUMNAS_PROVEEDOR}
        FROM proveedores
        WHERE numero_documento = %s
        LIMIT 1
    """
    with cursor_lectura() as cursor:
        cursor.execute(sql, (doc_limpio,))
        return cursor.fetchone()


def listar_proveedores(
    nit_empresa: str | None = None,
    estado: str | None = None,
    ciudad: str | None = None,
    tipo: str | None = None,
    busqueda: str | None = None,
    limite: int = 50,
    desplazamiento: int = 0,
) -> list[dict]:
    filtros = []
    parametros: list[object] = []

    if isinstance(nit_empresa, str) and nit_empresa.strip():
        filtros.append("nit_empresa = %s")
        parametros.append(nit_empresa.strip())

    if isinstance(estado, str) and estado.strip():
        estado_limpio = estado.strip().upper()
        if estado_limpio not in ESTADOS_PROVEEDOR:
            raise ValueError(f"Estado de proveedor no permitido: {estado}")
        filtros.append("estado_proveedor = %s")
        parametros.append(estado_limpio)

    if isinstance(ciudad, str) and ciudad.strip():
        filtros.append("LOWER(ciudad) LIKE LOWER(%s)")
        parametros.append(f"%{ciudad.strip()}%")

    if isinstance(tipo, str) and tipo.strip() and tipo.strip().upper() != "TODOS":
        tipo_limpio = tipo.strip().upper()
        if tipo_limpio not in TIPOS_ITEM_COMPRA:
            raise ValueError(f"Tipo de item no permitido: {tipo}")
        filtros.append(
            "EXISTS (SELECT 1 FROM compra_productos_servicios cps "
            "WHERE cps.proveedor_documento = proveedores.numero_documento AND cps.tipo = %s)"
        )
        parametros.append(tipo_limpio)

    if isinstance(busqueda, str) and busqueda.strip():
        patron = f"%{busqueda.strip()}%"
        filtros.append(
            "(numero_documento LIKE %s OR nombre_empresa_proveedor LIKE %s OR razon_social_socidades LIKE %s)"
        )
        parametros.extend([patron, patron, patron])

    where_sql = f"WHERE {' AND '.join(filtros)}" if filtros else ""
    lim, desp = normalizar_paginacion(limite, desplazamiento)
    parametros.extend([lim, desp])

    sql = f"""
        SELECT {_COLUMNAS_PROVEEDOR}
        FROM proveedores
        {where_sql}
        ORDER BY nombre_empresa_proveedor ASC
        LIMIT %s OFFSET %s
    """
    with cursor_lectura() as cursor:
        cursor.execute(sql, tuple(parametros))
        return cursor.fetchall()


def _resolver_dane_en_cursor(cursor, departamento: str, ciudad: str, codigo_dane: str | None) -> tuple[str, str, str]:
    if codigo_dane:
        cursor.execute(
            """
            SELECT departamento, ciudad, codigo_dane
            FROM deptos_ciudades
            WHERE departamento = %s AND ciudad = %s AND codigo_dane = %s
            LIMIT 1
            """,
            (departamento, ciudad, codigo_dane),
        )
        fila = cursor.fetchone()
        if fila:
            return fila[0], fila[1], fila[2]

    cursor.execute(
        """
        SELECT departamento, ciudad, codigo_dane
        FROM deptos_ciudades
        WHERE LOWER(departamento) = LOWER(%s) AND LOWER(ciudad) = LOWER(%s)
        LIMIT 1
        """,
        (departamento, ciudad),
    )
    fila = cursor.fetchone()
    if not fila:
        cursor.execute(
            """
            SELECT departamento, ciudad, codigo_dane
            FROM deptos_ciudades
            WHERE LOWER(ciudad) = LOWER(%s)
            ORDER BY departamento ASC
            LIMIT 1
            """,
            (ciudad,),
        )
        fila = cursor.fetchone()
    if not fila:
        raise ValueError(
            f"La ciudad '{ciudad}' ({departamento}) no existe en el catalogo DANE."
        )
    return fila[0], fila[1], fila[2]


def crear_proveedor(proveedor: ProveedorModelo) -> bool:
    if not isinstance(proveedor, ProveedorModelo):
        raise TypeError("Se requiere una instancia valida de ProveedorModelo.")

    sql = """
        INSERT INTO proveedores (
            tipo_documento, numero_documento, nit_empresa, nombre_empresa_proveedor,
            razon_social_socidades, regimen_fiscal_tributario, pais, departamento,
            ciudad, codigo_dane, direccion, telefono, email, tipo_entidad_pago, nombre_banco,
            tipo_cuenta, numero_cuenta, titular_cuenta, nombre_representante_legal,
            telefono_rprtte_legal, estado_proveedor, autorizado_por
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
        )
    """
    with transaccion() as cursor:
        nit_empresa = proveedor.nit_empresa
        if not nit_empresa:
            cursor.execute("SELECT nit FROM empresas WHERE estado = 'ACTIVO' ORDER BY nit ASC LIMIT 1")
            fila_emp = cursor.fetchone()
            if not fila_emp:
                raise ValueError("No existe ninguna empresa ACTIVA para asociar el proveedor.")
            nit_empresa = str(fila_emp[0])

        depto_real, ciudad_real, dane_real = _resolver_dane_en_cursor(
            cursor, proveedor.departamento, proveedor.ciudad, proveedor.codigo_dane
        )
        parametros = (
            proveedor.tipo_documento,
            proveedor.numero_documento,
            nit_empresa,
            proveedor.nombre_empresa_proveedor,
            proveedor.razon_social_socidades,
            proveedor.regimen_fiscal_tributario,
            proveedor.pais,
            depto_real,
            ciudad_real,
            dane_real,
            proveedor.direccion,
            proveedor.telefono,
            proveedor.email,
            proveedor.tipo_entidad_pago,
            proveedor.nombre_banco,
            proveedor.tipo_cuenta,
            proveedor.numero_cuenta,
            proveedor.titular_cuenta,
            proveedor.nombre_representante_legal,
            proveedor.telefono_rprtte_legal,
            proveedor.estado_proveedor,
            proveedor.autorizado_por,
        )
        cursor.execute(sql, parametros)
        return cursor.rowcount == 1


def actualizar_proveedor(
    numero_documento: str, cambios: dict, autorizado_por: str
) -> bool:
    if not isinstance(numero_documento, str) or not (1 <= len(numero_documento.strip()) <= 15):
        raise ValueError("numero_documento invalido.")
    if not isinstance(cambios, dict) or not cambios:
        raise ValueError("Debe proporcionar al menos un campo para actualizar.")

    asignaciones = []
    parametros: list[object] = []
    for campo, valor in cambios.items():
        if campo not in _COLUMNAS_ACTUALIZABLES:
            raise ValueError(f"Columna no editable en proveedores: {campo}")
        asignaciones.append(f"{campo} = %s")
        parametros.append(valor)

    asignaciones.append("autorizado_por = %s")
    parametros.append(autorizado_por.strip())
    parametros.append(numero_documento.strip())

    sql = f"""
        UPDATE proveedores
        SET {', '.join(asignaciones)}
        WHERE numero_documento = %s
    """
    with transaccion() as cursor:
        cursor.execute(sql, tuple(parametros))
        return cursor.rowcount > 0


def cambiar_estado_proveedor(
    numero_documento: str, nuevo_estado: str, autorizado_por: str
) -> bool:
    if not isinstance(numero_documento, str) or not (1 <= len(numero_documento.strip()) <= 15):
        raise ValueError("numero_documento invalido.")

    estado_limpio = nuevo_estado.strip().upper() if isinstance(nuevo_estado, str) else ""
    if estado_limpio not in ESTADOS_PROVEEDOR:
        raise ValueError(f"Estado de proveedor no permitido: {nuevo_estado}")

    sql = """
        UPDATE proveedores
        SET estado_proveedor = %s, autorizado_por = %s
        WHERE numero_documento = %s
    """
    with transaccion() as cursor:
        cursor.execute(sql, (estado_limpio, autorizado_por.strip(), numero_documento.strip()))
        return cursor.rowcount > 0

