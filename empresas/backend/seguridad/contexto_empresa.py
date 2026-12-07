from modelos import ExcepcionAccesoProhibido, ExcepcionDominio
from seguridad.cliente_http_servicios import ClienteHttpServicios


def exigir_rol_contador(sesion: dict, por_empresa: bool = False) -> dict:
    clave_rol = "rol_en_empresa" if por_empresa else "rol"
    if str(sesion.get(clave_rol, "")).strip().upper() != "CONTADOR":
        raise ExcepcionAccesoProhibido(
            "Solo el rol CONTADOR puede crear, editar o eliminar empresas."
        )
    return sesion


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
