from compras.servicios.catalogo_compra_servicio import (
    actualizar_producto_compra_servicio,
    crear_producto_compra_servicio,
    listar_ivas_compra_servicio,
    listar_productos_compra_servicio,
    listar_puc_compra_servicio,
    obtener_producto_compra_servicio,
)
from .enrutador import ContextoPeticion, EnrutadorHTTP

enrutador_catalogo_compra = EnrutadorHTTP()


@enrutador_catalogo_compra.ruta("POST", "/compras/productos-servicios")
def _crear_producto_compra(ctx: ContextoPeticion) -> dict:
    return crear_producto_compra_servicio(ctx.token, datos=ctx.cuerpo)


@enrutador_catalogo_compra.ruta("GET", "/compras/productos-servicios")
def _listar_productos_compra(ctx: ContextoPeticion) -> dict:
    nit = ctx.query.get("nit_empresa", "")
    return listar_productos_compra_servicio(ctx.token, filtros=ctx.query, nit=nit)


@enrutador_catalogo_compra.ruta("GET", "/compras/productos-servicios/puc")
def _listar_puc_compra(ctx: ContextoPeticion) -> dict:
    return listar_puc_compra_servicio(ctx.token, filtros=ctx.query)


@enrutador_catalogo_compra.ruta("GET", "/compras/productos-servicios/ivas")
def _listar_ivas_compra(ctx: ContextoPeticion) -> dict:
    return listar_ivas_compra_servicio(ctx.token)


@enrutador_catalogo_compra.ruta("GET", "/compras/productos-servicios/{id_codigo_item}")
def _obtener_producto_compra(ctx: ContextoPeticion) -> dict:
    return obtener_producto_compra_servicio(
        ctx.token, id_codigo_item=ctx.params_ruta["id_codigo_item"]
    )


@enrutador_catalogo_compra.ruta("PATCH", "/compras/productos-servicios/{id_codigo_item}")
def _actualizar_producto_compra_patch(ctx: ContextoPeticion) -> dict:
    return actualizar_producto_compra_servicio(
        ctx.token,
        id_codigo_item=ctx.params_ruta["id_codigo_item"],
        datos=ctx.cuerpo,
    )

