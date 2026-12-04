import sys
from pathlib import Path


_RUTA_EMPRESAS_BACKEND = (
    Path(__file__).resolve().parent.parent.parent.parent / "empresas" / "backend"
)

if str(_RUTA_EMPRESAS_BACKEND) not in sys.path:
    sys.path.insert(0, str(_RUTA_EMPRESAS_BACKEND))

from servicios.articulo_servicio import ArticuloServicio  # type: ignore
from repositorios import ArticuloRepositorio  # type: ignore
from seguridad import ClienteHttpServicios  # type: ignore
from modelos import ExcepcionDominio, ExcepcionConflicto  # type: ignore


class NuevoArticuloVentas(ArticuloServicio):
    """
    Clase hija de ArticuloServicio (empresas/backend/servicios/articulo_servicio.py)
    para consumir crear, listar, consultar y modificar artículos desde Ventas (MS-04).
    """

    def __init__(self):
        super().__init__(
            repositorio=ArticuloRepositorio(),
            cliente_http=ClienteHttpServicios(),
        )

    def crear_desde_ventas(self, token: str, nit: str, datos: dict) -> dict:
        return super().crear_articulo(token=token, nit=nit, datos=datos)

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
        return super().actualizar_articulo(
            token=token, nit=nit, codigo=codigo, datos=datos
        )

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

            catalogo[cod_limpio] = {
                "codigo_item": art.get("codigo", cod_limpio),
                "nombre_pro_ser": art.get("nombre", ""),
                "precio_venta": art.get("precio", "0.00"),
                "aplica_descuento": bool(art.get("aplica_descuento", False)),
                "descuento": art.get("porcentaje_descuento", "0.0000"),
                "subcuenta": art.get("subcuenta"),
            }
        return catalogo