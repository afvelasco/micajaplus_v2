import re

_REGEX_CORREO = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_REGEX_SOLO_DIGITOS = re.compile(r"^[0-9]+$")
_REGEX_TELEFONO_CO = re.compile(r"^3[0-9]{9}$")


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


def validar_solo_digitos(
    valor: object,
    campo: str,
    min_len: int = 1,
    max_len: int = 15,
    obligatorio: bool = True,
) -> str | None:
    if not obligatorio:
        limpio = validar_texto_opcional(valor, campo, max_len=max_len)
        if limpio is None:
            return None
    else:
        limpio = validar_texto_obligatorio(valor, campo, min_len=min_len, max_len=max_len)

    if not _REGEX_SOLO_DIGITOS.match(limpio):
        raise ValueError(f"El campo '{campo}' solo debe contener numeros.")
    if len(limpio) < min_len:
        raise ValueError(f"El campo '{campo}' debe tener al menos {min_len} digitos.")
    return limpio


def validar_telefono_celular(valor: object, campo: str = "telefono") -> str:
    limpio = validar_texto_obligatorio(valor, campo, min_len=10, max_len=10)
    if not _REGEX_TELEFONO_CO.match(limpio):
        raise ValueError(
            f"El campo '{campo}' debe tener 10 digitos numericos e iniciar en 3."
        )
    return limpio


