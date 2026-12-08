from compras.modelos import (
    ESTADOS_PROVEEDOR,
    ProveedorModelo,
    validar_cambios_proveedor,
)
from compras.repositorios.proveedor_repositorio import (
    actualizar_proveedor,
    cambiar_estado_proveedor,
    crear_proveedor,
    listar_proveedores,
    obtener_proveedor_por_documento,
)
from compras.repositorios.referencias_repo import listar_ciudades_dane
from compras.seguridad import (
    capturar_errores_compras,
    exigir_rol_contador,
    exigir_sesion_agw,
    registro_pertenece_a_empresa,
    resolver_nit_sesion,
)
from compras.validadores import validar_enum, validar_texto_obligatorio


@exigir_sesion_agw("compras")
@capturar_errores_compras
def crear_proveedor_servicio(sesion_agw: dict, datos: dict) -> dict:
    if not isinstance(datos, dict):
        return {"ok": False, "codigo": 400, "error": "Datos de proveedor invalidos."}

    razon_social = datos.get("razon_social_socidades") or datos.get("razon_social_sociedades")
    nit_empresa, error_nit = resolver_nit_sesion(sesion_agw, datos.get("nit_empresa"))
    if error_nit:
        return error_nit
    proveedor = ProveedorModelo(
        tipo_documento=datos.get("tipo_documento"),
        numero_documento=datos.get("numero_documento"),
        nit_empresa=nit_empresa,
        nombre_empresa_proveedor=datos.get("nombre_empresa_proveedor"),
        razon_social_socidades=razon_social,
        regimen_fiscal_tributario=datos.get("regimen_fiscal_tributario"),
        pais=datos.get("pais"),
        departamento=datos.get("departamento"),
        ciudad=datos.get("ciudad"),
        codigo_dane=datos.get("codigo_dane"),
        direccion=datos.get("direccion"),
        telefono=datos.get("telefono"),
        email=datos.get("email"),
        tipo_entidad_pago=datos.get("tipo_entidad_pago"),
        nombre_banco=datos.get("nombre_banco"),
        tipo_cuenta=datos.get("tipo_cuenta"),
        numero_cuenta=datos.get("numero_cuenta"),
        titular_cuenta=datos.get("titular_cuenta"),
        nombre_representante_legal=datos.get("nombre_representante_legal"),
        telefono_rprtte_legal=datos.get("telefono_rprtte_legal"),
        estado_proveedor=datos.get("estado_proveedor", "ACTIVO"),
        autorizado_por=sesion_agw["autorizado_por"],
    )

    if obtener_proveedor_por_documento(proveedor.numero_documento):
        return {
            "ok": False,
            "codigo": 409,
            "error": f"Ya existe un proveedor con numero_documento '{proveedor.numero_documento}'.",
        }

    crear_proveedor(proveedor)
    return {
        "ok": True,
        "codigo": 201,
        "mensaje": "Proveedor creado exitosamente.",
        "numero_documento": proveedor.numero_documento,
    }


@exigir_sesion_agw("compras")
@capturar_errores_compras
def listar_proveedores_servicio(sesion_agw: dict, filtros: dict | None = None) -> dict:
    params = filtros if isinstance(filtros, dict) else {}
    kwargs_extra = {}
    nit_empresa, error_nit = resolver_nit_sesion(sesion_agw, params.get("nit_empresa"))
    if error_nit:
        return error_nit
    if nit_empresa:
        kwargs_extra["nit_empresa"] = nit_empresa
    if params.get("ciudad"):
        kwargs_extra["ciudad"] = params.get("ciudad")
    if params.get("tipo"):
        kwargs_extra["tipo"] = params.get("tipo")
    proveedores = listar_proveedores(
        estado=params.get("estado"),
        busqueda=params.get("busqueda"),
        limite=params.get("limite", 50),
        desplazamiento=params.get("desplazamiento", 0),
        **kwargs_extra,
    )
    return {"ok": True, "codigo": 200, "total": len(proveedores), "proveedores": proveedores}


@exigir_sesion_agw("compras")
@capturar_errores_compras
def listar_ciudades_proveedores_servicio(sesion_agw: dict, filtros: dict | None = None) -> dict:
    params = filtros if isinstance(filtros, dict) else {}
    ciudades = listar_ciudades_dane(
        busqueda=params.get("busqueda"),
        limite=params.get("limite", 300),
    )
    return {"ok": True, "codigo": 200, "total": len(ciudades), "ciudades": ciudades}


@exigir_sesion_agw("compras")
@capturar_errores_compras
def obtener_proveedor_servicio(sesion_agw: dict, numero_documento: str) -> dict:
    doc = validar_texto_obligatorio(numero_documento, "numero_documento", 1, 15)
    proveedor = obtener_proveedor_por_documento(doc)
    if not proveedor or not registro_pertenece_a_empresa(proveedor, sesion_agw):
        return {"ok": False, "codigo": 404, "error": "Proveedor no encontrado."}
    return {"ok": True, "codigo": 200, "proveedor": proveedor}


@exigir_sesion_agw("compras")
@capturar_errores_compras
def actualizar_proveedor_servicio(
    sesion_agw: dict, numero_documento: str, datos: dict
) -> dict:
    error_rol = exigir_rol_contador(sesion_agw)
    if error_rol:
        return error_rol
    if not isinstance(datos, dict):
        return {"ok": False, "codigo": 400, "error": "Datos de actualizacion invalidos."}

    doc = validar_texto_obligatorio(numero_documento, "numero_documento", 1, 15)
    existente = obtener_proveedor_por_documento(doc)
    if not existente or not registro_pertenece_a_empresa(existente, sesion_agw):
        return {"ok": False, "codigo": 404, "error": "Proveedor no encontrado."}

    cambios = validar_cambios_proveedor(datos)
    actualizar_proveedor(doc, cambios, sesion_agw["autorizado_por"])
    return {
        "ok": True,
        "codigo": 200,
        "mensaje": "Proveedor actualizado exitosamente.",
        "numero_documento": doc,
    }


@exigir_sesion_agw("compras")
@capturar_errores_compras
def cambiar_estado_proveedor_servicio(
    sesion_agw: dict, numero_documento: str, datos: dict
) -> dict:
    error_rol = exigir_rol_contador(sesion_agw)
    if error_rol:
        return error_rol
    if not isinstance(datos, dict):
        return {"ok": False, "codigo": 400, "error": "Datos de estado invalidos."}

    doc = validar_texto_obligatorio(numero_documento, "numero_documento", 1, 15)
    existente = obtener_proveedor_por_documento(doc)
    if not existente or not registro_pertenece_a_empresa(existente, sesion_agw):
        return {"ok": False, "codigo": 404, "error": "Proveedor no encontrado."}
    estado_bruto = datos.get("estado_proveedor") or datos.get("estado")
    nuevo_estado = validar_enum(estado_bruto, "estado_proveedor", ESTADOS_PROVEEDOR)

    if not cambiar_estado_proveedor(doc, nuevo_estado, sesion_agw["autorizado_por"]):
        return {"ok": False, "codigo": 404, "error": "Proveedor no encontrado."}

    return {
        "ok": True,
        "codigo": 200,
        "mensaje": f"Estado del proveedor actualizado a {nuevo_estado}.",
        "numero_documento": doc,
        "estado_proveedor": nuevo_estado,
    }

