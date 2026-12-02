from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from compras.validadores import (
    aplicar_reglas,
    validar_decimal,
    validar_enum,
    validar_fecha,
    validar_texto_obligatorio,
)

TIPOS_NOTA_CONTABLE = frozenset({"CREDITO", "DEBITO"})


@dataclass(frozen=True)
class NotaContableCompraModelo:
    """Modelo de dominio para `notas_contables` asociadas a una compra (`id_compra`)."""

    id_nota: str
    id_compra: str
    tipo_nota: str
    valor_modificacion: Decimal
    fecha: date
    autorizado_por: str = "sistema"

    def __post_init__(self) -> None:
        aplicar_reglas(
            self,
            {
                "id_nota": lambda v: validar_texto_obligatorio(v, "id_nota", 1, 9),
                "id_compra": lambda v: validar_texto_obligatorio(v, "id_compra", 1, 9),
                "tipo_nota": lambda v: validar_enum(v, "tipo_nota", TIPOS_NOTA_CONTABLE),
                "valor_modificacion": lambda v: validar_decimal(
                    v, "valor_modificacion", 10, 2, minimo=Decimal("0.01")
                ),
                "fecha": lambda v: validar_fecha(v, "fecha", obligatorio=True),
                "autorizado_por": lambda v: validar_texto_obligatorio(v, "autorizado_por", 1, 346),
            },
        )

