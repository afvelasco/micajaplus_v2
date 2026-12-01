from modelos import ExcepcionDominio
from seguridad.cliente_http_servicios import ClienteHttpServicios


def exigir_contexto_empresa(
    cliente_http: ClienteHttpServicios,
    token: str,
    nit_header: str,
    modulo: str,
) -> dict:
    nit = str(nit_header or "").strip()
    if not nit:
        raise ExcepcionDominio(
            "Acceso bloqueado: debe seleccionar una empresa activa antes de operar.",
            400,
        )
    if not str(modulo or "").strip():
        raise ExcepcionDominio("El módulo de autorización es obligatorio.")

    return cliente_http.verificar_autorizacion_usuario_agw(
        token,
        nit,
        modulo=modulo.strip(),
    )
