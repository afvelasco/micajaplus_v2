from dataclasses import dataclass
from datetime import date

FORMATOS_PERMITIDOS = frozenset({"json", "pdf"})
ESTADOS_OPERACION = frozenset({"PAGADA", "PENDIENTE", "ANULADA"})
TIPOS_OPERACION = frozenset({"VENTA", "COMPRA", "INGRESO", "EGRESO"})


def _parsear_fecha(valor: str | date | None, campo: str) -> date | None:
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        return None
    if isinstance(valor, date):
        return valor
    try:
        return date.fromisoformat(str(valor).strip())
    except ValueError as err:
        raise ValueError(f"El campo '{campo}' debe tener formato YYYY-MM-DD.") from err


@dataclass(frozen=True)
class FiltrosReporte:
    nit: str
    fecha_inicio: date | None = None
    fecha_fin: date | None = None
    tipo_operacion: str | None = None
    tercero: str | None = None
    producto: str | None = None
    estado: str | None = None
    numero_documento: str | None = None
    formato: str = "json"

    @classmethod
    def desde_dict(cls, nit: str, params: dict | None = None) -> "FiltrosReporte":
        p = params if isinstance(params, dict) else {}

        nit_limpio = str(nit or "").strip()
        if not nit_limpio:
            raise ValueError("El NIT de la empresa es obligatorio.")

        fecha_inicio = _parsear_fecha(p.get("fecha_inicio"), "fecha_inicio")
        fecha_fin = _parsear_fecha(p.get("fecha_fin"), "fecha_fin")
        if fecha_inicio and fecha_fin and fecha_inicio > fecha_fin:
            raise ValueError("La fecha_inicio no puede ser mayor que la fecha_fin.")

        tipo = str(p.get("tipo_operacion") or "").strip().upper() or None
        if tipo and tipo not in TIPOS_OPERACION:
            raise ValueError(f"tipo_operacion inválido. Usa: {', '.join(sorted(TIPOS_OPERACION))}.")

        estado = str(p.get("estado") or "").strip().upper() or None
        if estado and estado not in ESTADOS_OPERACION:
            raise ValueError(f"estado inválido. Usa: {', '.join(sorted(ESTADOS_OPERACION))}.")

        formato = str(p.get("formato") or "json").strip().lower()
        if formato not in FORMATOS_PERMITIDOS:
            raise ValueError(f"formato inválido. Usa: {', '.join(sorted(FORMATOS_PERMITIDOS))}.")

        tercero = str(p.get("tercero") or "").strip() or None
        producto = str(p.get("producto") or "").strip() or None
        numero_doc = str(p.get("numero_documento") or "").strip() or None

        return cls(
            nit=nit_limpio,
            fecha_inicio=fecha_inicio,
            fecha_fin=fecha_fin,
            tipo_operacion=tipo,
            tercero=tercero,
            producto=producto,
            estado=estado,
            numero_documento=numero_doc,
            formato=formato,
        )