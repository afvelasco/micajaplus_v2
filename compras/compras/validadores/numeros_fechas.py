from datetime import date
from decimal import Decimal, InvalidOperation


def validar_decimal(
    valor: object,
    campo: str,
    max_digitos: int = 10,
    decimales: int = 2,
    obligatorio: bool = True,
    minimo: Decimal = Decimal("0"),
    por_defecto: Decimal | None = None,
) -> Decimal | None:
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        if not obligatorio:
            return por_defecto
        raise ValueError(f"El campo '{campo}' es obligatorio.")
    if isinstance(valor, bool):
        raise ValueError(f"El campo '{campo}' debe ser numerico.")
    try:
        numero = valor if isinstance(valor, Decimal) else Decimal(str(valor).strip())
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"El campo '{campo}' no es un numero decimal valido.") from exc
    if not numero.is_finite():
        raise ValueError(f"El campo '{campo}' debe ser un numero finito.")

    escala = Decimal(10) ** (-decimales)
    cuantizado = numero.quantize(escala)
    if cuantizado < minimo:
        raise ValueError(f"El campo '{campo}' no puede ser menor que {minimo}.")

    limite_superior = Decimal(10) ** (max_digitos - decimales) - escala
    if cuantizado > limite_superior:
        raise ValueError(f"El campo '{campo}' excede el maximo permitido ({limite_superior}).")
    return cuantizado


def validar_entero(
    valor: object,
    campo: str,
    obligatorio: bool = True,
    minimo: int = 1,
    maximo: int = 99999,
) -> int | None:
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        if not obligatorio:
            return None
        raise ValueError(f"El campo '{campo}' es obligatorio.")
    if isinstance(valor, bool):
        raise ValueError(f"El campo '{campo}' debe ser un entero.")
    try:
        entero = int(valor)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"El campo '{campo}' debe ser un numero entero valido.") from exc
    if isinstance(valor, float) and valor != entero:
        raise ValueError(f"El campo '{campo}' debe ser un numero entero sin decimales.")
    if not (minimo <= entero <= maximo):
        raise ValueError(f"El campo '{campo}' debe estar entre {minimo} y {maximo}.")
    return entero


def validar_fecha(
    valor: object, campo: str, obligatorio: bool = True
) -> date | None:
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        if not obligatorio:
            return None
        raise ValueError(f"El campo '{campo}' es obligatorio.")
    if isinstance(valor, date):
        return valor
    if not isinstance(valor, str):
        raise ValueError(f"El campo '{campo}' debe tener formato YYYY-MM-DD.")
    try:
        return date.fromisoformat(valor.strip())
    except ValueError as exc:
        raise ValueError(f"El campo '{campo}' debe ser una fecha valida YYYY-MM-DD.") from exc

