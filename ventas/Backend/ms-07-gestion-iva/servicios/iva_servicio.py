from datetime import date
from decimal import Decimal, ROUND_HALF_UP
import traceback
from mysql.connector import Error as MySQLError
from seguridad import proteger_inicio_modulo
from modelos import IvaModelo
from repositorios import (
    generar_siguiente_id_iva,
    obtener_por_id,
    listar_ivas,
    crear_iva,
    cambiar_estado_iva
)


def _parsear_fecha_opcional(valor: str | date | None) -> date | None:
    if valor is None or (isinstance(valor, str) and not valor.strip()):
        return None
    if isinstance(valor, date):
        return valor
    try:
        return date.fromisoformat(str(valor).strip())
    except ValueError as err:
        raise ValueError("El parametro 'fecha' debe tener formato YYYY-MM-DD.") from err


def _serializar_iva(fila: dict, fecha_ref: date | None = None) -> dict:
    porcentaje = Decimal(str(fila["porcentaje"])).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    factor_decimal = (porcentaje / Decimal("100")).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)

    inicio = fila.get("fecha_inicio_vigencia")
    fin = fila.get("fecha_fin_vigencia")
    referencia = fecha_ref or date.today()

    inicio_dt = date.fromisoformat(inicio) if isinstance(inicio, str) else inicio
    fin_dt = date.fromisoformat(fin) if isinstance(fin, str) else fin

    en_rango = bool(inicio_dt and inicio_dt <= referencia and (fin_dt is None or fin_dt >= referencia))
    vigente_hoy = (fila.get("estado") == "ACTIVO") and en_rango

    return {
        "id_iva": fila["id_iva"],
        "nombre": fila["nombre"],
        "porcentaje": str(porcentaje),
        "porcentaje_numerico": float(porcentaje),
        "porcentaje_iva_aplicado": str(porcentaje),
        "factor_decimal": str(factor_decimal),
        "fecha_inicio_vigencia": inicio_dt.isoformat() if inicio_dt else None,
        "fecha_fin_vigencia": fin_dt.isoformat() if fin_dt else None,
        "estado": fila["estado"],
        "vigente_hoy": vigente_hoy,
        "marca_tiempo": str(fila["marca_tiempo"]),
        "autorizado_por": fila["autorizado_por"]
    }


@proteger_inicio_modulo("iva_lectura")
def listar_catalogo_iva(sesion: dict, filtros: dict | None = None) -> dict:
    params = filtros if isinstance(filtros, dict) else {}
    solo_activos = bool(params.get("solo_activos", False))
    solo_vigentes = bool(params.get("solo_vigentes", False))
    estado = params.get("estado")

    try:
        fecha_ref = _parsear_fecha_opcional(params.get("fecha"))
        filas = listar_ivas(
            solo_activos=solo_activos,
            solo_vigentes=solo_vigentes,
            estado=str(estado) if estado else None,
            fecha_referencia=fecha_ref
        )
        registros = [_serializar_iva(f, fecha_ref=fecha_ref) for f in filas]
        return {
            "ok": True,
            "codigo": 200,
            "alcance": "GLOBAL",
            "puede_administrar": sesion["rol"] == "CONTADOR",
            "total": len(registros),
            "ivas": registros
        }
    except ValueError as err:
        return {"ok": False, "codigo": 400, "error": str(err)}
    except MySQLError:
        traceback.print_exc()
        return {
            "ok": False,
            "codigo": 500,
            "error": "No fue posible consultar el catalogo de IVA. Intentalo nuevamente."
        }


@proteger_inicio_modulo("iva_lectura")
def obtener_detalle_iva(sesion: dict, id_iva: str) -> dict:
    try:
        fila = obtener_por_id(id_iva)
        if not fila:
            return {
                "ok": False,
                "codigo": 404,
                "error": f"No existe una tarifa de IVA con id '{id_iva}'."
            }
        return {
            "ok": True,
            "codigo": 200,
            "iva": _serializar_iva(fila)
        }
    except MySQLError:
        traceback.print_exc()
        return {
            "ok": False,
            "codigo": 500,
            "error": "No fue posible consultar el detalle del IVA."
        }


@proteger_inicio_modulo("iva_lectura")
def validar_tarifa_iva_aplicable(sesion: dict, id_iva: str, fecha: str | None = None) -> dict:
    """
    Endpoint utilitario para Ventas (elementos_factura_venta) y Compras (elementos_factura_compra):
    verifica que un id_iva exista, este ACTIVO y vigente en la fecha indicada (por defecto hoy),
    y entrega porcentaje_iva_aplicado + factor_decimal listos para liquidar e insertar en BD.
    """
    try:
        fecha_ref = _parsear_fecha_opcional(fecha) or date.today()
        fila = obtener_por_id(id_iva)
        if not fila:
            return {
                "ok": False,
                "codigo": 404,
                "aplicable": False,
                "error": f"La tarifa de IVA '{id_iva}' no existe."
            }

        serializado = _serializar_iva(fila, fecha_ref=fecha_ref)
        if not serializado["vigente_hoy"]:
            return {
                "ok": False,
                "codigo": 409,
                "aplicable": False,
                "error": f"La tarifa '{serializado['id_iva']}' no esta activa o vigente para la fecha {fecha_ref.isoformat()}.",
                "iva": serializado
            }

        return {
            "ok": True,
            "codigo": 200,
            "aplicable": True,
            "fecha_evaluada": fecha_ref.isoformat(),
            "id_iva": serializado["id_iva"],
            "porcentaje_iva_aplicado": serializado["porcentaje"],
            "factor_decimal": serializado["factor_decimal"],
            "iva": serializado
        }
    except ValueError as err:
        return {"ok": False, "codigo": 400, "aplicable": False, "error": str(err)}
    except MySQLError:
        traceback.print_exc()
        return {
            "ok": False,
            "codigo": 500,
            "aplicable": False,
            "error": "No fue posible validar la tarifa de IVA."
        }


@proteger_inicio_modulo("iva_gestion")
def registrar_nuevo_iva(sesion: dict, datos: dict) -> dict:
    if not isinstance(datos, dict):
        return {"ok": False, "codigo": 400, "error": "Datos de IVA invalidos."}

    try:
        id_manual = str(datos.get("id_iva", "") or "").strip().upper()
        id_iva = id_manual if id_manual else generar_siguiente_id_iva()

        if obtener_por_id(id_iva):
            return {
                "ok": False,
                "codigo": 409,
                "error": f"El id_iva '{id_iva}' ya existe."
            }

        nuevo_iva = IvaModelo(
            id_iva=id_iva,
            nombre=str(datos.get("nombre", "")),
            porcentaje=datos.get("porcentaje"),
            fecha_inicio_vigencia=datos.get("fecha_inicio_vigencia"),
            fecha_fin_vigencia=datos.get("fecha_fin_vigencia"),
            estado=str(datos.get("estado") or "ACTIVO"),
            autorizado_por=sesion["autorizado_por"]
        )

        desactivar_anterior_id = str(datos.get("desactivar_anterior_id", "") or "").strip().upper()
        if desactivar_anterior_id and not obtener_por_id(desactivar_anterior_id):
            return {
                "ok": False,
                "codigo": 404,
                "error": f"La tarifa anterior '{desactivar_anterior_id}' no existe."
            }

        crear_iva(nuevo_iva)

        anterior_desactivado = None
        if desactivar_anterior_id:
            cerrar_vigencia = bool(datos.get("cerrar_vigencia_anterior", False))
            cambiar_estado_iva(desactivar_anterior_id, "INACTIVO", cerrar_vigencia_hoy=cerrar_vigencia)
            anterior_desactivado = desactivar_anterior_id

        creado = obtener_por_id(nuevo_iva.id_iva)
        return {
            "ok": True,
            "codigo": 201,
            "mensaje": "Tarifa de IVA creada exitosamente.",
            "id_iva": nuevo_iva.id_iva,
            "iva": _serializar_iva(creado) if creado else None,
            "anterior_desactivado": anterior_desactivado
        }

    except ValueError as err:
        return {"ok": False, "codigo": 400, "error": str(err)}
    except MySQLError:
        traceback.print_exc()
        return {
            "ok": False,
            "codigo": 500,
            "error": "No fue posible completar la solicitud. Intentalo nuevamente."
        }


@proteger_inicio_modulo("iva_gestion")
def modificar_estado_iva(sesion: dict, datos: dict) -> dict:
    if not isinstance(datos, dict):
        return {"ok": False, "codigo": 400, "error": "Datos invalidos."}

    try:
        id_iva = str(datos.get("id_iva", "") or "").strip().upper()
        nuevo_estado = str(datos.get("estado", "") or "").strip().upper()
        cerrar_vigencia_hoy = bool(datos.get("cerrar_vigencia_hoy", False))

        existente = obtener_por_id(id_iva)
        if not existente:
            return {"ok": False, "codigo": 404, "error": "Tarifa de IVA no encontrada."}

        if existente["estado"] == nuevo_estado:
            return {
                "ok": True,
                "codigo": 200,
                "mensaje": f"La tarifa '{id_iva}' ya se encuentra en estado {nuevo_estado}.",
                "iva": _serializar_iva(existente)
            }

        cambiar_estado_iva(id_iva, nuevo_estado, cerrar_vigencia_hoy=cerrar_vigencia_hoy)
        actualizado = obtener_por_id(id_iva)

        return {
            "ok": True,
            "codigo": 200,
            "mensaje": f"Estado de IVA actualizado a {nuevo_estado}.",
            "iva": _serializar_iva(actualizado) if actualizado else None
        }
    except ValueError as err:
        return {"ok": False, "codigo": 400, "error": str(err)}
    except MySQLError:
        traceback.print_exc()
        return {
            "ok": False,
            "codigo": 500,
            "error": "No fue posible actualizar el estado del IVA."
        }
