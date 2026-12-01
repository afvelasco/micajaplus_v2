from decimal import Decimal, InvalidOperation
from datetime import date

ESTADOS_SALDO_PERMITIDOS = frozenset({"ACTIVO", "SUSPENDIDO"})


class DetalleSaldoInicialModelo:
    def __init__(
        self,
        id_detalle: str,
        id_saldo_inicial: str,
        subcuenta: str,
        debito: Decimal | float | str,
        credito: Decimal | float | str
    ):
        self._id_detalle = str(id_detalle).strip()
        self._id_saldo_inicial = str(id_saldo_inicial).strip()
        self._subcuenta = str(subcuenta).strip()

        try:
            self._debito = Decimal(str(debito)).quantize(Decimal("0.01"))
            self._credito = Decimal(str(credito)).quantize(Decimal("0.01"))
        except InvalidOperation:
            raise ValueError("Los valores de debito y credito deben ser numericos validos.")

        self._validar_invariantes()

    def _validar_invariantes(self) -> None:
        if not (1 <= len(self._id_detalle) <= 9):
            raise ValueError("id_detalle debe tener entre 1 y 9 caracteres.")
        if not (1 <= len(self._id_saldo_inicial) <= 9):
            raise ValueError("id_saldo_inicial debe tener entre 1 y 9 caracteres.")
        if not self._subcuenta.isdigit() or len(self._subcuenta) != 6:
            raise ValueError("La subcuenta PUC debe ser numerica de exactamente 6 digitos.")
        if self._debito < Decimal("0.00") or self._credito < Decimal("0.00"):
            raise ValueError("Los valores de debito y credito no pueden ser negativos.")
        if self._debito == Decimal("0.00") and self._credito == Decimal("0.00"):
            raise ValueError("Cada linea contable debe tener un debito o un credito mayor a cero.")
        if self._debito > Decimal("0.00") and self._credito > Decimal("0.00"):
            raise ValueError("Una linea contable no puede registrar debito y credito simultaneamente.")

    @property
    def id_detalle(self) -> str:
        return self._id_detalle

    @property
    def id_saldo_inicial(self) -> str:
        return self._id_saldo_inicial

    @property
    def subcuenta(self) -> str:
        return self._subcuenta

    @property
    def debito(self) -> Decimal:
        return self._debito

    @property
    def credito(self) -> Decimal:
        return self._credito

    def convertir_a_diccionario(self) -> dict:
        return {
            "id_detalle": self._id_detalle,
            "id_saldo_inicial": self._id_saldo_inicial,
            "subcuenta": self._subcuenta,
            "debito": float(self._debito),
            "credito": float(self._credito)
        }


class SaldoInicialModelo:
    def __init__(
        self,
        id_saldo_inicial: str,
        nit: str,
        fecha_apertura: str,
        detalles: list[DetalleSaldoInicialModelo],
        estado: str = "ACTIVO"
    ):
        self._id_saldo_inicial = str(id_saldo_inicial).strip()
        self._nit = str(nit).strip()
        fecha_apertura_normalizada = str(fecha_apertura).strip()
        if not fecha_apertura_normalizada:
            raise ValueError("La fecha de apertura es obligatoria.")
        try:
            fecha_apertura_parseada = date.fromisoformat(fecha_apertura_normalizada)
        except ValueError:
            raise ValueError(
                "La fecha de apertura debe ser valida y usar el formato YYYY-MM-DD."
            ) from None
        if fecha_apertura_parseada.isoformat() != fecha_apertura_normalizada:
            raise ValueError(
                "La fecha de apertura debe usar el formato YYYY-MM-DD."
            )
        self._fecha_apertura = fecha_apertura_parseada.isoformat()
        self._estado = str(estado).strip().upper()
        self._detalles = list(detalles)

        self._validar_invariantes()

    def _validar_invariantes(self) -> None:
        if not (1 <= len(self._id_saldo_inicial) <= 9):
            raise ValueError("id_saldo_inicial debe tener entre 1 y 9 caracteres.")
        if not self._nit.isdigit() or not (1 <= len(self._nit) <= 11):
            raise ValueError("El NIT asociado al saldo inicial no es valido.")
        if self._estado not in ESTADOS_SALDO_PERMITIDOS:
            raise ValueError(f"Estado de saldo inicial no permitido: {self._estado}")
        if not self._detalles:
            raise ValueError("El saldo inicial debe contener al menos una linea de detalle contable.")

    @property
    def id_saldo_inicial(self) -> str:
        return self._id_saldo_inicial

    @property
    def nit(self) -> str:
        return self._nit

    @property
    def fecha_apertura(self) -> str:
        return self._fecha_apertura

    @property
    def estado(self) -> str:
        return self._estado

    @property
    def detalles(self) -> list[DetalleSaldoInicialModelo]:
        return list(self._detalles)

    def calcular_total_debitos(self) -> Decimal:
        return sum((detalle.debito for detalle in self._detalles), Decimal("0.00"))

    def calcular_total_creditos(self) -> Decimal:
        return sum((detalle.credito for detalle in self._detalles), Decimal("0.00"))

    def verificar_partida_doble(self) -> bool:
        return self.calcular_total_debitos() == self.calcular_total_creditos()

    def calcular_diferencia_contable(self) -> Decimal:
        return self.calcular_total_debitos() - self.calcular_total_creditos()

    def convertir_a_diccionario(self) -> dict:
        return {
            "id_saldo_inicial": self._id_saldo_inicial,
            "nit": self._nit,
            "fecha_apertura": self._fecha_apertura,
            "total_debitos": float(self.calcular_total_debitos()),
            "total_creditos": float(self.calcular_total_creditos()),
            "estado": self._estado,
            "detalles": [detalle.convertir_a_diccionario() for detalle in self._detalles]
        }