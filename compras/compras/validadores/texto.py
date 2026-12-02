import re

_REGEX_CORREO = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def validar_texto_obligatorio(
    valor: object,
    campo: str,
    min_len: int = 1,
    max_len: int = 255,
    normalizar: str | None = None,
) -> str:
    if not isinstance(valor, str):
        raise ValueError(f"El campo '{campo}' debe ser texto (str).")
    limpio = valor.strip()
    if normalizar == "upper":
        limpio = limpio.upper()
    elif normalizar == "lower":
        limpio = limpio.lower()
    if not (min_len <= len(limpio) <= max_len):
        raise ValueError(
            f"El campo '{campo}' debe tener entre {min_len} y {max_len} caracteres."
        )
    return limpio


def validar_texto_opcional(
    valor: object,
    campo: str,
    max_len: int = 255,
    normalizar: str | None = None,
) -> str | None:
    if valor is None:
        return None
    if not isinstance(valor, str):
        raise ValueError(f"El campo '{campo}' debe ser texto (str) o nulo.")
    limpio = valor.strip()
    if not limpio:
        return None
    if normalizar == "upper":
        limpio = limpio.upper()
    elif normalizar == "lower":
        limpio = limpio.lower()
    if len(limpio) > max_len:
        raise ValueError(f"El campo '{campo}' no puede exceder {max_len} caracteres.")
    return limpio


def validar_correo(valor: object, campo: str = "email", max_len: int = 255) -> str:
    correo = validar_texto_obligatorio(
        valor, campo=campo, min_len=3, max_len=max_len, normalizar="lower"
    )
    if not _REGEX_CORREO.match(correo):
        raise ValueError(f"El campo '{campo}' no tiene un formato de correo valido.")
    return correo


def validar_enum(
    valor: object,
    campo: str,
    permitidos: frozenset[str],
    obligatorio: bool = True,
    por_defecto: str | None = None,
) -> str | None:
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        if not obligatorio:
            return por_defecto
        raise ValueError(f"El campo '{campo}' es obligatorio.")
    if not isinstance(valor, str):
        raise ValueError(f"El campo '{campo}' debe ser texto (str).")
    limpio = valor.strip().upper()
    if limpio not in permitidos:
        opciones = ", ".join(sorted(permitidos))
        raise ValueError(f"Valor no permitido para '{campo}': {limpio}. Permitidos: {opciones}.")
    return limpio

