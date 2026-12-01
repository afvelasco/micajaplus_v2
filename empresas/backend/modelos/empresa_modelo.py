import re
from datetime import date

REGIMENES_FISCALES_PERMITIDOS = frozenset({"ORDINARIO", "SIMPLE_RST", "RTE_ESAL"})
MODOS_INICIALIZACION_PERMITIDOS = frozenset({"EN_BLANCO", "CON_SALDOS"})
ESTADOS_EMPRESA_PERMITIDOS = frozenset({"ACTIVO", "INACTIVO"})

_EXPRESION_CORREO = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

class EmpresaModelo:
    def __init__(
        self,
        nit: str,
        digito_verificacion: str,
        nombre_comercial: str,
        razon_social: str,
        pais: str,
        departamento: str,
        direccion: str,
        telefono: str,
        representante_legal: str,
        numero_identificacion_representante: str,
        ciudad: str | None = None,
        email: str | None = None,
        codigo_actividad_economica: str | None = None,
        regimen_fiscal_tributario: str = "ORDINARIO",
        fecha_inicio_fiscal: str | None = None,
        modo_inicializacion: str = "EN_BLANCO",
        apertura_bloqueada: bool = False,
        id_clasificacion: str | None = None,
        estado: str = "ACTIVO",
        autorizado_por: str = "SISTEMA",

    ):

        self.nit = nit
        self.digito_verificacion = digito_verificacion
        self.nombre_comercial = nombre_comercial
        self.razon_social = razon_social
        self.pais = pais
        self.departamento = departamento
        self.direccion = direccion
        self.telefono = telefono
        self.representante_legal = representante_legal
        self.numero_identificacion_representante = numero_identificacion_representante
        self.ciudad = ciudad
        self.email = email
        self.codigo_actividad_economica = codigo_actividad_economica
        self.regimen_fiscal_tributario = regimen_fiscal_tributario
        self.fecha_inicio_fiscal = fecha_inicio_fiscal
        self.modo_inicializacion = modo_inicializacion
        self.apertura_bloqueada = apertura_bloqueada
        self.id_clasificacion = id_clasificacion
        self.estado = estado
        self.autorizado_por = autorizado_por

    @property
    def nit(self) -> str:
        return self._nit
    
    @nit.setter
    def nit(self, valor: str) -> None:
        nit_limpio = str(valor).strip()
        if not nit_limpio.isdigit() or not (1 <= len(nit_limpio) <= 11):
            raise ValueError("El NIT debe ser un número de 1 a 11 dígitos.")
        self._nit = nit_limpio

    @property
    def digito_verificacion(self) -> int:
        return self._digito_verificacion

    @digito_verificacion.setter
    def digito_verificacion(self, valor: str) -> None:
        try:
            numero_dv = int(valor)
        except (ValueError, TypeError):
            raise ValueError("El dígito de verificación debe ser un número entero.")
        if not (0 <= numero_dv <= 9):
            raise ValueError("El dígito de verificación debe estar entre 0 y 9.")
        self._digito_verificacion = numero_dv

    @property
    def nombre_comercial(self) -> str:
        return self._nombre_comercial

    @nombre_comercial.setter
    def nombre_comercial(self, valor: str) -> None:
        texto_limpio = str(valor).strip()
        if not (1 <= len(texto_limpio) <= 366):
            raise ValueError("Digite nombre comercial.")
        self._nombre_comercial = texto_limpio

    @property
    def razon_social(self) -> str:
        return self._razon_social

    @razon_social.setter
    def razon_social(self, valor: str) -> None:
        texto_limpio = str(valor).strip()
        if not (1 <= len(texto_limpio) <= 366):
            raise ValueError("Digite razón social.")
        self._razon_social = texto_limpio

    @property 

    def codigo_actividad_economica(self) -> str | None:
        return self._codigo_actividad_economica

    @codigo_actividad_economica.setter
    def codigo_actividad_economica(self, valor: str | None) -> None:
        if valor is None or str(valor).strip() == "":
            self._codigo_actividad_economica = None
            return
        texto_limpio = str(valor).strip()[:50]
        self._codigo_actividad_economica = texto_limpio

    @property
    def pais(self) -> str:
        return self._pais

    @pais.setter
    def pais(self, valor: str) -> None:
        texto_limpio = str(valor).strip()
        if not (1 <= len(texto_limpio) <= 64):
            raise ValueError("Digite país.")
        self._pais = texto_limpio

    @property
    def departamento(self) -> str:
        return self._departamento

    @departamento.setter
    def departamento(self, valor: str) -> None:
        texto_limpio = str(valor).strip()
        if not (1 <= len(texto_limpio) <= 64):
            raise ValueError("Digite departamento.")
        self._departamento = texto_limpio

    @property
    def ciudad(self) -> str | None:
        return self._ciudad

    @ciudad.setter
    def ciudad(self, valor: str | None) -> None:
        if valor is None or str(valor).strip() == "":
            self._ciudad = None
            return
        self._ciudad = str(valor).strip()[:32]

    @property
    def direccion(self) -> str:
        return self._direccion

    @direccion.setter
    def direccion(self, valor: str) -> None:
        texto_limpio = str(valor).strip()
        if not (1 <= len(texto_limpio) <= 100):
            raise ValueError("Digite direccion.")
        self._direccion = texto_limpio

    @property
    def telefono(self) -> str:
        return self._telefono

    @telefono.setter
    def telefono(self, valor: str) -> None:
        solo_digitos = "".join(filter(str.isdigit, str(valor)))
        if not (7 <= len(solo_digitos) <= 10):
            raise ValueError("Digite telefono.")
        self._telefono = solo_digitos

    @property
    def email(self) -> str | None:
        return self._email

    @email.setter
    def email(self, valor: str | None) -> None:
        if valor is None or str(valor).strip() == "":
            self._email = None
            return
        correo_limpio = str(valor).strip().lower()
        if len(correo_limpio) > 255 or not _EXPRESION_CORREO.match(correo_limpio):
            raise ValueError("Digite email valido.")
        self._email = correo_limpio

    @property
    def regimen_fiscal_tributario(self) -> str:
        return self._regimen_fiscal_tributario

    @regimen_fiscal_tributario.setter
    def regimen_fiscal_tributario(self, valor: str) -> None:
        regimen_limpio = str(valor).strip().upper()
        equivalencias_frontend = {
            "IVA": "ORDINARIO",
            "NO_IVA": "SIMPLE_RST"
        }
        regimen_normalizado = equivalencias_frontend.get(regimen_limpio, regimen_limpio)
        if regimen_normalizado not in REGIMENES_FISCALES_PERMITIDOS:
            raise ValueError(f"No permitido: {valor}")
        self._regimen_fiscal_tributario = regimen_normalizado

    @property
    def fecha_inicio_fiscal(self) -> str | None:
        return self._fecha_inicio_fiscal

    @fecha_inicio_fiscal.setter
    def fecha_inicio_fiscal(self, valor: str | None) -> None:
        if valor is None or str(valor).strip() == "":
            self._fecha_inicio_fiscal = None
            return
        fecha_normalizada = str(valor).strip()
        try:
            fecha_parseada = date.fromisoformat(fecha_normalizada)
        except ValueError:
            raise ValueError("La fecha de inicio fiscal debe ser valida y usar el formato YYYY-MM-DD.") from None
        if fecha_parseada.isoformat() != fecha_normalizada:
            raise ValueError("La fecha de inicio fiscal debe usar el formato YYYY-MM-DD.")
        self._fecha_inicio_fiscal = fecha_parseada.isoformat()

    @property
    def modo_inicializacion(self) -> str:
        return self._modo_inicializacion

    @modo_inicializacion.setter
    def modo_inicializacion(self, valor: str) -> None:
        modo_limpio = str(valor).strip().upper()
        if modo_limpio not in MODOS_INICIALIZACION_PERMITIDOS:
            raise ValueError(f"No permitido: {valor}")
        self._modo_inicializacion = modo_limpio

    @property
    def apertura_bloqueada(self) -> bool:
        return self._apertura_bloqueada

    @apertura_bloqueada.setter
    def apertura_bloqueada(self, valor: bool) -> None:
        if isinstance(valor, str):
            valor_normalizado = valor.strip().lower()
            if valor_normalizado not in {"true", "false", "1", "0"}:
                raise ValueError("El estado de bloqueo de apertura debe ser booleano.")
            self._apertura_bloqueada = valor_normalizado in {"true", "1"}
            return
        self._apertura_bloqueada = bool(valor)

    def bloquear_apertura_contable(self) -> None:
        self._apertura_bloqueada = True

    @property
    def id_clasificacion(self) -> str | None:
        return self._id_clasificacion

    @id_clasificacion.setter
    def id_clasificacion(self, valor: str | None) -> None:
        if valor is None or str(valor).strip() == "":
            self._id_clasificacion = None
            return
        self._id_clasificacion = str(valor).strip()[:10]

    @property
    def estado(self) -> str:
        return self._estado

    @estado.setter
    def estado(self, valor: str) -> None:
        estado_limpio = str(valor).strip().upper()
        if estado_limpio not in ESTADOS_EMPRESA_PERMITIDOS:
            raise ValueError(f"Estado de empresa no permitido: {valor}")
        self._estado = estado_limpio

    @property
    def autorizado_por(self) -> str:
        return self._autorizado_por

    @autorizado_por.setter
    def autorizado_por(self, valor: str) -> None:
        texto_limpio = str(valor).strip() if valor else "sistema"
        self._autorizado_por = texto_limpio[:346]

    @property
    def representante_legal(self) -> str:
        return self._representante_legal

    @representante_legal.setter
    def representante_legal(self, valor: str) -> None:
        texto_limpio = str(valor).strip()
        if not (1 <= len(texto_limpio) <= 346):
            raise ValueError("El nombre del representante legal es obligatorio.")
        self._representante_legal = texto_limpio

    @property
    def numero_identificacion_representante(self) -> str:
        return self._numero_identificacion_representante

    @numero_identificacion_representante.setter
    def numero_identificacion_representante(self, valor: str) -> None:
        documento_limpio = "".join(filter(str.isdigit, str(valor)))
        if not (1 <= len(documento_limpio) <= 10):
            raise ValueError("El documento del representante legal debe contener entre 1 y 10 digitos.")
        self._numero_identificacion_representante = documento_limpio

    def obtener_sigla_identidad(self) -> str:
        palabras = [palabra for palabra in self._nombre_comercial.split() if palabra]
        if len(palabras) >= 2:
            return (palabras[0][0] + palabras[1][0]).upper()
        return self._nombre_comercial[:2].upper()

    def convertir_a_diccionario(self) -> dict:
        return {
            "nit": self._nit,
            "digito_verificacion": self._digito_verificacion,
            "sigla": self.obtener_sigla_identidad(),
            "nombre_comercial": self._nombre_comercial,
            "razon_social": self._razon_social,
            "codigo_actividad_economica": self._codigo_actividad_economica,
            "pais": self._pais,
            "departamento": self._departamento,
            "ciudad": self._ciudad,
            "direccion": self._direccion,
            "telefono": self._telefono,
            "email": self._email,
            "regimen_fiscal_tributario": self._regimen_fiscal_tributario,
            "fecha_inicio_fiscal": self._fecha_inicio_fiscal,
            "modo_inicializacion": self._modo_inicializacion,
            "apertura_bloqueada": 1 if self._apertura_bloqueada else 0,
            "id_clasificacion": self._id_clasificacion,
            "estado": self._estado,
            "autorizado_por": self._autorizado_por,
            "representante_legal": self._representante_legal,
            "numero_identificacion_representante": self._numero_identificacion_representante
        }



