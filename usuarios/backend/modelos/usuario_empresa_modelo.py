import re
from dataclasses import dataclass
from seguridad import ROLES_PERMITIDOS

ESTADOS_ASIGNACION = frozenset({"ACTIVO", "SUSPENDIDO"})
_REGEX_ID_VINCULO = re.compile(r"^[A-Z]{2,3}[0-9]{6,7}$")
_REGEX_ID_USUARIO = re.compile(r"^(?:USU|USR)[0-9]{6}$")
_REGEX_NIT = re.compile(r"^[0-9]{6,11}$")


@dataclass(frozen=True)
class UsuarioEmpresaModelo:
    id_usuario_empresa: str
    id_usuario: str
    nit: str
    rol: str
    estado: str = "ACTIVO"

    def __post_init__(self):
        for nombre_campo, valor in self.__dict__.items():
            if not isinstance(valor, str):
                raise ValueError(f"El campo '{nombre_campo}' debe ser texto (str).")

        object.__setattr__(self, "id_usuario_empresa", self.id_usuario_empresa.strip().upper())
        object.__setattr__(self, "id_usuario", self.id_usuario.strip())
        object.__setattr__(self, "nit", self.nit.strip())
        object.__setattr__(self, "rol", self.rol.strip().upper())
        object.__setattr__(self, "estado", self.estado.strip().upper())

        if not (1 <= len(self.id_usuario_empresa) <= 9) or not _REGEX_ID_VINCULO.match(self.id_usuario_empresa):
            raise ValueError("id_usuario_empresa no tiene un formato valido.")

        if not _REGEX_ID_USUARIO.match(self.id_usuario):
            raise ValueError("id_usuario debe tener formato USU/USR seguido de 6 digitos.")

        if not _REGEX_NIT.match(self.nit):
            raise ValueError("nit debe contener entre 6 y 11 digitos numericos.")

        if self.rol not in ROLES_PERMITIDOS:
            raise ValueError(f"Rol de empresa no permitido: {self.rol}")

        if self.estado not in ESTADOS_ASIGNACION:
            raise ValueError(f"Estado de asignacion no permitido: {self.estado}")