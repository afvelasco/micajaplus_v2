from decimal import Decimal
from compras.modelos import (
    AbonoCreditoCompraModelo,
    CompraModelo,
    ESTADOS_COMPRA,
    ElementoFacturaCompraModelo,
)
from compras.repositorios.catalogo_compra_repositorio import (
    obtener_producto_compra_por_id,
)
from compras.repositorios.factura_compra_repositorio import (
    listar_compras,
    obtener_compra_por_id,
    registrar_abono_credito,
    registrar_compra_con_elementos,
)
from compras.repositorios.proveedor_repositorio import (
    obtener_proveedor_por_documento,
)
from compras.repositorios.referencias_repo import (
    existe_empresa_activa,
    existe_subcuenta_puc,
)
from compras.seguridad import capturar_errores_compras, exigir_sesion_agw
from compras.servicios.puc_validacion import validar_cuenta_con_subcuenta
from compras.validadores import validar_enum, validar_fecha, validar_texto_obligatorio


def _construir_elementos(
    elementos_crudos: object,
    id_compra: str,
    proveedor_documento: str,
    autorizado_por: str,
) -> tuple[list[ElementoFacturaCompraModelo], dict | None]:
    if not isinstance(elementos_crudos, list) or not elementos_crudos:
        raise ValueError("La compra debe incluir una lista no vacia en 'elementos'.")

    modelos: list[ElementoFacturaCompraModelo] = []
    for indice, elem in enumerate(elementos_crudos, start=1):
        if not isinstance(elem, dict):
            raise ValueError(f"El elemento #{indice} debe ser un objeto JSON.")

        modelo = ElementoFacturaCompraModelo(
            id_elemento_factura=elem.get("id_elemento_factura"),
            id_compra=id_compra,
            proveedor_documento=proveedor_documento,
            id_codigo_item=elem.get("id_codigo_item"),
            id_iva=elem.get("id_iva"),
            porcentaje_iva_aplicado=elem.get("porcentaje_iva_aplicado"),
            subcuenta=elem.get("subcuenta"),
            cantidad_item=elem.get("cantidad_item"),
            valor_unitario=elem.get("valor_unitario"),
            descripcion_compra=elem.get("descripcion_compra"),
            valor_bruto=elem.get("valor_bruto"),
            valor_neto=elem.get("valor_neto"),
            autorizado_por=autorizado_por,
        )
        item = obtener_producto_compra_por_id(modelo.id_codigo_item)
        if not item:
            return [], {"ok": False, "codigo": 404, "error": f"El item '{modelo.id_codigo_item}' no existe."}
        if item.get("proveedor_documento") != proveedor_documento:
            return [], {
                "ok": False,
                "codigo": 400,
                "error": f"El item '{modelo.id_codigo_item}' pertenece a otro proveedor.",
            }
        if modelo.subcuenta is not None and not existe_subcuenta_puc(modelo.subcuenta):
            return [], {
                "ok": False,
                "codigo": 404,
                "error": f"La subcuenta PUC '{modelo.subcuenta}' no existe o esta INACTIVA.",
            }
        error_cuenta = validar_cuenta_con_subcuenta(elem.get("codigo_cuenta"), modelo.subcuenta)
        if error_cuenta:
            return [], error_cuenta
        modelos.append(modelo)

    return modelos, None


def _validar_cabecera_compra(id_compra: str, nit_empresa: str, proveedor_doc: str) -> dict | None:
    if obtener_compra_por_id(id_compra):
        return {"ok": False, "codigo": 409, "error": f"La compra '{id_compra}' ya existe."}
    if not existe_empresa_activa(nit_empresa):
        return {"ok": False, "codigo": 404, "error": f"Empresa '{nit_empresa}' no existe o esta INACTIVA."}

    proveedor = obtener_proveedor_por_documento(proveedor_doc)
    if not proveedor:
        return {"ok": False, "codigo": 404, "error": f"El proveedor '{proveedor_doc}' no existe."}
    if proveedor.get("estado_proveedor") != "ACTIVO":
        return {"ok": False, "codigo": 409, "error": f"El proveedor '{proveedor_doc}' esta INACTIVO."}
    return None


@exigir_sesion_agw("compras")
@capturar_errores_compras
def registrar_compra_servicio(sesion_agw: dict, datos: dict) -> dict:
    if not isinstance(datos, dict):
        return {"ok": False, "codigo": 400, "error": "Datos de compra invalidos."}

    nit_empresa = validar_texto_obligatorio(datos.get("nit_empresa"), "nit_empresa", 1, 11)
    id_compra = validar_texto_obligatorio(datos.get("id_compra"), "id_compra", 1, 9)
    proveedor_doc = validar_texto_obligatorio(
        datos.get("proveedor_documento"), "proveedor_documento", 1, 15
    )

    error_cabecera = _validar_cabecera_compra(id_compra, nit_empresa, proveedor_doc)
    if error_cabecera:
        return error_cabecera

    elementos, error_elementos = _construir_elementos(
        datos.get("elementos"), id_compra, proveedor_doc, sesion_agw["autorizado_por"]
    )
    if error_elementos:
        return error_elementos

    compra = CompraModelo(
        id_compra=id_compra,
        nit_empresa=nit_empresa,
        proveedor_documento=proveedor_doc,
        subcuenta=datos.get("subcuenta"),
        fecha_emision=datos.get("fecha_emision"),
        fecha_vencimiento=datos.get("fecha_vencimiento"),
        forma_pago=datos.get("forma_pago"),
        monto_prod_iva=datos.get("monto_prod_iva"),
        monto_prod_retencion=datos.get("monto_prod_retencion"),
        total_pagado=datos.get("total_pagado"),
        metodo_pago=datos.get("metodo_pago"),
        saldo_credito_pagado=datos.get("saldo_credito_pagado"),
        elementos=tuple(elementos),
        autorizado_por=sesion_agw["autorizado_por"],
    )
    if compra.subcuenta is not None and not existe_subcuenta_puc(compra.subcuenta):
        return {"ok": False, "codigo": 404, "error": f"La subcuenta PUC '{compra.subcuenta}' no existe."}
    error_cuenta = validar_cuenta_con_subcuenta(datos.get("codigo_cuenta"), compra.subcuenta)
    if error_cuenta:
        return error_cuenta

    registrar_compra_con_elementos(compra)
    return {
        "ok": True,
        "codigo": 201,
        "mensaje": "Compra registrada exitosamente.",
        "id_compra": compra.id_compra,
        "total_elementos": len(compra.elementos),
    }


@exigir_sesion_agw("compras")
@capturar_errores_compras
def listar_compras_servicio(sesion_agw: dict, filtros: dict | None = None) -> dict:
    params = filtros if isinstance(filtros, dict) else {}
    estado = validar_enum(params.get("estado"), "estado", ESTADOS_COMPRA, obligatorio=False)
    fecha_desde = validar_fecha(params.get("fecha_desde"), "fecha_desde", obligatorio=False)
    fecha_hasta = validar_fecha(params.get("fecha_hasta"), "fecha_hasta", obligatorio=False)
    if fecha_desde and fecha_hasta and fecha_hasta < fecha_desde:
        return {"ok": False, "codigo": 400, "error": "fecha_hasta no puede ser anterior a fecha_desde."}

    kwargs_extra = {}
    if params.get("tipo"):
        kwargs_extra["tipo"] = params.get("tipo")
    if params.get("ciudad"):
        kwargs_extra["ciudad"] = params.get("ciudad")

    nit_empresa = str(params.get("nit_empresa") or sesion_agw.get("nit_autorizado") or "").strip()

    compras = listar_compras(
        nit_empresa=nit_empresa,
        proveedor_documento=params.get("proveedor_documento"),
        forma_pago=params.get("forma_pago"),
        estado=estado,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
        limite=params.get("limite", 50),
        desplazamiento=params.get("desplazamiento", 0),
        **kwargs_extra,
    )
    return {"ok": True, "codigo": 200, "total": len(compras), "compras": compras}


@exigir_sesion_agw("compras")
@capturar_errores_compras
def obtener_compra_servicio(sesion_agw: dict, id_compra: str) -> dict:
    id_limpio = validar_texto_obligatorio(id_compra, "id_compra", 1, 9)
    compra = obtener_compra_por_id(id_limpio)
    if not compra:
        return {"ok": False, "codigo": 404, "error": "Compra no encontrada."}
    return {"ok": True, "codigo": 200, "compra": compra}


@exigir_sesion_agw("compras")
@capturar_errores_compras
def registrar_abono_compra_servicio(
    sesion_agw: dict, id_compra: str, datos: dict
) -> dict:
    if not isinstance(datos, dict):
        return {"ok": False, "codigo": 400, "error": "Datos de abono invalidos."}

    id_limpio = validar_texto_obligatorio(id_compra, "id_compra", 1, 9)
    compra = obtener_compra_por_id(id_limpio)
    if not compra:
        return {"ok": False, "codigo": 404, "error": "Compra no encontrada."}
    if compra.get("forma_pago") != "CREDITO":
        return {"ok": False, "codigo": 400, "error": "Solo se admiten abonos en compras a CREDITO."}

    abono = AbonoCreditoCompraModelo(
        id_compra=id_limpio,
        monto_abono=datos.get("monto_abono"),
        metodo_pago=datos.get("metodo_pago"),
        autorizado_por=sesion_agw["autorizado_por"],
    )
    total = Decimal(str(compra["total_pagado"]))
    pagado = Decimal(str(compra["saldo_credito_pagado"]))
    nuevo_saldo = (pagado + abono.monto_abono).quantize(Decimal("0.01"))
    if nuevo_saldo > total:
        return {"ok": False, "codigo": 400, "error": f"El abono excede el saldo pendiente ({total - pagado})."}

    registrar_abono_credito(id_limpio, nuevo_saldo, abono.metodo_pago, abono.autorizado_por)
    return {
        "ok": True,
        "codigo": 200,
        "mensaje": "Abono registrado exitosamente.",
        "id_compra": id_limpio,
        "saldo_credito_pagado": nuevo_saldo,
        "saldo_pendiente": (total - nuevo_saldo).quantize(Decimal("0.01")),
    }

