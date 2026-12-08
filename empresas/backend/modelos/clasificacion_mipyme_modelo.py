from datetime import date
from decimal import Decimal, InvalidOperation
from modelos.excepciones_dominio import ExcepcionDominio


class ClasificacionMiPyMEModelo:


    def __init__(
        self,
        id_clasificacion: str,
        actividad: str,
        tamano: str,
        tipo_mipyme: str,
        ingreso_minimo: Decimal | int | float | str,
        ingreso_maximo: Decimal | int | float | str | None,
        fecha_inicializacion: date | str | None = None,
        autorizado_por: str = "sistema"
    ):
        self.id_clasificacion = id_clasificacion
        self.actividad = actividad
        self.tamano = tamano
        self.tipo_mipyme = tipo_mipyme
        self.ingreso_minimo = ingreso_minimo
        self.ingreso_maximo = ingreso_maximo
        self.fecha_inicializacion = fecha_inicializacion
        self.autorizado_por = autorizado_por

        self._validar_consistencia_rangos()

    @property
    def id_clasificacion(self) -> str:
        return self._id_clasificacion

    @id_clasificacion.setter
    def id_clasificacion(self, valor: str) -> None:
        if not isinstance(valor, str) or not valor.strip():
            raise ExcepcionDominio("Debe indicar el código de clasificación.")
        codigo_limpio = valor.strip()
        if not (1 <= len(codigo_limpio) <= 10):
            raise ExcepcionDominio("la clasificación debe contener entre 1 y 10 caracteres.")
        self._id_clasificacion = codigo_limpio

    @property
    def actividad(self) -> str:
        return self._actividad

    @actividad.setter
    def actividad(self, valor: str) -> None:
        if not isinstance(valor, str) or not valor.strip():
            raise ExcepcionDominio("Debe indicar la actividad económica.")
        actividad_limpia = valor.strip()
        if len(actividad_limpia) > 11:
            raise ExcepcionDominio("La actividad económica debe contener como máximo 11 caracteres.")
        self._actividad = actividad_limpia

    @property
    def tamano(self) -> str:
        return self._tamano

    @tamano.setter
    def tamano(self, valor: str) -> None:
        if not isinstance(valor, str) or not valor.strip():
            raise ExcepcionDominio("Debe indicar el tamaño de la empresa.")
        tamano_limpio = valor.strip()
        if len(tamano_limpio) > 7:
            raise ExcepcionDominio("El tamaño de la empresa no debe exceder 7 caracteres.")
        self._tamano = tamano_limpio

    @property
    def tipo_mipyme(self) -> str:
        return self._tipo_mipyme

    @tipo_mipyme.setter
    def tipo_mipyme(self, valor: str) -> None:
        if not isinstance(valor, str) or not valor.strip():
            raise ExcepcionDominio("Debe especificar el tipo de MiPyME.")
        tipo_limpio = valor.strip()
        if len(tipo_limpio) > 18:
            raise ExcepcionDominio("El tipo de MiPyME no debe exceder 18 caracteres.")
        self._tipo_mipyme = tipo_limpio

    @property
    def ingreso_minimo(self) -> Decimal:
        return self._ingreso_minimo

    @ingreso_minimo.setter
    def ingreso_minimo(self, valor: Decimal | int | float | str) -> None:
        importe_validado = self._parsear_importe_decimal(valor)
        if importe_validado < Decimal("0.00"):
            raise ExcepcionDominio("El ingreso mínimo debe ser igual o superior a cero.")
        self._ingreso_minimo = importe_validado

    @property
    def ingreso_maximo(self) -> Decimal | None:
        return self._ingreso_maximo

    @ingreso_maximo.setter
    def ingreso_maximo(self, valor: Decimal | int | float | str | None) -> None:
        if valor is None:
            if self.tamano.lower() != "grande":
                raise ExcepcionDominio("Solo una gran empresa puede tener un límite máximo abierto.")
            self._ingreso_maximo = None
            return
        importe_validado = self._parsear_importe_decimal(valor)
        if importe_validado < Decimal("0.00"):
            raise ExcepcionDominio("El ingreso máximo debe ser igual o superior a cero.")
        self._ingreso_maximo = importe_validado

    @property
    def fecha_inicializacion(self) -> date | None:
        return self._fecha_inicializacion

    @fecha_inicializacion.setter
    def fecha_inicializacion(self, valor: date | str | None) -> None:
        if valor is None:
            self._fecha_inicializacion = None
            return

        if isinstance(valor, date):
            self._fecha_inicializacion = valor
            return

        if isinstance(valor, str):
            texto_fecha = valor.strip()
            if not texto_fecha:
                self._fecha_inicializacion = None
                return
            try:
                self._fecha_inicializacion = date.fromisoformat(texto_fecha)
                return
            except ValueError:
                raise ExcepcionDominio(
                    "La fecha de inicialización no es válida. Utilice el formato AAAA-MM-DD."
                )

        raise ExcepcionDominio(
            "La fecha de inicialización no es válida. Utilice el formato AAAA-MM-DD."
        )

    @property
    def autorizado_por(self) -> str:
        return self._autorizado_por

    @autorizado_por.setter
    def autorizado_por(self, valor: str) -> None:
        if not isinstance(valor, str) or not valor.strip():
            raise ExcepcionDominio("Debe indicar quién autorizó la clasificación.")
        autor_limpio = valor.strip()
        if len(autor_limpio) > 346:
            raise ExcepcionDominio("El campo autorizado por no debe exceder 346 caracteres.")
        self._autorizado_por = autor_limpio

    # ==========================================
    # MÉTODOS PRIVADOS DE APOYO E INVARIANTES
    # ==========================================

    @staticmethod
    def _parsear_importe_decimal(valor: Decimal | int | float | str) -> Decimal:
        if valor is None or isinstance(valor, bool):
            raise ExcepcionDominio("El ingreso indicado no es válido. Introduzca un valor numérico.")
        try:
            importe = Decimal(str(valor).strip())
        except (InvalidOperation, ValueError):
            raise ExcepcionDominio("El ingreso indicado no es válido. Introduzca un valor numérico.")

        if not importe.is_finite():
            raise ExcepcionDominio("El ingreso indicado no es válido. Introduzca un valor numérico.")

        return importe.quantize(Decimal("0.01"))

    def _validar_consistencia_rangos(self) -> None:
        if self._ingreso_maximo is not None and self._ingreso_maximo < self._ingreso_minimo:
            raise ExcepcionDominio("El ingreso máximo debe ser igual o superior al ingreso mínimo.")

    # COMPORTAMIENTO DE DOMINIO Y SERIALIZACIÓN

    def contiene_ingreso(self, ingreso_anual: Decimal) -> bool:
        if not isinstance(ingreso_anual, Decimal) or not ingreso_anual.is_finite():
            raise ExcepcionDominio("El ingreso indicado no es válido. Introduzca un valor numérico.")
        minimo_valido = (
            ingreso_anual >= self._ingreso_minimo
            if self._ingreso_minimo == 0
            else ingreso_anual > self._ingreso_minimo
        )
        return minimo_valido and (self._ingreso_maximo is None or ingreso_anual <= self._ingreso_maximo)

    def convertir_a_diccionario(self) -> dict:
        return {
            "id_clasificacion": self._id_clasificacion,
            "actividad": self._actividad,
            "tamano": self._tamano,
            "tipo_mipyme": self._tipo_mipyme,
            "ingreso_min": self._ingreso_minimo,
            "ingreso_max": self._ingreso_maximo,
            "fecha_inicializacion": self._fecha_inicializacion.isoformat() if self._fecha_inicializacion else None,
            "autorizado_por": self._autorizado_por
        }