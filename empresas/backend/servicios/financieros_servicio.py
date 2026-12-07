from decimal import Decimal
from mysql.connector import Error as MySQLError
from modelos.filtros_modelo import FiltrosReporte
from seguridad.guardia_reportes import proteger_reporte
from repositorios.empresa_reportes_repositorio import obtener_empresa_por_nit
from repositorios.financieros_repositorio import (
    consultar_movimientos_por_puc,
    consultar_saldos_iniciales_empresa,
)


def _sumar_saldo(filas: list[dict]) -> float:
    total = sum((Decimal(str(f.get("saldo") or 0)) for f in filas), Decimal("0"))
    return float(total.quantize(Decimal("0.01")))


@proteger_reporte
def generar_estado_situacion_financiera(sesion: dict, params: dict | None = None) -> dict:
    try:
        filtros = FiltrosReporte.desde_dict(sesion["nit"], params)
        empresa = obtener_empresa_por_nit(filtros.nit)
        if not empresa:
            return {"ok": False, "codigo": 404, "error": f"No existe la empresa con NIT '{filtros.nit}'."}

        filas = consultar_movimientos_por_puc(filtros, ("ACTIVO", "PASIVO", "PATRIMONIO"))
        saldos_ini = consultar_saldos_iniciales_empresa(filtros.nit)

        activos = [f for f in filas if f["descrip_clase"] == "ACTIVO"]
        pasivos = [f for f in filas if f["descrip_clase"] == "PASIVO"]
        patrimonio = [f for f in filas if f["descrip_clase"] == "PATRIMONIO"]

        total_activos = _sumar_saldo(activos)
        total_pasivos = _sumar_saldo(pasivos)
        total_patrimonio = _sumar_saldo(patrimonio)

        return {
            "ok": True,
            "codigo": 200,
            "reporte": "estado_situacion_financiera",
            "titulo": "Estado de Situación Financiera",
            "empresa": {
                "nit": empresa["nit"],
                "digito_verificacion": empresa["digito_verificacion"],
                "razon_social": empresa["razon_social"],
                "nombre_comercial": empresa["nombre_comercial"],
            },
            "filtros": {
                "fecha_inicio": filtros.fecha_inicio.isoformat() if filtros.fecha_inicio else None,
                "fecha_fin": filtros.fecha_fin.isoformat() if filtros.fecha_fin else None,
            },
            "secciones": {
                "activos": activos,
                "pasivos": pasivos,
                "patrimonio": patrimonio,
            },
            "saldos_iniciales": saldos_ini,
            "resumen": {
                "total_activos": total_activos,
                "total_pasivos": total_pasivos,
                "total_patrimonio": total_patrimonio,
                "pasivo_mas_patrimonio": round(total_pasivos + total_patrimonio, 2),
            },
            "registros": filas,
        }
    except ValueError as err:
        return {"ok": False, "codigo": 400, "error": str(err)}
    except MySQLError:
        return {"ok": False, "codigo": 500, "error": "Error al generar el Estado de Situación Financiera."}


@proteger_reporte
def generar_estado_resultados(sesion: dict, params: dict | None = None) -> dict:
    try:
        filtros = FiltrosReporte.desde_dict(sesion["nit"], params)
        empresa = obtener_empresa_por_nit(filtros.nit)
        if not empresa:
            return {"ok": False, "codigo": 404, "error": f"No existe la empresa con NIT '{filtros.nit}'."}

        filas = consultar_movimientos_por_puc(
            filtros, ("INGRESOS", "COSTOS DE VENTAS", "GASTOS")
        )

        ingresos = [f for f in filas if f["descrip_clase"] == "INGRESOS"]
        costos = [f for f in filas if f["descrip_clase"] == "COSTOS DE VENTAS"]
        gastos = [f for f in filas if f["descrip_clase"] == "GASTOS"]

        total_ingresos = _sumar_saldo(ingresos)
        total_costos = _sumar_saldo(costos)
        total_gastos = _sumar_saldo(gastos)
        utilidad_bruta = round(total_ingresos - total_costos, 2)
        utilidad_neta = round(utilidad_bruta - total_gastos, 2)

        return {
            "ok": True,
            "codigo": 200,
            "reporte": "estado_resultados",
            "titulo": "Estado de Resultados",
            "empresa": {
                "nit": empresa["nit"],
                "digito_verificacion": empresa["digito_verificacion"],
                "razon_social": empresa["razon_social"],
                "nombre_comercial": empresa["nombre_comercial"],
            },
            "filtros": {
                "fecha_inicio": filtros.fecha_inicio.isoformat() if filtros.fecha_inicio else None,
                "fecha_fin": filtros.fecha_fin.isoformat() if filtros.fecha_fin else None,
            },
            "secciones": {
                "ingresos": ingresos,
                "costos": costos,
                "gastos": gastos,
            },
            "resumen": {
                "total_ingresos": total_ingresos,
                "total_costos": total_costos,
                "utilidad_bruta": utilidad_bruta,
                "total_gastos": total_gastos,
                "utilidad_neta": utilidad_neta,
                "resultado": "UTILIDAD" if utilidad_neta >= 0 else "PERDIDA",
            },
            "registros": filas,
        }
    except ValueError as err:
        return {"ok": False, "codigo": 400, "error": str(err)}
    except MySQLError:
        return {"ok": False, "codigo": 500, "error": "Error al generar el Estado de Resultados."}