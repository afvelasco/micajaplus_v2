from mysql.connector import Error as MySQLError

from modelos import ArticuloModelo, ExcepcionConflicto, ExcepcionDominio
from repositorios import ArticuloRepositorio
from seguridad import ClienteHttpServicios, exigir_contexto_empresa


class ArticuloServicio:
    def __init__(
        self,
        repositorio: ArticuloRepositorio,
        cliente_http: ClienteHttpServicios,
    ):
        self._repositorio = repositorio
        self._cliente_http = cliente_http

    def _validar_acceso(self, token: str, nit: str) -> str:
        sesion = exigir_contexto_empresa(
            self._cliente_http,
            token,
            nit,
            modulo="empresas",
        )
        return str(
            sesion.get("id_usuario")
            or sesion.get("autorizado_por")
            or "sistema"
        )

    def _validar_subcuenta(self, articulo: ArticuloModelo) -> None:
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

        articulo = ArticuloModelo(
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

    def listar_articulos(
        self,
        token: str,
        nit: str,
        busqueda: str = "",
        tipo: str = "Todos",
        estado: str = "Todos",
    ) -> list[dict]:
        self._validar_acceso(token, nit)
        articulos = self._repositorio.listar(
            nit.strip(), busqueda.strip(), tipo.strip(), estado.strip()
        )
        return [articulo.a_diccionario() for articulo in articulos]

    def obtener_articulo(self, token: str, nit: str, codigo: str) -> dict:
        self._validar_acceso(token, nit)
        articulo = self._repositorio.obtener_por_codigo(nit.strip(), codigo)
        if not articulo:
            raise ExcepcionDominio(f"Artículo '{codigo}' no encontrado.", 404)
        return articulo.a_diccionario()

    def actualizar_articulo(
        self, token: str, nit: str, codigo: str, datos: dict
    ) -> dict:
        autor = self._validar_acceso(token, nit)
        if not isinstance(datos, dict):
            raise ExcepcionDominio("El cuerpo debe ser un objeto JSON.")

        existente = self._repositorio.obtener_por_codigo(nit.strip(), codigo)
        if not existente:
            raise ExcepcionDominio(f"Artículo '{codigo}' no encontrado.", 404)

        actualizado = ArticuloModelo(
            id_articulo=existente.id_articulo,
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

    def eliminar_articulo(self, token: str, nit: str, codigo: str) -> dict:
        self._validar_acceso(token, nit)
        if not self._repositorio.eliminar(nit.strip(), codigo):
            raise ExcepcionDominio(f"Artículo '{codigo}' no encontrado.", 404)
        return {
            "mensaje": f"Artículo '{codigo.strip().upper()}' eliminado correctamente."
        }
