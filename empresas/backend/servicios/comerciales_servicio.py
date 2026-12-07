from decimal import Decimal
from mysql.connector import Error as MySQLError
from modelos.filtros_modelo import FiltrosReporte
from seguridad.guardia_reportes import proteger_reporte
from repositorios.empresa_reportes_repositorio import obtener_empresa_por_nit
from repositorios.comerciales_repositorio import (
    consultar_ventas,
    consultar_compras,
    consultar_ingresos_egresos,
    consultar_cartera,
    consultar_inventarios,
    consultar_cuentas_por_pagar,
)


def _sumar(filas: list[dict], campo: str) -> float:
    total = sum((Decimal(str(f.get(campo) or 0)) for f in filas), Decimal("0"))
    return float(total.quantize(Decimal("0.01")))


def _armar_respuesta(
    titulo: str,
    tipo_reporte: str,
    filtros: FiltrosReporte,
    empresa: dict,
    filas: list[dict],
    resumen: dict,
) -> dict:
    return {
        "ok": True,
        "codigo": 200,
        "reporte": tipo_reporte,
        "titulo": titulo,
        "empresa": {
            "nit": empresa["nit"],
            "digito_verificacion": empresa["digito_verificacion"],
            "razon_social": empresa["razon_social"],
            "nombre_comercial": empresa["nombre_comercial"],
        },
        "filtros": {
            "fecha_inicio": filtros.fecha_inicio.isoformat() if filtros.fecha_inicio else None,
            "fecha_fin": filtros.fecha_fin.isoformat() if filtros.fecha_fin else None,
            "tipo_operacion": filtros.tipo_operacion,
            "tercero": filtros.tercero,
            "producto": filtros.producto,
            "estado": filtros.estado,
            "numero_documento": filtros.numero_documento,
        },
        "resumen": resumen,
        "total_registros": len(filas),
        "registros": filas,
    }


def _ejecutar_comercial(sesion: dict, params: dict | None, titulo: str, tipo: str, consulta_fn, resumen_fn) -> dict:
    try:
        filtros = FiltrosReporte.desde_dict(sesion["nit"], params)
        empresa = obtener_empresa_por_nit(filtros.nit)
        if not empresa:
            return {"ok": False, "codigo": 404, "error": f"No existe la empresa con NIT '{filtros.nit}'."}

        filas = consulta_fn(filtros)
        return _armar_respuesta(titulo, tipo, filtros, empresa, filas, resumen_fn(filas))
    except ValueError as err:
        return {"ok": False, "codigo": 400, "error": str(err)}
    except MySQLError:
        return {"ok": False, "codigo": 500, "error": f"Error al consultar {titulo}."}


@proteger_reporte
def generar_informe_ventas(sesion: dict, params: dict | None = None) -> dict:
    return _ejecutar_comercial(
        sesion, params,
        "Informe de Ventas", "ventas", consultar_ventas,
        lambda filas: {
            "subtotal": _sumar(filas, "subtotal"),
            "descuentos": _sumar(filas, "descuento"),
            "impuestos": _sumar(filas, "impuesto"),
            "total_ventas": _sumar(filas, "total"),
        },
    )


@proteger_reporte
def generar_informe_compras(sesion: dict, params: dict | None = None) -> dict:
    return _ejecutar_comercial(
        sesion, params,
        "Informe de Compras", "compras", consultar_compras,
        lambda filas: {
            "subtotal": _sumar(filas, "subtotal"),
            "impuestos": _sumar(filas, "impuesto"),
            "total_compras": _sumar(filas, "total"),
        },
    )


@proteger_reporte
def generar_informe_ingresos_egresos(sesion: dict, params: dict | None = None) -> dict:
    def _resumen(filas):
        ingresos = _sumar([f for f in filas if f["tipo_operacion"] == "INGRESO"], "valor")
        egresos = _sumar([f for f in filas if f["tipo_operacion"] == "EGRESO"], "valor")
        return {
            "total_ingresos": ingresos,
            "total_egresos": egresos,
            "saldo_neto": round(ingresos - egresos, 2),
        }

    return _ejecutar_comercial(
        sesion, params,
        "Informe de Ingresos y Egresos", "ingresos_egresos",
        consultar_ingresos_egresos, _resumen,
    )


@proteger_reporte
def generar_informe_cartera(sesion: dict, params: dict | None = None) -> dict:
    return _ejecutar_comercial(
        sesion, params,
        "Informe de Cartera (Cuentas por Cobrar)", "cartera", consultar_cartera,
        lambda filas: {
            "total_por_cobrar": _sumar(filas, "saldo_pendiente"),
            "facturas_vencidas": sum(1 for f in filas if int(f.get("dias_vencidos") or 0) > 0),
        },
    )


@proteger_reporte
def generar_informe_inventarios(sesion: dict, params: dict | None = None) -> dict:
    return _ejecutar_comercial(
        sesion, params,
        "Informe de Inventarios", "inventarios", consultar_inventarios,
        lambda filas: {
            "total_entradas": _sumar(filas, "total_entradas"),
            "total_salidas": _sumar(filas, "total_salidas"),
            "existencias_totales": _sumar(filas, "existencias_disponibles"),
        },
    )


@proteger_reporte
def generar_informe_cuentas_por_pagar(sesion: dict, params: dict | None = None) -> dict:
    return _ejecutar_comercial(
        sesion, params,
        "Informe de Cuentas por Pagar", "cuentas_por_pagar", consultar_cuentas_por_pagar,
        lambda filas: {
            "total_por_pagar": _sumar(filas, "saldo_pendiente"),
            "obligaciones_vencidas": sum(1 for f in filas if int(f.get("dias_vencidos") or 0) > 0),
        },
    )