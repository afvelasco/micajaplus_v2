from compras.modelos import ESTADOS_PROVEEDOR, ProveedorModelo
from .base_repositorio import cursor_lectura, normalizar_paginacion, transaccion

_COLUMNAS_PROVEEDOR = """
    tipo_documento, numero_documento, nombre_empresa_proveedor,
    razon_social_socidades, regimen_fiscal_tributario, pais, departamento,
    ciudad, direccion, telefono, email, tipo_entidad_pago, nombre_banco,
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
    estado: str | None = None,
    busqueda: str | None = None,
    limite: int = 50,
    desplazamiento: int = 0,
) -> list[dict]:
    filtros = []
    parametros: list[object] = []

    if isinstance(estado, str) and estado.strip():
        estado_limpio = estado.strip().upper()
        if estado_limpio not in ESTADOS_PROVEEDOR:
            raise ValueError(f"Estado de proveedor no permitido: {estado}")
        filtros.append("estado_proveedor = %s")
        parametros.append(estado_limpio)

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


def crear_proveedor(proveedor: ProveedorModelo) -> bool:
    if not isinstance(proveedor, ProveedorModelo):
        raise TypeError("Se requiere una instancia valida de ProveedorModelo.")

    sql = """
        INSERT INTO proveedores (
            tipo_documento, numero_documento, nombre_empresa_proveedor,
            razon_social_socidades, regimen_fiscal_tributario, pais, departamento,
            ciudad, direccion, telefono, email, tipo_entidad_pago, nombre_banco,
            tipo_cuenta, numero_cuenta, titular_cuenta, nombre_representante_legal,
            telefono_rprtte_legal, estado_proveedor, autorizado_por
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
        )
    """
    parametros = (
        proveedor.tipo_documento,
        proveedor.numero_documento,
        proveedor.nombre_empresa_proveedor,
        proveedor.razon_social_socidades,
        proveedor.regimen_fiscal_tributario,
        proveedor.pais,
        proveedor.departamento,
        proveedor.ciudad,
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
    with transaccion() as cursor:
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

