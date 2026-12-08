from compras.servicios.proveedor_servicio import (
    actualizar_proveedor_servicio,
    cambiar_estado_proveedor_servicio,
    crear_proveedor_servicio,
    listar_ciudades_proveedores_servicio,
    listar_proveedores_servicio,
    obtener_proveedor_servicio,
)
from .enrutador import ContextoPeticion, EnrutadorHTTP

enrutador_proveedores = EnrutadorHTTP()


def _nit_peticion(ctx: ContextoPeticion) -> str:
    nit = str(ctx.query.get("nit_empresa", "") or "").strip()
    if not nit and isinstance(ctx.cuerpo, dict):
        nit = str(ctx.cuerpo.get("nit_empresa", "") or "").strip()
    return nit


@enrutador_proveedores.ruta("POST", "/compras/proveedores")
def _crear_proveedor(ctx: ContextoPeticion) -> dict:
    return crear_proveedor_servicio(
        ctx.token, datos=ctx.cuerpo, nit=_nit_peticion(ctx), requerir_nit=True
    )


@enrutador_proveedores.ruta("GET", "/compras/proveedores")
def _listar_proveedores(ctx: ContextoPeticion) -> dict:
    return listar_proveedores_servicio(
        ctx.token, filtros=ctx.query, nit=_nit_peticion(ctx), requerir_nit=True
    )


@enrutador_proveedores.ruta("GET", "/compras/proveedores/ciudades")
def _listar_ciudades_dane(ctx: ContextoPeticion) -> dict:
    return listar_ciudades_proveedores_servicio(
        ctx.token, filtros=ctx.query, nit=_nit_peticion(ctx), requerir_nit=True
    )


@enrutador_proveedores.ruta("GET", "/compras/proveedores/{numero_documento}")
def _obtener_proveedor(ctx: ContextoPeticion) -> dict:
    return obtener_proveedor_servicio(
        ctx.token,
        numero_documento=ctx.params_ruta["numero_documento"],
        nit=_nit_peticion(ctx),
        requerir_nit=True,
    )


@enrutador_proveedores.ruta("PATCH", "/compras/proveedores/{numero_documento}")
def _actualizar_proveedor_patch(ctx: ContextoPeticion) -> dict:
    return actualizar_proveedor_servicio(
        ctx.token,
        numero_documento=ctx.params_ruta["numero_documento"],
        datos=ctx.cuerpo,
        nit=_nit_peticion(ctx),
        requerir_nit=True,
    )


@enrutador_proveedores.ruta("PATCH", "/compras/proveedores/{numero_documento}/estado")
def _cambiar_estado_proveedor(ctx: ContextoPeticion) -> dict:
    return cambiar_estado_proveedor_servicio(
        ctx.token,
        numero_documento=ctx.params_ruta["numero_documento"],
        datos=ctx.cuerpo,
        nit=_nit_peticion(ctx),
        requerir_nit=True,
    )

