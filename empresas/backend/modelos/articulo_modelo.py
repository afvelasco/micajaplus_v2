from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import re

from .excepciones_dominio import ExcepcionDominio

TIPOS_ARTICULO_PERMITIDOS = frozenset({"Producto", "Servicio"})
ESTADOS_ARTICULO_PERMITIDOS = frozenset({"Activo", "Inactivo"})
_MONTO_MILES = re.compile(r"^\d{1,3}(\.\d{3})+$")
_MONTO_MAXIMO = Decimal("9999999999999999.99")


class ArticuloModelo:
    def __init__(
        self,
        nit: str,
        codigo: str,
        nombre: str,
        tipo: str,
        costo: Decimal | int | float | str,
        precio: Decimal | int | float | str,
        descripcion: str = "",
        subcuenta: str = "",
        aplica_descuento: bool = False,
        porcentaje_descuento: Decimal | int | float | str = 0,
        estado: str = "Activo",
        autorizado_por: str = "sistema",
        id_articulo: int | None = None,
    ):
        self.id_articulo = id_articulo
        self.nit = self._validar_texto_obligatorio(nit, "nit", 11)
        if not self.nit.isdigit():
            raise ExcepcionDominio("El NIT debe contener solo dígitos.")
        self.codigo = self._validar_texto_obligatorio(codigo, "codigo", 30).upper()
        self.nombre = self._validar_texto_obligatorio(nombre, "nombre", 150)
        self.descripcion = str(descripcion or "").strip()
        self.subcuenta = str(subcuenta or "").strip()
        self.autorizado_por = str(autorizado_por or "sistema").strip()[:346]

        tipo_limpio = str(tipo or "").strip()
        if tipo_limpio not in TIPOS_ARTICULO_PERMITIDOS:
            raise ExcepcionDominio("El tipo debe ser 'Producto' o 'Servicio'.")
        self.tipo = tipo_limpio

        estado_limpio = str(estado or "Activo").strip()
        if estado_limpio not in ESTADOS_ARTICULO_PERMITIDOS:
            raise ExcepcionDominio("El estado debe ser 'Activo' o 'Inactivo'.")
        self.estado = estado_limpio

        if self.subcuenta and (
            len(self.subcuenta) != 6 or not self.subcuenta.isdigit()
        ):
            raise ExcepcionDominio("La subcuenta debe contener exactamente 6 dígitos.")

        self.costo = self._validar_decimal(
            costo, "costo", Decimal("0"), _MONTO_MAXIMO
        )
        self.precio = self._validar_decimal(
            precio, "precio", Decimal("0"), _MONTO_MAXIMO
        )
        self.aplica_descuento = self._validar_booleano(aplica_descuento)

        if self.aplica_descuento:
            self.porcentaje_descuento = self._validar_decimal(
                porcentaje_descuento,
                "porcentaje_descuento",
                Decimal("0"),
                Decimal("100"),
            )
        else:
            self.porcentaje_descuento = Decimal("0.00")

        factor = Decimal("1") - (self.porcentaje_descuento / Decimal("100"))
        self.total = (self.precio * factor).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

    @staticmethod
    def _validar_texto_obligatorio(valor: str, campo: str, max_len: int) -> str:
        limpio = str(valor or "").strip()
        if not limpio:
            raise ExcepcionDominio(f"El campo '{campo}' es obligatorio.")
        if len(limpio) > max_len:
            raise ExcepcionDominio(
                f"El campo '{campo}' supera el máximo de {max_len} caracteres."
            )
        return limpio

    @staticmethod
    def _validar_booleano(valor: bool | str | int) -> bool:
        if isinstance(valor, bool):
            return valor
        if isinstance(valor, int) and valor in (0, 1):
            return bool(valor)
        if isinstance(valor, str):
            valor_normalizado = valor.strip().lower()
            if valor_normalizado in {"true", "1", "si", "sí"}:
                return True
            if valor_normalizado in {"false", "0", "no", ""}:
                return False
        raise ExcepcionDominio("El campo 'aplica_descuento' debe ser booleano.")

    @staticmethod
    def _normalizar_monto(valor: Decimal | int | float | str) -> str:
        texto = str(valor).replace("$", "").replace(" ", "").strip()
        if "," in texto and "." in texto:
            texto = texto.replace(".", "").replace(",", ".")
        elif "," in texto:
            texto = texto.replace(",", ".")
        elif _MONTO_MILES.fullmatch(texto):
            texto = texto.replace(".", "")
        return texto

    @classmethod
    def _validar_decimal(
        cls,
        valor: Decimal | int | float | str,
        campo: str,
        minimo: Decimal,
        maximo: Decimal | None = None,
    ) -> Decimal:
        try:
            numero = Decimal(cls._normalizar_monto(valor)).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
        except (InvalidOperation, ValueError, TypeError):
            raise ExcepcionDominio(f"El campo '{campo}' debe ser un número válido.")

        if not numero.is_finite():
            raise ExcepcionDominio(f"El campo '{campo}' debe ser un número válido.")
        if numero < minimo:
            raise ExcepcionDominio(f"El campo '{campo}' no puede ser menor que {minimo}.")
        if maximo is not None and numero > maximo:
            raise ExcepcionDominio(f"El campo '{campo}' no puede ser mayor que {maximo}.")
        return numero

    def a_diccionario(self) -> dict:
        return {
            "id_articulo": self.id_articulo,
            "id": str(self.id_articulo) if self.id_articulo is not None else None,
            "nit": self.nit,
            "codigo": self.codigo,
            "nombre": self.nombre,
            "descripcion": self.descripcion,
            "tipo": self.tipo,
            "subcuenta": self.subcuenta,
            "costo": float(self.costo),
            "precio": float(self.precio),
            "aplica_descuento": self.aplica_descuento,
            "aplicaDescuento": self.aplica_descuento,
            "porcentaje_descuento": float(self.porcentaje_descuento),
            "descuento": float(self.porcentaje_descuento),
            "total": float(self.total),
            "estado": self.estado,
            "autorizado_por": self.autorizado_por,
        }
