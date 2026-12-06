from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

ESTADOS_IVA = frozenset({"ACTIVO", "INACTIVO"})

# DECIMAL(6,4) permite 2 digitos enteros y 4 decimales: rango 0.0000 a 99.9999.
PORCENTAJE_MINIMO = Decimal("0.0000")
PORCENTAJE_MAXIMO = Decimal("99.9999")


def _normalizar_fecha(valor: date | str | None, nombre_campo: str, obligatorio: bool) -> date | None:
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        if obligatorio:
            raise ValueError(f"El campo '{nombre_campo}' es obligatorio (formato YYYY-MM-DD).")
        return None

    if isinstance(valor, date):
        return valor

    if isinstance(valor, str):
        texto = valor.strip()
        try:
            return date.fromisoformat(texto)
        except ValueError as err:
            raise ValueError(f"El campo '{nombre_campo}' debe tener formato valido YYYY-MM-DD.") from err

    raise ValueError(f"El campo '{nombre_campo}' tiene un tipo de dato no valido.")


def _normalizar_porcentaje(valor: Decimal | int | float | str) -> Decimal:
    if valor is None or isinstance(valor, bool) or (isinstance(valor, str) and not valor.strip()):
        raise ValueError("El porcentaje de IVA es obligatorio.")
    try:
        numero = Decimal(str(valor).strip().replace(",", "."))
    except (InvalidOperation, ValueError) as err:
        raise ValueError("El porcentaje de IVA debe ser un numero valido (ej. 19, 5, 0).") from err

    if not numero.is_finite():
        raise ValueError("El porcentaje de IVA debe ser un numero finito.")

    porcentaje = numero.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)

    if porcentaje < PORCENTAJE_MINIMO or porcentaje > PORCENTAJE_MAXIMO:
        raise ValueError(
            "El porcentaje de IVA debe estar entre 0.0000 y 99.9999."
        )

    return porcentaje


@dataclass(frozen=True)
class IvaModelo:
    id_iva: str
    nombre: str
    porcentaje: Decimal
    fecha_inicio_vigencia: date
    fecha_fin_vigencia: date | None = None
    estado: str = "ACTIVO"
    autorizado_por: str = "sistema"

    def __post_init__(self):
        for campo_texto in ("id_iva", "nombre", "estado", "autorizado_por"):
            if not isinstance(getattr(self, campo_texto), str):
                raise ValueError(f"El campo '{campo_texto}' debe ser texto (str).")

        object.__setattr__(self, "id_iva", self.id_iva.strip().upper())
        object.__setattr__(self, "nombre", " ".join(self.nombre.strip().split()))
        object.__setattr__(self, "porcentaje", _normalizar_porcentaje(self.porcentaje))
        object.__setattr__(
            self,
            "fecha_inicio_vigencia",
            _normalizar_fecha(self.fecha_inicio_vigencia, "fecha_inicio_vigencia", obligatorio=True)
        )
        object.__setattr__(
            self,
            "fecha_fin_vigencia",
            _normalizar_fecha(self.fecha_fin_vigencia, "fecha_fin_vigencia", obligatorio=False)
        )
        object.__setattr__(self, "estado", self.estado.strip().upper())
        object.__setattr__(self, "autorizado_por", self.autorizado_por.strip())

        if not (1 <= len(self.id_iva) <= 9):
            raise ValueError("id_iva debe tener entre 1 y 9 caracteres.")

        if not (2 <= len(self.nombre) <= 50):
            raise ValueError("nombre debe tener entre 2 y 50 caracteres.")

        if self.fecha_fin_vigencia is not None and self.fecha_fin_vigencia < self.fecha_inicio_vigencia:
            raise ValueError("fecha_fin_vigencia no puede ser anterior a fecha_inicio_vigencia.")

        if self.estado not in ESTADOS_IVA:
            raise ValueError(f"Estado de IVA no permitido: {self.estado}. Use ACTIVO o INACTIVO.")

        if not (1 <= len(self.autorizado_por) <= 346):
            raise ValueError("autorizado_por debe tener entre 1 y 346 caracteres.")

    @property
    def factor_decimal(self) -> Decimal:
        # Factor listo para multiplicacion directa en Ventas/Compras: porcentaje / 100
        return (self.porcentaje / Decimal("100")).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
