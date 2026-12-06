from datetime import date
from decimal import Decimal
import servicios.iva_servicio as iva_servicio
from seguridad import guardia_agw


def _mock_sesion(monkeypatch, rol="CONTADOR", token_renovado=None):
    def fake_verificar(token, modulo):
        if rol not in guardia_agw.PERMISOS_MODULOS[modulo]:
            return {"ok": False, "codigo": 403, "error": "Sin permisos"}
        res = {
            "ok": True,
            "codigo": 200,
            "id_usuario": "USR000001",
            "rol": rol,
            "autorizado_por": f"USR000001 ({rol})",
            "modulo": modulo,
        }
        if token_renovado:
            res["token"] = token_renovado
        return res

    monkeypatch.setattr(guardia_agw, "verificar_acceso_modulo", fake_verificar)


def test_validar_tarifa_aplicable_activa_y_vigente(monkeypatch):
    _mock_sesion(monkeypatch, rol="FACTURADOR")
    monkeypatch.setattr(iva_servicio, "obtener_por_id", lambda _id: {
        "id_iva": "IVA000001",
        "nombre": "IVA General 19%",
        "porcentaje": Decimal("19.0000"),
        "fecha_inicio_vigencia": date(2026, 1, 1),
        "fecha_fin_vigencia": None,
        "estado": "ACTIVO",
        "marca_tiempo": "2026-12-03 17:20:06",
        "autorizado_por": "USR001 (CONTADOR)",
    })

    res = iva_servicio.validar_tarifa_iva_aplicable("W1.ok", id_iva="IVA000001", fecha="2026-12-05")
    assert res["ok"] is True
    assert res["aplicable"] is True
    assert res["porcentaje_iva_aplicado"] == "19.0000"
    assert res["factor_decimal"] == "0.190000"


def test_validar_tarifa_aplicable_inactiva_devuelve_409(monkeypatch):
    _mock_sesion(monkeypatch, rol="VENDEDORES")
    monkeypatch.setattr(iva_servicio, "obtener_por_id", lambda _id: {
        "id_iva": "IVA000004",
        "nombre": "IVA Viejo",
        "porcentaje": Decimal("16.0000"),
        "fecha_inicio_vigencia": date(2025, 1, 1),
        "fecha_fin_vigencia": date(2025, 12, 31),
        "estado": "INACTIVO",
        "marca_tiempo": "2025-01-01 00:00:00",
        "autorizado_por": "USR001 (CONTADOR)",
    })

    res = iva_servicio.validar_tarifa_iva_aplicable("W1.ok", id_iva="IVA000004", fecha="2026-12-05")
    assert res["ok"] is False
    assert res["codigo"] == 409
    assert res["aplicable"] is False


def test_registrar_nuevo_iva_solo_contador(monkeypatch):
    _mock_sesion(monkeypatch, rol="VENDEDORES")
    res = iva_servicio.registrar_nuevo_iva("W1.vendedor", datos={
        "nombre": "IVA Nuevo",
        "porcentaje": 19,
        "fecha_inicio_vigencia": "2026-01-01",
    })
    assert res["ok"] is False
    assert res["codigo"] == 403
