from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from compras.validadores import (
    aplicar_reglas,
    validar_decimal,
    validar_entero,
    validar_enum,
    validar_fecha,
    validar_texto_obligatorio,
    validar_texto_opcional,
)

FORMAS_PAGO_COMPRA = frozenset({"CREDITO", "CONTADO"})
METODOS_PAGO_COMPRA = frozenset({"TRANSFERENCIA", "PSE", "BRE-B", "EFECTIVO"})
ESTADOS_COMPRA = frozenset({"REGISTRADA", "ANULADA"})

_REGLAS_ELEMENTO = {
    "id_elemento_factura": lambda v: validar_texto_obligatorio(v, "id_elemento_factura", 1, 9),
    "id_compra": lambda v: validar_texto_obligatorio(v, "id_compra", 1, 9),
    "proveedor_documento": lambda v: validar_texto_obligatorio(v, "proveedor_documento", 1, 15),
    "id_codigo_item": lambda v: validar_texto_obligatorio(v, "id_codigo_item", 1, 9),
    "id_iva": lambda v: validar_texto_opcional(v, "id_iva", 9),
    "porcentaje_iva_aplicado": lambda v: validar_decimal(
        v, "porcentaje_iva_aplicado", 6, 4, obligatorio=False
    ),
    "subcuenta": lambda v: validar_texto_opcional(v, "subcuenta", 6),
    "cantidad_item": lambda v: validar_entero(v, "cantidad_item", obligatorio=False),
    "valor_unitario": lambda v: validar_decimal(v, "valor_unitario", 10, 2, obligatorio=False),
    "descripcion_compra": lambda v: validar_texto_opcional(v, "descripcion_compra", 65535),
    "valor_bruto": lambda v: validar_decimal(v, "valor_bruto", 10, 2, obligatorio=False),
    "valor_neto": lambda v: validar_decimal(v, "valor_neto", 10, 2),
    "autorizado_por": lambda v: validar_texto_obligatorio(v, "autorizado_por", 1, 346),
}

_REGLAS_COMPRA = {
    "id_compra": lambda v: validar_texto_obligatorio(v, "id_compra", 1, 9),
    "nit_empresa": lambda v: validar_texto_obligatorio(v, "nit_empresa", 1, 11),
    "proveedor_documento": lambda v: validar_texto_obligatorio(v, "proveedor_documento", 1, 15),
    "subcuenta": lambda v: validar_texto_opcional(v, "subcuenta", 6),
    "fecha_emision": lambda v: validar_fecha(v, "fecha_emision", obligatorio=True),
    "fecha_vencimiento": lambda v: validar_fecha(v, "fecha_vencimiento", obligatorio=False),
    "forma_pago": lambda v: validar_enum(v, "forma_pago", FORMAS_PAGO_COMPRA),
    "monto_prod_iva": lambda v: validar_decimal(v, "monto_prod_iva", 6, 4, obligatorio=False),
    "monto_prod_retencion": lambda v: validar_decimal(v, "monto_prod_retencion", 6, 4, obligatorio=False),
    "total_pagado": lambda v: validar_decimal(v, "total_pagado", 10, 2),
    "metodo_pago": lambda v: validar_enum(v, "metodo_pago", METODOS_PAGO_COMPRA, obligatorio=False),
    "autorizado_por": lambda v: validar_texto_obligatorio(v, "autorizado_por", 1, 346),
}


@dataclass(frozen=True)
class ElementoFacturaCompraModelo:
    """Modelo de dominio correspondiente a `elementos_factura_compra`."""

    id_elemento_factura: str
    id_compra: str
    proveedor_documento: str
    id_codigo_item: str
    valor_neto: Decimal
    id_iva: str | None = None
    porcentaje_iva_aplicado: Decimal | None = None
    subcuenta: str | None = None
    cantidad_item: int | None = None
    valor_unitario: Decimal | None = None
    descripcion_compra: str | None = None
    valor_bruto: Decimal | None = None
    autorizado_por: str = "sistema"

    def __post_init__(self) -> None:
        aplicar_reglas(self, _REGLAS_ELEMENTO)
        if self.valor_bruto is None and self.cantidad_item and self.valor_unitario is not None:
            bruto = (Decimal(self.cantidad_item) * self.valor_unitario).quantize(Decimal("0.01"))
            object.__setattr__(self, "valor_bruto", validar_decimal(bruto, "valor_bruto", 10, 2))


@dataclass(frozen=True)
class CompraModelo:
    """Modelo agregado de factura de compra (`compras`) con sus `elementos`."""

    id_compra: str
    nit_empresa: str
    proveedor_documento: str
    fecha_emision: date
    forma_pago: str
    total_pagado: Decimal
    saldo_credito_pagado: Decimal
    elementos: tuple[ElementoFacturaCompraModelo, ...]
    subcuenta: str | None = None
    fecha_vencimiento: date | None = None
    monto_prod_iva: Decimal | None = None
    monto_prod_retencion: Decimal | None = None
    metodo_pago: str | None = None
    autorizado_por: str = "sistema"

    def __post_init__(self) -> None:
        aplicar_reglas(self, _REGLAS_COMPRA)
        if self.forma_pago == "CREDITO" and self.fecha_vencimiento is None:
            raise ValueError("fecha_vencimiento es obligatoria cuando forma_pago es CREDITO.")
        if self.fecha_vencimiento is not None and self.fecha_vencimiento < self.fecha_emision:
            raise ValueError("fecha_vencimiento no puede ser anterior a fecha_emision.")

        saldo = validar_decimal(
            self.saldo_credito_pagado,
            "saldo_credito_pagado",
            max_digitos=10,
            decimales=2,
            obligatorio=False,
            por_defecto=self.total_pagado if self.forma_pago == "CONTADO" else Decimal("0.00"),
        )
        if saldo > self.total_pagado:
            raise ValueError("saldo_credito_pagado no puede superar total_pagado.")
        object.__setattr__(self, "saldo_credito_pagado", saldo)
        self._validar_elementos()

    def _validar_elementos(self) -> None:
        if not isinstance(self.elementos, (list, tuple)) or not self.elementos:
            raise ValueError("La compra debe incluir al menos un elemento en 'elementos'.")

        ids = set()
        for elem in self.elementos:
            if not isinstance(elem, ElementoFacturaCompraModelo):
                raise ValueError("Elemento invalido en la factura de compra.")
            if elem.id_compra != self.id_compra or elem.proveedor_documento != self.proveedor_documento:
                raise ValueError("Todos los elementos deben corresponder a la compra y proveedor.")
            if elem.id_elemento_factura in ids:
                raise ValueError(f"id_elemento_factura duplicado: {elem.id_elemento_factura}.")
            ids.add(elem.id_elemento_factura)
        object.__setattr__(self, "elementos", tuple(self.elementos))


@dataclass(frozen=True)
class AbonoCreditoCompraModelo:
    """Modelo para registrar abonos al saldo de una compra a credito."""

    id_compra: str
    monto_abono: Decimal
    metodo_pago: str | None = None
    autorizado_por: str = "sistema"

    def __post_init__(self) -> None:
        aplicar_reglas(
            self,
            {
                "id_compra": lambda v: validar_texto_obligatorio(v, "id_compra", 1, 9),
                "monto_abono": lambda v: validar_decimal(
                    v, "monto_abono", 10, 2, minimo=Decimal("0.01")
                ),
                "metodo_pago": lambda v: validar_enum(
                    v, "metodo_pago", METODOS_PAGO_COMPRA, obligatorio=False
                ),
                "autorizado_por": lambda v: validar_texto_obligatorio(v, "autorizado_por", 1, 346),
            },
        )

