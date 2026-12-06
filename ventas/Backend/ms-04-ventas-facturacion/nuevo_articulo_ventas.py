from decimal import Decimal, InvalidOperation
import sys
from pathlib import Path


_RUTA_EMPRESAS_BACKEND = (
    Path(__file__).resolve().parent.parent.parent.parent / "empresas" / "backend"
)
_RUTA_VENTAS_BACKEND = Path(__file__).resolve().parent.parent

for _ruta in (_RUTA_VENTAS_BACKEND, _RUTA_EMPRESAS_BACKEND):
    if str(_ruta) not in sys.path:
        sys.path.insert(0, str(_ruta))

from servicios.articulo_servicio import ArticuloServicio  # type: ignore
from repositorio_articulo_ventas import ArticuloRepositorioVentas
from seguridad import ClienteHttpServicios  # type: ignore
from modelos import ExcepcionDominio, ExcepcionConflicto  # type: ignore


class NuevoArticuloVentas(ArticuloServicio):
    """
    Clase hija de ArticuloServicio (empresas/backend/servicios/articulo_servicio.py)
    para consumir crear, listar, consultar y modificar artículos desde Ventas (MS-04).
    """

    def __init__(self):
        repositorio = ArticuloRepositorioVentas()
        super().__init__(
            repositorio=repositorio,
            cliente_http=ClienteHttpServicios(),
        )
        self._repositorio_ventas = repositorio

    def crear_desde_ventas(self, token: str, nit: str, datos: dict) -> dict:
        if not isinstance(datos, dict):
            return super().crear_articulo(token=token, nit=nit, datos=datos)
        id_iva = str(datos.get("id_iva", "")).strip().upper()
        if not id_iva:
            raise ExcepcionDominio("Debe seleccionar una tarifa de IVA para el artículo.")
        with self._repositorio_ventas.usar_iva(id_iva):
            articulo = super().crear_articulo(token=token, nit=nit, datos=datos)
        articulo["id_iva"] = id_iva
        return articulo

    def listar_desde_ventas(
        self,
        token: str,
        nit: str,
        busqueda: str = "",
        tipo: str = "Todos",
        estado: str = "Todos",
    ) -> list[dict]:
        return super().listar_articulos(
            token=token,
            nit=nit,
            busqueda=busqueda,
            tipo=tipo,
            estado=estado,
        )

    def obtener_desde_ventas(self, token: str, nit: str, codigo: str) -> dict:
        return super().obtener_articulo(token=token, nit=nit, codigo=codigo)

    def modificar_desde_ventas(
        self, token: str, nit: str, codigo: str, datos: dict
    ) -> dict:
        if not isinstance(datos, dict):
            return super().actualizar_articulo(
                token=token, nit=nit, codigo=codigo, datos=datos
            )
        id_iva = datos.get("id_iva")
        if id_iva is None:
            articulo_actual = super().obtener_articulo(token, nit, codigo)
            id_iva = articulo_actual.get("id_iva")
        id_iva = str(id_iva or "").strip().upper() or None
        with self._repositorio_ventas.usar_iva(id_iva):
            articulo = super().actualizar_articulo(
                token=token, nit=nit, codigo=codigo, datos=datos
            )
        articulo["id_iva"] = id_iva or ""
        return articulo

    def obtener_catalogo_para_liquidacion(
        self, token: str, nit_empresa: str, codigos: list[str]
    ) -> dict[str, dict]:
        """Adapta el formato de ArticuloModelo al diccionario que espera liquidar_carrito en MS-04."""
        catalogo = {}
        for codigo in set(codigos):
            cod_limpio = str(codigo).strip()
            try:
                art = super().obtener_articulo(token, nit_empresa, cod_limpio)
            except ExcepcionDominio as err:
                raise ValueError(
                    f"El artículo '{cod_limpio}' no existe en la empresa {nit_empresa}: {err}"
                ) from err

            if str(art.get("estado", "")).strip().upper() != "ACTIVO":
                raise ValueError(
                    f"El artículo '{cod_limpio}' está INACTIVO y no puede facturarse."
                )

            try:
                porcentaje_descuento = Decimal(
                    str(art.get("porcentaje_descuento", "0") or "0")
                )
            except InvalidOperation as err:
                raise ValueError(
                    f"El descuento del artículo '{cod_limpio}' no es válido."
                ) from err
            if not porcentaje_descuento.is_finite() or not (
                Decimal("0") <= porcentaje_descuento <= Decimal("100")
            ):
                raise ValueError(
                    f"El descuento del artículo '{cod_limpio}' debe estar entre 0% y 100%."
                )

            catalogo[cod_limpio] = {
                "codigo_item": art.get("codigo", cod_limpio),
                "nombre_pro_ser": art.get("nombre", ""),
                "precio_venta": art.get("precio", "0.00"),
                "id_iva": art.get("id_iva"),
                "aplica_descuento": bool(art.get("aplica_descuento", False)),
                "descuento": str(
                    (porcentaje_descuento / Decimal("100")).quantize(
                        Decimal("0.0001")
                    )
                ),
                "subcuenta": art.get("subcuenta"),
            }
        return catalogo