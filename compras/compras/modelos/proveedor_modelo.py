from dataclasses import dataclass
from compras.validadores import (
    aplicar_reglas,
    validar_actualizacion_parcial,
    validar_correo,
    validar_enum,
    validar_solo_digitos,
    validar_telefono_celular,
    validar_texto_obligatorio,
    validar_texto_opcional,
)

TIPOS_DOCUMENTO_PROVEEDOR = frozenset({"NIT", "CC", "CE", "PAS"})
REGIMENES_FISCALES_PROVEEDOR = frozenset({"ORDINARIO", "SIMPLE_RST", "RTE_ESAL"})
TIPOS_ENTIDAD_PAGO = frozenset({"BANCO", "BILLETERA_DIGITAL", "COOPERATIVA"})
TIPOS_CUENTA_BANCARIA = frozenset({"AHORROS", "CORRIENTE"})
ESTADOS_PROVEEDOR = frozenset({"ACTIVO", "INACTIVO"})

_REGLAS_EDITABLES = {
    "tipo_documento": lambda v: validar_enum(v, "tipo_documento", TIPOS_DOCUMENTO_PROVEEDOR),
    "nombre_empresa_proveedor": lambda v: validar_texto_obligatorio(v, "nombre_empresa_proveedor", 1, 346),
    "razon_social_socidades": lambda v: validar_texto_obligatorio(v, "razon_social_socidades", 1, 346),
    "regimen_fiscal_tributario": lambda v: validar_enum(
        v, "regimen_fiscal_tributario", REGIMENES_FISCALES_PROVEEDOR
    ),
    "pais": lambda v: validar_texto_obligatorio(v, "pais", 1, 64),
    "departamento": lambda v: validar_texto_obligatorio(v, "departamento", 1, 64),
    "ciudad": lambda v: validar_texto_obligatorio(v, "ciudad", 1, 32),
    "codigo_dane": lambda v: validar_texto_opcional(v, "codigo_dane", 10),
    "direccion": lambda v: validar_texto_obligatorio(v, "direccion", 1, 100),
    "telefono": lambda v: validar_telefono_celular(v, "telefono"),
    "email": lambda v: validar_correo(v, "email", 255),
    "tipo_entidad_pago": lambda v: validar_enum(
        v, "tipo_entidad_pago", TIPOS_ENTIDAD_PAGO, obligatorio=False
    ),
    "nombre_banco": lambda v: validar_texto_opcional(v, "nombre_banco", 128),
    "tipo_cuenta": lambda v: validar_enum(
        v, "tipo_cuenta", TIPOS_CUENTA_BANCARIA, obligatorio=False
    ),
    "numero_cuenta": lambda v: validar_solo_digitos(
        v, "numero_cuenta", min_len=1, max_len=64, obligatorio=False
    ),
    "titular_cuenta": lambda v: validar_texto_opcional(v, "titular_cuenta", 200),
    "nombre_representante_legal": lambda v: validar_texto_obligatorio(
        v, "nombre_representante_legal", 1, 346
    ),
    "telefono_rprtte_legal": lambda v: validar_telefono_celular(v, "telefono_rprtte_legal"),
}

_REGLAS_PROVEEDOR = {
    **_REGLAS_EDITABLES,
    "numero_documento": lambda v: validar_solo_digitos(v, "numero_documento", 1, 15),
    "nit_empresa": lambda v: validar_texto_opcional(v, "nit_empresa", 11),
    "estado_proveedor": lambda v: validar_enum(
        v, "estado_proveedor", ESTADOS_PROVEEDOR, obligatorio=False, por_defecto="ACTIVO"
    ),
    "autorizado_por": lambda v: validar_texto_obligatorio(v, "autorizado_por", 1, 346),
}


@dataclass(frozen=True)
class ProveedorModelo:
    """Modelo de dominio correspondiente a la tabla `proveedores`."""

    tipo_documento: str
    numero_documento: str
    nombre_empresa_proveedor: str
    razon_social_socidades: str
    regimen_fiscal_tributario: str
    pais: str
    departamento: str
    ciudad: str
    direccion: str
    telefono: str
    email: str
    nombre_representante_legal: str
    telefono_rprtte_legal: str
    nit_empresa: str | None = None
    codigo_dane: str | None = None
    tipo_entidad_pago: str | None = None
    nombre_banco: str | None = None
    tipo_cuenta: str | None = None
    numero_cuenta: str | None = None
    titular_cuenta: str | None = None
    estado_proveedor: str = "ACTIVO"
    autorizado_por: str = "sistema"

    def __post_init__(self) -> None:
        aplicar_reglas(self, _REGLAS_PROVEEDOR)


def validar_cambios_proveedor(datos: dict) -> dict:
    normalizado = dict(datos)
    if "razon_social_socidades" not in normalizado and "razon_social_sociedades" in normalizado:
        normalizado["razon_social_socidades"] = normalizado["razon_social_sociedades"]
    return validar_actualizacion_parcial(
        normalizado,
        _REGLAS_EDITABLES,
        "Debe enviar al menos un campo valido para actualizar el proveedor.",
    )

