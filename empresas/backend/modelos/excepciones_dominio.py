class ExcepcionDominio(Exception):
    def __init__(self, mensaje: str, codigo_http: int = 400, detalles: dict | None = None):
        super().__init__(mensaje)
        self._mensaje = mensaje
        self._codigo_http = codigo_http
        self._detalles = detalles or {}

    @property
    def mensaje(self) -> str:
        return self._mensaje

    @property
    def codigo_http(self) -> int:
        return self._codigo_http

    @property
    def detalles(self) -> dict:
        return self._detalles


class ExcepcionNoAutorizado(ExcepcionDominio):
    def __init__(self, mensaje: str = "Sesion invalida"):
        super().__init__(mensaje, codigo_http=401)


class ExcepcionAccesoProhibido(ExcepcionDominio):
    def __init__(self, mensaje: str = "No autorizado para esta operación."):
        super().__init__(mensaje, codigo_http=403)


class ExcepcionNoEncontrado(ExcepcionDominio):
    def __init__(self, mensaje: str = "El dato solicitado no existe."):
        super().__init__(mensaje, codigo_http=404)


class ExcepcionConflicto(ExcepcionDominio):
    def __init__(self, mensaje: str = "ya existente."):
        super().__init__(mensaje, codigo_http=409)


class ExcepcionEntidadNoProcesable(ExcepcionDominio):
    def __init__(self, mensaje: str = "La entidad no cumple las reglas de negocio.", detalles: dict | None = None):
        super().__init__(mensaje, codigo_http=422, detalles=detalles)


class ExcepcionRecursoBloqueado(ExcepcionDominio):
    def __init__(self, mensaje: str = "bloqueado y no admite modificaciones."):
        super().__init__(mensaje, codigo_http=423)