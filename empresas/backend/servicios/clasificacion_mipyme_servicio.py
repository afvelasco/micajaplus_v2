from decimal import Decimal, InvalidOperation
from repositorios import ClasificacionMiPyMERepositorio
from modelos import ExcepcionDominio, ExcepcionNoEncontrado


class ClasificacionMiPyMEServicio:
    def __init__(self, repositorio_mipyme: ClasificacionMiPyMERepositorio):
        self._repositorio_mipyme = repositorio_mipyme

    def listar_catalogo_mipyme(self) -> list[dict]:
        clasificaciones = self._repositorio_mipyme.listar_todas_clasificaciones()
        return [clasificacion.convertir_a_diccionario() for clasificacion in clasificaciones]

    def obtener_detalle_mipyme(self, id_clasificacion: str) -> dict:
        clasificacion = self._repositorio_mipyme.obtener_clasificacion_por_id(id_clasificacion)
        if not clasificacion:
            raise ExcepcionNoEncontrado(f"La clasificacion MiPyME '{id_clasificacion}' no existe.")
        return clasificacion.convertir_a_diccionario()

    def calcular_clasificacion_empresarial(self, actividad_economica: str, ingreso_anual: float | str) -> dict:
        actividad_limpia = str(actividad_economica).strip()
        if not actividad_limpia:
            raise ExcepcionDominio("Debe indicar la actividad economica (Manufactura, Servicios o Comercio).")

        try:
            valor_ingreso = Decimal(str(ingreso_anual))
        except InvalidOperation:
            raise ExcepcionDominio("El ingreso anual debe ser un valor numerico valido.")

        if not valor_ingreso.is_finite() or valor_ingreso < Decimal("0.00"):
            raise ExcepcionDominio("El ingreso anual no puede ser negativo.")

        clasificaciones = self._repositorio_mipyme.listar_todas_clasificaciones()
        for clasificacion in clasificaciones:
            if clasificacion.actividad.lower() == actividad_limpia.lower():
                if clasificacion.contiene_ingreso(valor_ingreso):
                    return {
                        "id_clasificacion": clasificacion.id_clasificacion,
                        "tamano": clasificacion.tamano,
                        "tipo_mipyme": clasificacion.tipo_mipyme
                    }

        raise ExcepcionDominio(
            f"No existe una clasificación MiPyME configurada para '{actividad_limpia}' e ingresos {valor_ingreso}."
        )