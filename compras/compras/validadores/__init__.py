from .numeros_fechas import validar_decimal, validar_entero, validar_fecha
from .texto import (
    validar_correo,
    validar_enum,
    validar_solo_digitos,
    validar_telefono_celular,
    validar_texto_obligatorio,
    validar_texto_opcional,
)


def aplicar_reglas(instancia: object, reglas: dict) -> None:
    """Aplica un mapa {campo: validador(valor)} sobre un dataclass congelado."""
    for campo, validador in reglas.items():
        object.__setattr__(instancia, campo, validador(getattr(instancia, campo)))


def validar_actualizacion_parcial(
    datos: dict, reglas: dict, mensaje_vacio: str
) -> dict:
    """Valida un diccionario de cambios parciales usando las reglas declaradas."""
    cambios = {
        campo: validador(datos[campo])
        for campo, validador in reglas.items()
        if campo in datos
    }
    if not cambios:
        raise ValueError(mensaje_vacio)
    return cambios


__all__ = [
    "aplicar_reglas",
    "validar_actualizacion_parcial",
    "validar_correo",
    "validar_decimal",
    "validar_entero",
    "validar_enum",
    "validar_fecha",
    "validar_solo_digitos",
    "validar_telefono_celular",
    "validar_texto_obligatorio",
    "validar_texto_opcional",
]

