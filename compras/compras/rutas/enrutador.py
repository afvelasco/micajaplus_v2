from dataclasses import dataclass
import re
from typing import Callable
from urllib.parse import unquote

_PATRON_PARAM = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}")


@dataclass(frozen=True)
class ContextoPeticion:
    """Datos normalizados recibidos por cada endpoint HTTP."""

    token: str
    params_ruta: dict[str, str]
    query: dict[str, str]
    cuerpo: dict | None


@dataclass(frozen=True)
class RutaRegistrada:
    metodo: str
    patron_original: str
    regex: re.Pattern[str]
    handler: Callable[[ContextoPeticion], dict]


class EnrutadorHTTP:
    """Enrutador declarativo con soporte de parametros de ruta y deteccion de 405."""

    def __init__(self) -> None:
        self._rutas: list[RutaRegistrada] = []

    @staticmethod
    def _compilar_patron(patron: str) -> re.Pattern[str]:
        ruta_normalizada = patron.rstrip("/") or "/"
        partes = []
        ultimo = 0
        for coincidencia in _PATRON_PARAM.finditer(ruta_normalizada):
            partes.append(re.escape(ruta_normalizada[ultimo:coincidencia.start()]))
            nombre_param = coincidencia.group(1)
            partes.append(f"(?P<{nombre_param}>[^/]+)")
            ultimo = coincidencia.end()
        partes.append(re.escape(ruta_normalizada[ultimo:]))
        return re.compile(f"^{''.join(partes)}$")

    def registrar(
        self, metodo: str, patron: str, handler: Callable[[ContextoPeticion], dict]
    ) -> None:
        self._rutas.append(
            RutaRegistrada(
                metodo=metodo.strip().upper(),
                patron_original=patron,
                regex=self._compilar_patron(patron),
                handler=handler,
            )
        )

    def ruta(self, metodo: str, patron: str) -> Callable:
        def decorador(funcion: Callable[[ContextoPeticion], dict]) -> Callable:
            self.registrar(metodo, patron, funcion)
            return funcion

        return decorador

    def incluir(self, otro: "EnrutadorHTTP") -> None:
        """Agrega todas las rutas de otro EnrutadorHTTP al enrutador principal."""
        for entrada in otro._rutas:
            self._rutas.append(entrada)

    def resolver(
        self, metodo: str, ruta: str
    ) -> tuple[Callable[[ContextoPeticion], dict] | None, dict[str, str], list[str] | None]:
        metodo_upper = metodo.strip().upper()
        ruta_limpia = ruta.rstrip("/") or "/"
        metodos_coincidentes: list[str] = []

        for entrada in self._rutas:
            coincidencia = entrada.regex.match(ruta_limpia)
            if not coincidencia:
                continue
            if entrada.metodo == metodo_upper:
                params = {
                    clave: unquote(valor)
                    for clave, valor in coincidencia.groupdict().items()
                }
                return entrada.handler, params, None
            metodos_coincidentes.append(entrada.metodo)

        if metodos_coincidentes:
            return None, {}, sorted(set(metodos_coincidentes))
        return None, {}, None

