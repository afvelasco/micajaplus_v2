from compras.servicios.factura_compra_servicio import (
    listar_compras_servicio,
    obtener_compra_servicio,
    obtener_siguiente_codigo_compra_servicio,
    registrar_abono_compra_servicio,
    registrar_compra_servicio,
)
from .enrutador import ContextoPeticion, EnrutadorHTTP

enrutador_facturas_compra = EnrutadorHTTP()


def _nit_peticion(ctx: ContextoPeticion) -> str:
    nit = str(ctx.query.get("nit_empresa", "") or "").strip()
    if not nit and isinstance(ctx.cuerpo, dict):
        nit = str(ctx.cuerpo.get("nit_empresa", "") or "").strip()
    return nit


@enrutador_facturas_compra.ruta("POST", "/compras/facturas")
def _registrar_compra(ctx: ContextoPeticion) -> dict:
    return registrar_compra_servicio(
        ctx.token, datos=ctx.cuerpo, nit=_nit_peticion(ctx), requerir_nit=True
    )


@enrutador_facturas_compra.ruta("GET", "/compras/facturas")
def _listar_compras(ctx: ContextoPeticion) -> dict:
    return listar_compras_servicio(
        ctx.token, filtros=ctx.query, nit=_nit_peticion(ctx), requerir_nit=True
    )


@enrutador_facturas_compra.ruta("GET", "/compras/facturas/siguiente-codigo")
def _siguiente_codigo_compra(ctx: ContextoPeticion) -> dict:
    return obtener_siguiente_codigo_compra_servicio(
        ctx.token, filtros=ctx.query, nit=_nit_peticion(ctx), requerir_nit=True
    )


@enrutador_facturas_compra.ruta("GET", "/compras/facturas/{id_compra}")
def _obtener_compra(ctx: ContextoPeticion) -> dict:
    return obtener_compra_servicio(
        ctx.token,
        id_compra=ctx.params_ruta["id_compra"],
        nit=_nit_peticion(ctx),
        requerir_nit=True,
    )


@enrutador_facturas_compra.ruta("POST", "/compras/facturas/{id_compra}/abonos")
def _registrar_abono(ctx: ContextoPeticion) -> dict:
    return registrar_abono_compra_servicio(
        ctx.token,
        id_compra=ctx.params_ruta["id_compra"],
        datos=ctx.cuerpo,
        nit=_nit_peticion(ctx),
        requerir_nit=True,
    )

