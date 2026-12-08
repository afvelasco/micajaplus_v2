import secrets
from mysql.connector import Error as MySQLError
from configuracion.auditoria import registrar_auditoria
from seguridad import (
    generar_hash_contrasena,
    validar_politica_contrasena,
    revocar_sesiones_usuario,
    proteger_inicio_modulo
)
from modelos import UsuarioModelo, UsuarioEmpresaModelo
from repositorios import (
    obtener_por_id,
    obtener_por_correo,
    obtener_por_identificacion,
    crear_usuario,
    cambiar_estado_usuario,
    asignar_usuario_a_empresa,
    verificar_vinculo_activo,
    es_creador_empresa_sin_vinculos,
    obtener_asignacion_por_id,
    cambiar_estado_asignacion
)


def _contador_activo_en_bd(id_usuario: str) -> bool:
    usuario_bd = obtener_por_id(id_usuario)
    if not usuario_bd:
        return False
    estado = str(usuario_bd.get("estado") or "").strip().upper()
    rol = str(usuario_bd.get("rol") or "").strip().upper()
    return estado == "ACTIVO" and rol == "CONTADOR"


def _generar_id_usuario_unico() -> str:
    for _ in range(25):
        candidato = f"USU{secrets.randbelow(1_000_000):06d}"
        if not obtener_por_id(candidato):
            return candidato
    raise RuntimeError("No fue posible generar un identificador de usuario único.")


@proteger_inicio_modulo("usuarios", verificar_usuario_activo=_contador_activo_en_bd)
def registrar_nuevo_usuario(sesion: dict, datos: dict) -> dict:
    if not isinstance(datos, dict):
        return {"ok": False, "codigo": 400, "error": "Datos de usuario invalidos."}

    try:
        id_usuario = str(datos.get("id_usuario") or "").strip() or _generar_id_usuario_unico()
        correo = str(datos.get("correo_electronico", "")).strip().lower()
        identificacion = str(datos.get("identificacion", "")).strip()
        contrasena_plana = str(datos.get("contrasena", ""))
        rol_nuevo = str(datos.get("rol", "")).strip().upper()

        if rol_nuevo == "CONTADOR":
            registrar_auditoria(
                "CREAR_USUARIO",
                actor=sesion["autorizado_por"],
                objetivo=identificacion,
                resultado="DENEGADO",
                detalle="Intento de crear rol CONTADOR",
            )
            return {
                "ok": False,
                "codigo": 403,
                "error": "Un contador no puede crear otro usuario con rol Contador."
            }

        validar_politica_contrasena(contrasena_plana)

        if obtener_por_id(id_usuario):
            return {"ok": False, "codigo": 409, "error": f"El id_usuario '{id_usuario}' ya existe."}
        if obtener_por_correo(correo):
            return {"ok": False, "codigo": 409, "error": "El correo electronico ya esta registrado."}
        if obtener_por_identificacion(identificacion):
            return {"ok": False, "codigo": 409, "error": "La identificacion ya esta registrada."}

        hash_seguro = generar_hash_contrasena(contrasena_plana)

        nuevo_usuario = UsuarioModelo(
            id_usuario=id_usuario,
            nombre=str(datos.get("nombre", "")),
            identificacion=identificacion,
            correo_electronico=correo,
            contrasena=hash_seguro,
            rol=rol_nuevo,
            estado="ACTIVO",
            autorizado_por=sesion["autorizado_por"]
        )

        crear_usuario(nuevo_usuario)
        registrar_auditoria(
            "CREAR_USUARIO",
            actor=sesion["autorizado_por"],
            objetivo=nuevo_usuario.id_usuario,
            resultado="OK",
            detalle=f"rol={nuevo_usuario.rol}",
        )
        return {
            "ok": True,
            "codigo": 201,
            "mensaje": "Usuario creado exitosamente.",
            "id_usuario": nuevo_usuario.id_usuario
        }

    except ValueError as err:
        return {"ok": False, "codigo": 400, "error": str(err)}
    except MySQLError as err:
        if getattr(err, "errno", None) == 1062:
            return {
                "ok": False,
                "codigo": 409,
                "error": "Ya existe un usuario con esa identificación, correo o identificador."
            }
        return {"ok": False, "codigo": 500, "error": "No fue posible completar la solicitud. Inténtalo nuevamente."}


@proteger_inicio_modulo("usuarios", verificar_usuario_activo=_contador_activo_en_bd)
def vincular_usuario_empresa(sesion: dict, datos: dict) -> dict:
    if not isinstance(datos, dict):
        return {"ok": False, "codigo": 400, "error": "Datos de asignacion invalidos."}

    try:
        id_usuario_empresa = str(datos.get("id_usuario_empresa", "")).strip()
        id_usuario = str(datos.get("id_usuario", "")).strip()
        nit = str(datos.get("nit", "")).strip()

        es_autovinculo_inicial = (
            id_usuario == sesion["id_usuario"]
            and es_creador_empresa_sin_vinculos(nit, sesion["autorizado_por"])
        )
        if not es_autovinculo_inicial and not verificar_vinculo_activo(sesion["id_usuario"], nit):
            registrar_auditoria(
                "VINCULAR_EMPRESA",
                actor=sesion["autorizado_por"],
                objetivo=f"{id_usuario}@{nit}",
                resultado="DENEGADO",
            )
            return {
                "ok": False,
                "codigo": 403,
                "error": "No tiene autorizacion activa sobre la empresa indicada."
            }

        usuario_objetivo = obtener_por_id(id_usuario)
        if not usuario_objetivo:
            return {"ok": False, "codigo": 404, "error": "El id_usuario que intenta vincular no existe."}

        if str(usuario_objetivo.get("estado") or "").strip().upper() != "ACTIVO":
            return {"ok": False, "codigo": 400, "error": "No se puede vincular un usuario inactivo."}

        rol_servidor = str(usuario_objetivo.get("rol") or "").strip().upper()

        nueva_asignacion = UsuarioEmpresaModelo(
            id_usuario_empresa=id_usuario_empresa,
            id_usuario=id_usuario,
            nit=nit,
            rol=rol_servidor,
            estado="ACTIVO"
        )

        asignar_usuario_a_empresa(nueva_asignacion)
        registrar_auditoria(
            "VINCULAR_EMPRESA",
            actor=sesion["autorizado_por"],
            objetivo=f"{id_usuario}@{nit}",
            resultado="OK",
            detalle=f"id_vinculo={nueva_asignacion.id_usuario_empresa}, rol={rol_servidor}",
        )
        return {
            "ok": True,
            "codigo": 201,
            "mensaje": "Usuario vinculado a la empresa exitosamente.",
            "id_usuario_empresa": nueva_asignacion.id_usuario_empresa
        }

    except ValueError as err:
        return {"ok": False, "codigo": 400, "error": str(err)}
    except MySQLError:
        return {
            "ok": False,
            "codigo": 409,
            "error": "No fue posible completar la vinculacion. Verifica los datos e intentalo nuevamente."
        }


@proteger_inicio_modulo("usuarios", verificar_usuario_activo=_contador_activo_en_bd)
def modificar_estado_usuario(sesion: dict, datos: dict) -> dict:
    if not isinstance(datos, dict):
        return {"ok": False, "codigo": 400, "error": "Datos invalidos."}

    try:
        id_objetivo = str(datos.get("id_usuario", "")).strip()
        nuevo_estado = str(datos.get("estado", "")).strip().upper()

        if id_objetivo == sesion["id_usuario"] and nuevo_estado == "INACTIVO":
            return {"ok": False, "codigo": 400, "error": "No puede desactivar su propia cuenta activa."}

        exito = cambiar_estado_usuario(id_objetivo, nuevo_estado, sesion["autorizado_por"])
        if not exito:
            return {"ok": False, "codigo": 404, "error": "Usuario no encontrado."}

        if nuevo_estado == "INACTIVO":
            revocar_sesiones_usuario(id_objetivo)

        registrar_auditoria(
            "CAMBIAR_ESTADO_USUARIO",
            actor=sesion["autorizado_por"],
            objetivo=id_objetivo,
            resultado="OK",
            detalle=f"estado={nuevo_estado}",
        )
        return {"ok": True, "codigo": 200, "mensaje": f"Estado actualizado a {nuevo_estado}."}
    except ValueError as err:
        return {"ok": False, "codigo": 400, "error": str(err)}


@proteger_inicio_modulo("usuarios", verificar_usuario_activo=_contador_activo_en_bd)
def modificar_estado_vinculo_empresa(sesion: dict, datos: dict) -> dict:
    if not isinstance(datos, dict):
        return {"ok": False, "codigo": 400, "error": "Datos invalidos."}

    try:
        id_vinculo = str(datos.get("id_usuario_empresa", "")).strip()
        nuevo_estado = str(datos.get("estado", "")).strip().upper()

        vinculo = obtener_asignacion_por_id(id_vinculo)
        if not vinculo:
            return {"ok": False, "codigo": 404, "error": "Asignacion usuario-empresa no encontrada."}

        if not verificar_vinculo_activo(sesion["id_usuario"], str(vinculo["nit"])):
            return {
                "ok": False,
                "codigo": 403,
                "error": "No tiene autorizacion activa sobre la empresa de esta asignacion."
            }

        exito = cambiar_estado_asignacion(id_vinculo, nuevo_estado)
        if not exito:
            return {"ok": False, "codigo": 404, "error": "Asignacion usuario-empresa no encontrada."}

        registrar_auditoria(
            "CAMBIAR_ESTADO_VINCULO",
            actor=sesion["autorizado_por"],
            objetivo=id_vinculo,
            resultado="OK",
            detalle=f"nit={vinculo['nit']}, estado={nuevo_estado}",
        )
        return {"ok": True, "codigo": 200, "mensaje": f"Asignacion actualizada a {nuevo_estado}."}
    except ValueError as err:
        return {"ok": False, "codigo": 400, "error": str(err)}