from compras.servicios.nota_contable_servicio import (
    listar_notas_compra_servicio,
    obtener_nota_contable_servicio,
    registrar_nota_contable_compra_servicio,
)
from .enrutador import ContextoPeticion, EnrutadorHTTP

enrutador_notas_contables = EnrutadorHTTP()


def _nit_peticion(ctx: ContextoPeticion) -> str:
    nit = str(ctx.query.get("nit_empresa", "") or "").strip()
    if not nit and isinstance(ctx.cuerpo, dict):
        nit = str(ctx.cuerpo.get("nit_empresa", "") or "").strip()
    return nit


@enrutador_notas_contables.ruta("POST", "/compras/notas-contables")
def _registrar_nota_contable(ctx: ContextoPeticion) -> dict:
    return registrar_nota_contable_compra_servicio(
        ctx.token, datos=ctx.cuerpo, nit=_nit_peticion(ctx), requerir_nit=True
    )


@enrutador_notas_contables.ruta("GET", "/compras/notas-contables/compra/{id_compra}")
def _listar_notas_por_compra(ctx: ContextoPeticion) -> dict:
    return listar_notas_compra_servicio(
        ctx.token,
        id_compra=ctx.params_ruta["id_compra"],
        nit=_nit_peticion(ctx),
        requerir_nit=True,
    )


@enrutador_notas_contables.ruta("GET", "/compras/facturas/{id_compra}/notas")
def _listar_notas_alias_factura(ctx: ContextoPeticion) -> dict:
    return listar_notas_compra_servicio(
        ctx.token,
        id_compra=ctx.params_ruta["id_compra"],
        nit=_nit_peticion(ctx),
        requerir_nit=True,
    )


@enrutador_notas_contables.ruta("GET", "/compras/notas-contables/{id_nota}")
def _obtener_nota_contable(ctx: ContextoPeticion) -> dict:
    return obtener_nota_contable_servicio(
        ctx.token,
        id_nota=ctx.params_ruta["id_nota"],
        nit=_nit_peticion(ctx),
        requerir_nit=True,
    )

