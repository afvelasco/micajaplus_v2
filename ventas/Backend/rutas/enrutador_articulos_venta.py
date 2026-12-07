import sys
from pathlib import Path

_RUTA_VENTAS_BACKEND = Path(__file__).resolve().parent.parent
if str(_RUTA_VENTAS_BACKEND) not in sys.path:
    sys.path.insert(0, str(_RUTA_VENTAS_BACKEND))

from rutas.base_http import ContextoPeticion, EnrutadorHTTP, ErrorHTTP, validar_sesion_agw
from nuevo_articulo_ventas import (  # type: ignore
    NuevoArticuloVentas,
    ExcepcionDominio,
    ExcepcionConflicto,
)

enrutador_articulos_venta = EnrutadorHTTP()
servicio_articulos_ventas = NuevoArticuloVentas()
ROLES_ESCRITURA = frozenset({
    "FACTURADOR",
    "VENDEDORES",
    "CONTADOR",
    "AUXILIAR",
    "ADMINISTRADOR",
    "ADMIN",
})


def _validar_rol_escritura(sesion: dict) -> None:
    rol = str(sesion.get("rol") or "").strip().upper()
    if rol and rol not in ROLES_ESCRITURA:
        raise ErrorHTTP("No tienes permiso para modificar productos y servicios.", 403)


@enrutador_articulos_venta.ruta("GET", "/api/v1/ventas/articulos")
def listar_articulos(ctx: ContextoPeticion) -> dict:
    sesion = validar_sesion_agw(ctx, "ventas", requerir_nit=True)
    try:
        articulos = servicio_articulos_ventas.listar_desde_ventas(
            token=ctx.token,
            nit=sesion["nit_empresa"],
            busqueda=str(ctx.query.get("busqueda", "")),
            tipo=str(ctx.query.get("tipo", "Todos")),
            estado=str(ctx.query.get("estado", "Todos")),
        )
        return {"ok": True, "codigo": 200, "nit_empresa": sesion["nit_empresa"], "articulos": articulos}
    except ExcepcionDominio as err:
        raise ErrorHTTP(str(err), getattr(err, "codigo", 400)) from err


@enrutador_articulos_venta.ruta("GET", "/api/v1/ventas/articulos/{codigo}")
def obtener_articulo(ctx: ContextoPeticion) -> dict:
    sesion = validar_sesion_agw(ctx, "ventas", requerir_nit=True)
    try:
        articulo = servicio_articulos_ventas.obtener_desde_ventas(
            token=ctx.token,
            nit=sesion["nit_empresa"],
            codigo=ctx.params["codigo"],
        )
        return {"ok": True, "codigo": 200, "articulo": articulo}
    except ExcepcionDominio as err:
        raise ErrorHTTP(str(err), getattr(err, "codigo", 404)) from err


@enrutador_articulos_venta.ruta("POST", "/api/v1/ventas/articulos")
def crear_articulo(ctx: ContextoPeticion) -> dict:
    sesion = validar_sesion_agw(ctx, "ventas", requerir_nit=True)
    _validar_rol_escritura(sesion)
    try:
        creado = servicio_articulos_ventas.crear_desde_ventas(
            token=ctx.token,
            nit=sesion["nit_empresa"],
            datos=ctx.body,
        )
        return {"ok": True, "codigo": 201, "mensaje": "Artículo creado exitosamente.", "articulo": creado}
    except ExcepcionConflicto as err:
        raise ErrorHTTP(str(err), 409) from err
    except ExcepcionDominio as err:
        raise ErrorHTTP(str(err), getattr(err, "codigo", 400)) from err



@enrutador_articulos_venta.ruta("PUT", "/api/v1/ventas/articulos/{codigo}")
def modificar_articulo(ctx: ContextoPeticion) -> dict:
    sesion = validar_sesion_agw(ctx, "ventas", requerir_nit=True)
    _validar_rol_escritura(sesion)
    try:
        actualizado = servicio_articulos_ventas.modificar_desde_ventas(
            token=ctx.token,
            nit=sesion["nit_empresa"],
            codigo=ctx.params["codigo"],
            datos=ctx.body,
        )
        return {"ok": True, "codigo": 200, "mensaje": "Artículo modificado exitosamente.", "articulo": actualizado}
    except ExcepcionDominio as err:
        raise ErrorHTTP(str(err), getattr(err, "codigo", 400)) from err