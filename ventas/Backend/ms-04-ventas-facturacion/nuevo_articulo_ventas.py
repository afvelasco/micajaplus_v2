from decimal import Decimal, InvalidOperation
import sys
from pathlib import Path

from mysql.connector import Error as MySQLError


_RUTA_EMPRESAS_BACKEND = (
    Path(__file__).resolve().parent.parent.parent.parent / "empresas" / "backend"
)
_RUTA_VENTAS_BACKEND = Path(__file__).resolve().parent.parent

for _ruta in (_RUTA_VENTAS_BACKEND, _RUTA_EMPRESAS_BACKEND):
    if str(_ruta) not in sys.path:
        sys.path.insert(0, str(_ruta))

from servicios.articulo_servicio import ArticuloServicio  # type: ignore
from repositorio_articulo_ventas import ArticuloModeloVentas, ArticuloRepositorioVentas
from seguridad import ClienteHttpServicios, exigir_contexto_empresa  # type: ignore
from modelos import ExcepcionDominio, ExcepcionConflicto  # type: ignore


class NuevoArticuloVentas(ArticuloServicio):
    """
    Comparte las operaciones de artículos con Empresas usando el catálogo de Ventas.
    """

    def __init__(self):
        repositorio = ArticuloRepositorioVentas()
        super().__init__(
            repositorio=repositorio,
            cliente_http=ClienteHttpServicios(),
        )
        self._repositorio_ventas = repositorio

    def _validar_acceso(self, token: str, nit: str) -> str:
        sesion = exigir_contexto_empresa(
            self._cliente_http,
            token,
            nit,
            modulo="ventas",
        )
        return str(
            sesion.get("id_usuario")
            or sesion.get("autorizado_por")
            or "sistema"
        )

    def _validar_subcuenta(self, articulo: ArticuloModeloVentas) -> None:
        if articulo.subcuenta and not self._repositorio.verificar_subcuenta_activa(
            articulo.subcuenta
        ):
            raise ExcepcionDominio(
                f"La subcuenta PUC '{articulo.subcuenta}' no existe o está inactiva."
            )

    def crear_articulo(self, token: str, nit: str, datos: dict) -> dict:
        autor = self._validar_acceso(token, nit)
        if not isinstance(datos, dict):
            raise ExcepcionDominio("El cuerpo debe ser un objeto JSON.")

        articulo = ArticuloModeloVentas(
            nit=nit,
            codigo=datos.get("codigo", ""),
            nombre=datos.get("nombre", ""),
            descripcion=datos.get("descripcion", ""),
            tipo=datos.get("tipo", ""),
            subcuenta=datos.get("subcuenta", ""),
            costo=datos.get("costo", 0),
            precio=datos.get("precio", 0),
            aplica_descuento=datos.get(
                "aplica_descuento", datos.get("aplicaDescuento", False)
            ),
            porcentaje_descuento=datos.get(
                "porcentaje_descuento", datos.get("descuento", 0)
            ),
            estado=datos.get("estado", "Activo"),
            autorizado_por=autor,
            id_iva=datos.get("id_iva"),
        )
        self._validar_subcuenta(articulo)

        if self._repositorio.obtener_por_codigo(nit, articulo.codigo):
            raise ExcepcionConflicto(
                f"Ya existe un artículo con el código '{articulo.codigo}'."
            )

        try:
            creado = self._repositorio.crear(articulo)
        except MySQLError as error_bd:
            if getattr(error_bd, "errno", None) == 1062:
                raise ExcepcionConflicto(
                    f"Ya existe un artículo con el código '{articulo.codigo}'."
                ) from error_bd
            raise
        return creado.a_diccionario()

    def actualizar_articulo(
        self, token: str, nit: str, codigo: str, datos: dict
    ) -> dict:
        autor = self._validar_acceso(token, nit)
        if not isinstance(datos, dict):
            raise ExcepcionDominio("El cuerpo debe ser un objeto JSON.")

        existente = self._repositorio.obtener_por_codigo(nit.strip(), codigo)
        if not existente:
            raise ExcepcionDominio(f"Artículo '{codigo}' no encontrado.", 404)

        actualizado = ArticuloModeloVentas(
            id_articulo=existente.id_articulo,
            id_iva=datos.get("id_iva", existente.id_iva),
            nit=nit,
            codigo=existente.codigo,
            nombre=datos.get("nombre", existente.nombre),
            descripcion=datos.get("descripcion", existente.descripcion),
            tipo=datos.get("tipo", existente.tipo),
            subcuenta=datos.get("subcuenta", existente.subcuenta),
            costo=datos.get("costo", existente.costo),
            precio=datos.get("precio", existente.precio),
            aplica_descuento=datos.get(
                "aplica_descuento",
                datos.get("aplicaDescuento", existente.aplica_descuento),
            ),
            porcentaje_descuento=datos.get(
                "porcentaje_descuento",
                datos.get("descuento", existente.porcentaje_descuento),
            ),
            estado=datos.get("estado", existente.estado),
            autorizado_por=autor,
        )
        self._validar_subcuenta(actualizado)
        if not self._repositorio.actualizar(actualizado):
            raise ExcepcionDominio(
                f"Artículo '{codigo}' no pudo actualizarse.", 409
            )
        return actualizado.a_diccionario()

    def crear_desde_ventas(self, token: str, nit: str, datos: dict) -> dict:
        if not isinstance(datos, dict):
            return self.crear_articulo(token=token, nit=nit, datos=datos)
        id_iva = str(datos.get("id_iva", "")).strip().upper()
        if not id_iva:
            raise ExcepcionDominio("Debe seleccionar una tarifa de IVA para el artículo.")
        with self._repositorio_ventas.usar_iva(id_iva):
            articulo = self.crear_articulo(token=token, nit=nit, datos=datos)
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
            return self.actualizar_articulo(
                token=token, nit=nit, codigo=codigo, datos=datos
            )
        id_iva = datos.get("id_iva")
        if id_iva is None:
            articulo_actual = super().obtener_articulo(token, nit, codigo)
            id_iva = articulo_actual.get("id_iva")
        id_iva = str(id_iva or "").strip().upper() or None
        with self._repositorio_ventas.usar_iva(id_iva):
            articulo = self.actualizar_articulo(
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