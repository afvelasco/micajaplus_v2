from dataclasses import dataclass
from decimal import Decimal
from compras.validadores import (
    aplicar_reglas,
    validar_actualizacion_parcial,
    validar_decimal,
    validar_enum,
    validar_texto_obligatorio,
    validar_texto_opcional,
)

TIPOS_ITEM_COMPRA = frozenset({"PRODUCTO", "SERVICIO"})

_REGLAS_TASA = {
    campo: (lambda v, c=campo: validar_decimal(v, c, max_digitos=6, decimales=4, obligatorio=False))
    for campo in (
        "monto_iva",
        "monto_rete_iva",
        "monto_ica",
        "monto_rete_ica",
        "monto_retencion",
        "monto_rete_fte",
        "descuento",
    )
}

_REGLAS_EDITABLES_ITEM = {
    "nombre_pro_ser": lambda v: validar_texto_obligatorio(v, "nombre_pro_ser", 1, 346),
    "tipo": lambda v: validar_enum(v, "tipo", TIPOS_ITEM_COMPRA),
    "descripcion_pro_ser": lambda v: validar_texto_opcional(v, "descripcion_pro_ser", 65535),
    "proveedor_documento": lambda v: validar_texto_obligatorio(v, "proveedor_documento", 1, 15),
    "subcuenta": lambda v: validar_texto_opcional(v, "subcuenta", 6),
    "precio_compra": lambda v: validar_decimal(v, "precio_compra", max_digitos=10, decimales=2),
    **_REGLAS_TASA,
}

_REGLAS_ITEM = {
    **_REGLAS_EDITABLES_ITEM,
    "id_codigo_item": lambda v: validar_texto_obligatorio(v, "id_codigo_item", 1, 9),
    "nit_empresa": lambda v: validar_texto_opcional(v, "nit_empresa", 11),
    "autorizado_por": lambda v: validar_texto_obligatorio(v, "autorizado_por", 1, 346),
}


@dataclass(frozen=True)
class CompraProductoServicioModelo:
    """Modelo de dominio correspondiente a la tabla `compra_productos_servicios`."""

    id_codigo_item: str
    nombre_pro_ser: str
    tipo: str
    proveedor_documento: str
    precio_compra: Decimal
    nit_empresa: str | None = None
    descripcion_pro_ser: str | None = None
    subcuenta: str | None = None
    monto_iva: Decimal | None = None
    monto_rete_iva: Decimal | None = None
    monto_ica: Decimal | None = None
    monto_rete_ica: Decimal | None = None
    monto_retencion: Decimal | None = None
    monto_rete_fte: Decimal | None = None
    descuento: Decimal | None = None
    autorizado_por: str = "sistema"

    def __post_init__(self) -> None:
        aplicar_reglas(self, _REGLAS_ITEM)


def validar_cambios_producto_compra(datos: dict) -> dict:
    return validar_actualizacion_parcial(
        datos,
        _REGLAS_EDITABLES_ITEM,
        "Debe enviar al menos un campo valido para actualizar el producto o servicio.",
    )

