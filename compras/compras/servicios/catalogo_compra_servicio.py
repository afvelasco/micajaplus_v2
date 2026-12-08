from compras.modelos import (
    CompraProductoServicioModelo,
    validar_cambios_producto_compra,
)
from compras.repositorios.catalogo_compra_repositorio import (
    actualizar_producto_compra,
    crear_producto_compra,
    listar_productos_compra,
    obtener_producto_compra_por_id,
)
from compras.repositorios.proveedor_repositorio import (
    obtener_proveedor_por_documento,
)
from compras.repositorios.referencias_repo import (
    existe_subcuenta_puc,
    listar_ivas_activos,
    listar_subcuentas_puc,
)
from compras.seguridad import (
    capturar_errores_compras,
    exigir_sesion_agw,
    registro_pertenece_a_empresa,
    resolver_nit_sesion,
)
from compras.servicios.puc_validacion import validar_cuenta_con_subcuenta
from compras.validadores import validar_texto_obligatorio


def _validar_referencias_item(
    proveedor_documento: str | None, subcuenta: str | None, sesion_agw: dict | None = None
) -> dict | None:
    if proveedor_documento is not None:
        proveedor = obtener_proveedor_por_documento(proveedor_documento)
        if not proveedor or (
            sesion_agw is not None and not registro_pertenece_a_empresa(proveedor, sesion_agw)
        ):
            return {
                "ok": False,
                "codigo": 404,
                "error": f"El proveedor '{proveedor_documento}' no existe.",
            }
        if proveedor.get("estado_proveedor") != "ACTIVO":
            return {
                "ok": False,
                "codigo": 409,
                "error": f"El proveedor '{proveedor_documento}' se encuentra INACTIVO.",
            }

    if subcuenta is not None and not existe_subcuenta_puc(subcuenta):
        return {
            "ok": False,
            "codigo": 404,
            "error": f"La subcuenta PUC '{subcuenta}' no existe o esta INACTIVA.",
        }
    return None


@exigir_sesion_agw("compras")
@capturar_errores_compras
def crear_producto_compra_servicio(sesion_agw: dict, datos: dict) -> dict:
    if not isinstance(datos, dict):
        return {"ok": False, "codigo": 400, "error": "Datos de producto/servicio invalidos."}

    nit_empresa, error_nit = resolver_nit_sesion(sesion_agw, datos.get("nit_empresa"))
    if error_nit:
        return error_nit

    item = CompraProductoServicioModelo(
        id_codigo_item=datos.get("id_codigo_item"),
        nit_empresa=nit_empresa,
        nombre_pro_ser=datos.get("nombre_pro_ser"),
        tipo=datos.get("tipo"),
        descripcion_pro_ser=datos.get("descripcion_pro_ser"),
        proveedor_documento=datos.get("proveedor_documento"),
        subcuenta=datos.get("subcuenta"),
        precio_compra=datos.get("precio_compra"),
        monto_iva=datos.get("monto_iva"),
        monto_rete_iva=datos.get("monto_rete_iva"),
        monto_ica=datos.get("monto_ica"),
        monto_rete_ica=datos.get("monto_rete_ica"),
        monto_retencion=datos.get("monto_retencion"),
        monto_rete_fte=datos.get("monto_rete_fte"),
        descuento=datos.get("descuento"),
        autorizado_por=sesion_agw["autorizado_por"],
    )

    if obtener_producto_compra_por_id(item.id_codigo_item):
        return {
            "ok": False,
            "codigo": 409,
            "error": f"El id_codigo_item '{item.id_codigo_item}' ya existe.",
        }

    error_ref = _validar_referencias_item(item.proveedor_documento, item.subcuenta, sesion_agw)
    if error_ref:
        return error_ref
    error_cuenta = validar_cuenta_con_subcuenta(datos.get("codigo_cuenta"), item.subcuenta)
    if error_cuenta:
        return error_cuenta

    crear_producto_compra(item)
    return {
        "ok": True,
        "codigo": 201,
        "mensaje": "Producto o servicio de compra registrado exitosamente.",
        "id_codigo_item": item.id_codigo_item,
    }


@exigir_sesion_agw("compras")
@capturar_errores_compras
def listar_productos_compra_servicio(sesion_agw: dict, filtros: dict | None = None) -> dict:
    params = filtros if isinstance(filtros, dict) else {}
    kwargs_extra = {}
    nit_empresa, error_nit = resolver_nit_sesion(sesion_agw, params.get("nit_empresa"))
    if error_nit:
        return error_nit
    if nit_empresa:
        kwargs_extra["nit_empresa"] = nit_empresa
    items = listar_productos_compra(
        proveedor_documento=params.get("proveedor_documento"),
        tipo=params.get("tipo"),
        busqueda=params.get("busqueda"),
        orden=params.get("orden", "precio_asc"),
        limite=params.get("limite", 50),
        desplazamiento=params.get("desplazamiento", 0),
        **kwargs_extra,
    )
    return {"ok": True, "codigo": 200, "total": len(items), "items": items}


@exigir_sesion_agw("compras")
@capturar_errores_compras
def listar_puc_compra_servicio(sesion_agw: dict, filtros: dict | None = None) -> dict:
    params = filtros if isinstance(filtros, dict) else {}
    subcuentas = listar_subcuentas_puc(
        busqueda=params.get("busqueda"),
        limite=params.get("limite", 50),
    )
    return {"ok": True, "codigo": 200, "total": len(subcuentas), "subcuentas": subcuentas}


@exigir_sesion_agw("compras")
@capturar_errores_compras
def listar_ivas_compra_servicio(sesion_agw: dict) -> dict:
    ivas = listar_ivas_activos()
    return {"ok": True, "codigo": 200, "total": len(ivas), "ivas": ivas}


@exigir_sesion_agw("compras")
@capturar_errores_compras
def obtener_producto_compra_servicio(sesion_agw: dict, id_codigo_item: str) -> dict:
    codigo = validar_texto_obligatorio(id_codigo_item, "id_codigo_item", 1, 9)
    item = obtener_producto_compra_por_id(codigo)
    if not item or not registro_pertenece_a_empresa(item, sesion_agw):
        return {"ok": False, "codigo": 404, "error": "Producto o servicio no encontrado."}
    return {"ok": True, "codigo": 200, "item": item}


@exigir_sesion_agw("compras")
@capturar_errores_compras
def actualizar_producto_compra_servicio(
    sesion_agw: dict, id_codigo_item: str, datos: dict
) -> dict:
    if not isinstance(datos, dict):
        return {"ok": False, "codigo": 400, "error": "Datos de actualizacion invalidos."}

    codigo = validar_texto_obligatorio(id_codigo_item, "id_codigo_item", 1, 9)
    existente = obtener_producto_compra_por_id(codigo)
    if not existente or not registro_pertenece_a_empresa(existente, sesion_agw):
        return {"ok": False, "codigo": 404, "error": "Producto o servicio no encontrado."}

    cambios = validar_cambios_producto_compra(datos)
    error_ref = _validar_referencias_item(
        cambios.get("proveedor_documento"),
        cambios.get("subcuenta"),
        sesion_agw,
    )
    if error_ref:
        return error_ref
    error_cuenta = validar_cuenta_con_subcuenta(
        datos.get("codigo_cuenta"),
        cambios.get("subcuenta") or existente.get("subcuenta"),
    )
    if error_cuenta:
        return error_cuenta

    actualizar_producto_compra(codigo, cambios, sesion_agw["autorizado_por"])
    return {
        "ok": True,
        "codigo": 200,
        "mensaje": "Producto o servicio actualizado exitosamente.",
        "id_codigo_item": codigo,
    }
