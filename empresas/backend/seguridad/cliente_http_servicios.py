import os
from urllib.parse import quote
import requests
from dotenv import load_dotenv
from modelos import (
    ExcepcionDominio,
    ExcepcionNoAutorizado,
    ExcepcionAccesoProhibido,
)
from seguridad.autenticacion import consultar_agw_usuarios

load_dotenv()


class ClienteHttpServicios:
    def __init__(self):
        self._url_agw_usuarios = os.getenv(
            "URL_BASE_AGW_USUARIOS", "http://127.0.0.1:8000"
        ).rstrip("/")
        self._url_ms_empresas = os.getenv(
            "URL_BASE_MS_EMPRESAS", "http://127.0.0.1:3000"
        ).rstrip("/")

    def _cabecera_autorizacion(self, token_sesion: str) -> str:
        token_limpio = str(token_sesion or "").strip()
        if token_limpio.lower().startswith("bearer "):
            token_limpio = token_limpio[7:].strip()
        return f"Bearer {quote(token_limpio, safe='.')}"

    def _ejecutar_peticion_json(
        self,
        url_destino: str,
        metodo_http: str = "POST",
        cuerpo_datos: dict | None = None,
        cabeceras_extra: dict | None = None,
    ) -> tuple[int, dict]:
        cabeceras = {"Content-Type": "application/json; charset=utf-8"}
        if cabeceras_extra:
            cabeceras.update(cabeceras_extra)

        try:
            respuesta = requests.request(
                method=metodo_http,
                url=url_destino,
                json=cuerpo_datos,
                headers=cabeceras,
                timeout=5,
            )
            try:
                datos_respuesta = respuesta.json() if respuesta.content else {}
            except ValueError:
                datos_respuesta = {"error": respuesta.text}
            return respuesta.status_code, datos_respuesta
        except requests.RequestException as error_red:
            raise ExcepcionDominio(
                f"Fallo de comunicacion con servicio externo ({url_destino}): {error_red}",
                codigo_http=502,
            )

    def verificar_autorizacion_usuario_agw(
        self,
        token_sesion: str,
        nit_empresa: str = "",
        modulo: str = "empresas",
    ) -> dict:
        if not token_sesion:
            raise ExcepcionNoAutorizado(
                "Token de autorizacion ausente en la peticion."
            )

        respuesta = consultar_agw_usuarios(
            token=token_sesion,
            modulo=modulo,
            nit=nit_empresa,
        )

        if not respuesta.get("ok"):
            codigo = int(respuesta.get("codigo", 401))
            mensaje = respuesta.get("error", "No fue posible validar la identidad en el AGW.")
            if codigo == 401:
                raise ExcepcionNoAutorizado(mensaje)
            if codigo == 403:
                raise ExcepcionAccesoProhibido(mensaje)
            raise ExcepcionDominio(mensaje, codigo_http=codigo)

        return respuesta

    def vincular_usuario_creador_en_agw(
        self,
        token_sesion: str,
        id_usuario_empresa: str,
        id_usuario: str,
        nit: str,
        rol: str,
    ) -> dict:
        codigo, respuesta = self._ejecutar_peticion_json(
            url_destino=f"{self._url_agw_usuarios}/usuarios/vincular-empresa",
            metodo_http="POST",
            cuerpo_datos={
                "id_usuario_empresa": id_usuario_empresa,
                "id_usuario": id_usuario,
                "nit": nit,
                "rol": rol,
            },
            cabeceras_extra={
                "Authorization": self._cabecera_autorizacion(token_sesion)
            },
        )
        return {"codigo": codigo, "respuesta": respuesta}

    def consultar_empresa_remota(self, token_sesion: str, nit: str) -> dict:
        codigo, respuesta = self._ejecutar_peticion_json(
            url_destino=f"{self._url_ms_empresas}/api/v1/empresas/{nit}",
            metodo_http="GET",
            cabeceras_extra={
                "Authorization": self._cabecera_autorizacion(token_sesion),
                "X-Company-NIT": nit,
            },
        )
        if codigo != 200:
            raise ExcepcionDominio(
                respuesta.get("error", f"No fue posible validar la empresa con NIT {nit}."),
                codigo_http=codigo,
            )
        return respuesta

    def notificar_bloqueo_apertura_empresa(self, token_sesion: str, nit: str) -> dict:
        codigo, respuesta = self._ejecutar_peticion_json(
            url_destino=f"{self._url_ms_empresas}/api/v1/empresas/{nit}/bloqueo-apertura",
            metodo_http="PATCH",
            cuerpo_datos={"apertura_bloqueada": 1},
            cabeceras_extra={
                "Authorization": self._cabecera_autorizacion(token_sesion),
                "X-Company-NIT": nit,
            },
        )
        if codigo != 200:
            raise ExcepcionDominio(
                respuesta.get("error", "Error al bloquear la apertura en el servicio de empresas."),
                codigo_http=codigo,
            )
        return respuesta