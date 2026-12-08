from compras.modelos import NotaContableCompraModelo
from compras.repositorios.factura_compra_repositorio import obtener_compra_por_id
from compras.repositorios.nota_contable_repositorio import (
    listar_notas_por_compra,
    obtener_nota_contable_por_id,
    registrar_nota_contable_compra,
)
from compras.seguridad import (
    capturar_errores_compras,
    exigir_rol_contador,
    exigir_sesion_agw,
    registro_pertenece_a_empresa,
)
from compras.validadores import validar_texto_obligatorio


def _compra_de_la_empresa(id_compra: str, sesion_agw: dict) -> dict | None:
    compra = obtener_compra_por_id(id_compra)
    if not compra or not registro_pertenece_a_empresa(compra, sesion_agw):
        return None
    return compra


@exigir_sesion_agw("compras")
@capturar_errores_compras
def registrar_nota_contable_compra_servicio(sesion_agw: dict, datos: dict) -> dict:
    error_rol = exigir_rol_contador(sesion_agw)
    if error_rol:
        return error_rol
    if not isinstance(datos, dict):
        return {"ok": False, "codigo": 400, "error": "Datos de nota contable invalidos."}

    nota = NotaContableCompraModelo(
        id_nota=datos.get("id_nota"),
        id_compra=datos.get("id_compra"),
        tipo_nota=datos.get("tipo_nota"),
        valor_modificacion=datos.get("valor_modificacion"),
        fecha=datos.get("fecha"),
        autorizado_por=sesion_agw["autorizado_por"],
    )

    if not _compra_de_la_empresa(nota.id_compra, sesion_agw):
        return {"ok": False, "codigo": 404, "error": "Compra asociada no encontrada."}
    if obtener_nota_contable_por_id(nota.id_nota):
        return {"ok": False, "codigo": 409, "error": f"La nota contable '{nota.id_nota}' ya existe."}

    registrar_nota_contable_compra(nota)
    return {
        "ok": True,
        "codigo": 201,
        "mensaje": "Nota contable de compra registrada exitosamente.",
        "id_nota": nota.id_nota,
        "id_compra": nota.id_compra,
    }


@exigir_sesion_agw("compras")
@capturar_errores_compras
def listar_notas_compra_servicio(sesion_agw: dict, id_compra: str) -> dict:
    id_limpio = validar_texto_obligatorio(id_compra, "id_compra", 1, 9)
    if not _compra_de_la_empresa(id_limpio, sesion_agw):
        return {"ok": False, "codigo": 404, "error": "Compra no encontrada."}

    notas = listar_notas_por_compra(id_limpio)
    return {"ok": True, "codigo": 200, "total": len(notas), "notas_contables": notas}


@exigir_sesion_agw("compras")
@capturar_errores_compras
def obtener_nota_contable_servicio(sesion_agw: dict, id_nota: str) -> dict:
    id_limpio = validar_texto_obligatorio(id_nota, "id_nota", 1, 9)
    nota = obtener_nota_contable_por_id(id_limpio)
    if not nota or not nota.get("id_compra"):
        return {"ok": False, "codigo": 404, "error": "Nota contable de compra no encontrada."}
    if not _compra_de_la_empresa(nota["id_compra"], sesion_agw):
        return {"ok": False, "codigo": 404, "error": "Nota contable de compra no encontrada."}

    return {"ok": True, "codigo": 200, "nota_contable": nota}

