from compras.servicios.catalogo_compra_servicio import (
    actualizar_producto_compra_servicio,
    crear_producto_compra_servicio,
    listar_productos_compra_servicio,
    obtener_producto_compra_servicio,
)
from .enrutador import ContextoPeticion, EnrutadorHTTP

enrutador_catalogo_compra = EnrutadorHTTP()


@enrutador_catalogo_compra.ruta("POST", "/compras/productos-servicios")
def _crear_producto_compra(ctx: ContextoPeticion) -> dict:
    return crear_producto_compra_servicio(ctx.token, datos=ctx.cuerpo)


@enrutador_catalogo_compra.ruta("GET", "/compras/productos-servicios")
def _listar_productos_compra(ctx: ContextoPeticion) -> dict:
    return listar_productos_compra_servicio(ctx.token, filtros=ctx.query)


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

