import pytest
from unittest.mock import MagicMock

from modelos import (
    EmpresaModelo,
    ExcepcionConflicto,
    ExcepcionDominio,
    ExcepcionEntidadNoProcesable,
    ExcepcionNoEncontrado,
)
from servicios import EmpresaServicio
from servidores.servidor_empresas import normalizar_ruta_compatible


def _construir_payload_empresa_valido() -> dict:
    return {
        "nit": "901548231",
        "digito_verificacion": 6,
        "razon_social": "Comercializadora del Valle S.A.S.",
        "nombre_comercial": "Comercializadora del Valle",
        "codigo_actividad_economica": "4711",
        "pais": "Colombia",
        "departamento": "Valle del Cauca",
        "ciudad": "Tuluá",
        "direccion": "Carrera 26 # 25-10",
        "telefono": "3154879632",
        "email": "contacto@comercializadoravalle.co",
        "regimen_fiscal_tributario": "ORDINARIO",
        "fecha_inicio_fiscal": "2026-01-01",
        "modo_inicializacion": "EN_BLANCO",
        "representante_legal": "Carlos Andrés Ramírez",
        "numero_identificacion_representante": "1115894123",
    }


def _construir_sesion_usuario() -> dict:
    return {
        "id_usuario": "USR-001",
        "rol": "CONTADOR",
        "autorizado_por": "carlos.ramirez",
    }


def test_calculo_digito_verificacion_dian_exacto():
    assert EmpresaServicio.calcular_digito_verificacion_dian("90154823") == 3
    assert EmpresaServicio.calcular_digito_verificacion_dian("90173856") == 7
    assert EmpresaServicio.calcular_digito_verificacion_dian("901548231") == 6
    assert EmpresaServicio.calcular_digito_verificacion_dian("901458782") == 6
    assert EmpresaServicio.calcular_digito_verificacion_dian("900672341") == 4
    assert EmpresaServicio.calcular_digito_verificacion_dian("830214650") == 8


def test_normaliza_rutas_del_frontend_sin_quitar_rutas_api_existentes():
    assert normalizar_ruta_compatible("/api/empresas") == "/api/v1/empresas"
    assert normalizar_ruta_compatible("/api/empresas/901548231") == "/api/v1/empresas/901548231"
    assert normalizar_ruta_compatible("/api/v1/empresas") == "/api/v1/empresas"


def test_listar_catalogo_ciiu_devuelve_codigos_para_el_frontend():
    repositorio_empresa = MagicMock()
    repositorio_empresa.listar_codigos_ciiu.return_value = [
        {"codigo_actividad_economica": "1003", "descripcion": "Actividad de prueba"}
    ]
    servicio = EmpresaServicio(repositorio_empresa, MagicMock(), MagicMock())

    assert servicio.listar_catalogo_ciiu() == [
        {"codigo": "1003", "desc": "Actividad de prueba"}
    ]


def test_registrar_empresa_guarda_solo_el_codigo_ciiu():
    repositorio_empresa = MagicMock()
    repositorio_empresa.obtener_empresa_por_nit.return_value = None
    repositorio_empresa.existe_codigo_ciiu_activo.return_value = True
    cliente_http = MagicMock()
    cliente_http.vincular_usuario_creador_en_agw.return_value = {"codigo": 201, "respuesta": {"ok": True}}
    datos = _construir_payload_empresa_valido()
    datos["codigo_actividad_economica"] = "6201 - Actividades de desarrollo de sistemas"

    EmpresaServicio(repositorio_empresa, MagicMock(), cliente_http).registrar_nueva_empresa(
        datos, _construir_sesion_usuario(), "token_valido"
    )

    empresa_guardada = repositorio_empresa.crear_empresa.call_args.args[0]
    assert empresa_guardada.codigo_actividad_economica == "6201"


def test_registrar_empresa_rechaza_codigo_ciiu_no_activo():
    repositorio_empresa = MagicMock()
    repositorio_empresa.obtener_empresa_por_nit.return_value = None
    repositorio_empresa.existe_codigo_ciiu_activo.return_value = False
    datos = _construir_payload_empresa_valido()
    datos["codigo_actividad_economica"] = "1003"

    with pytest.raises(ExcepcionEntidadNoProcesable, match="no está activo"):
        EmpresaServicio(repositorio_empresa, MagicMock(), MagicMock()).registrar_nueva_empresa(
            datos, _construir_sesion_usuario(), "token_valido"
        )

    repositorio_empresa.crear_empresa.assert_not_called()


def test_modelo_empresa_asigna_y_actualiza_bloqueo_apertura():
    empresa = EmpresaModelo(**_construir_payload_empresa_valido())

    assert empresa.apertura_bloqueada is False
    empresa.bloquear_apertura_contable()
    assert empresa.apertura_bloqueada is True
    assert empresa.convertir_a_diccionario()["apertura_bloqueada"] == 1


@pytest.mark.parametrize("fecha", ["2026-02-30", "2026-1-01", "2026-01-01texto"])
def test_modelo_empresa_rechaza_fecha_inicio_fiscal_invalida(fecha):
    datos = _construir_payload_empresa_valido()
    datos["fecha_inicio_fiscal"] = fecha

    with pytest.raises(ValueError, match="fecha de inicio fiscal"):
        EmpresaModelo(**datos)


@pytest.mark.parametrize(("nit", "dv"), [("901548231", 6), ("90173856", 7)])
def test_registrar_empresa_exitosa_y_vincula_creador_como_contador(nit, dv):
    repositorio_empresa = MagicMock()
    repositorio_mipyme = MagicMock()
    cliente_http = MagicMock()

    repositorio_empresa.obtener_empresa_por_nit.return_value = None
    repositorio_empresa.crear_empresa.return_value = True
    cliente_http.vincular_usuario_creador_en_agw.return_value = {
        "codigo": 201,
        "respuesta": {"ok": True},
    }

    servicio = EmpresaServicio(repositorio_empresa, repositorio_mipyme, cliente_http)
    datos = _construir_payload_empresa_valido()
    datos["nit"] = nit
    datos["digito_verificacion"] = dv
    resultado = servicio.registrar_nueva_empresa(
        datos_peticion=datos,
        sesion_usuario=_construir_sesion_usuario(),
        token_sesion="token_valido_123",
    )

    assert resultado["nit"] == nit
    assert resultado["estado"] == "ACTIVO"
    repositorio_empresa.crear_empresa.assert_called_once()
    cliente_http.vincular_usuario_creador_en_agw.assert_called_once()

    argumentos_vinculo = cliente_http.vincular_usuario_creador_en_agw.call_args.kwargs
    assert argumentos_vinculo["nit"] == nit
    assert argumentos_vinculo["id_usuario"] == "USR-001"
    assert argumentos_vinculo["rol"] == "CONTADOR"
    assert argumentos_vinculo["id_usuario_empresa"].startswith("UE-")


def test_registrar_empresa_acepta_nombres_del_formulario_frontend():
    repositorio_empresa = MagicMock()
    repositorio_mipyme = MagicMock()
    cliente_http = MagicMock()
    repositorio_empresa.obtener_empresa_por_nit.return_value = None
    repositorio_mipyme.obtener_id_clasificacion_por_actividad_y_tamano.return_value = "4"
    repositorio_mipyme.obtener_clasificacion_por_id.return_value = object()
    cliente_http.vincular_usuario_creador_en_agw.return_value = {"codigo": 201, "respuesta": {"ok": True}}
    datos = _construir_payload_empresa_valido()
    datos["numero_identificacion"] = datos.pop("nit")
    datos["dv"] = datos.pop("digito_verificacion")
    datos["correo_electronico"] = datos.pop("email")
    datos["regimen_fiscal"] = datos.pop("regimen_fiscal_tributario")
    datos["nombre_representante"] = datos.pop("representante_legal")
    datos["documento_representante"] = datos.pop("numero_identificacion_representante")
    datos["sector_economico_mipyme"] = "Servicios"
    datos["clasificacion_mipyme"] = "micro"

    servicio = EmpresaServicio(repositorio_empresa, repositorio_mipyme, cliente_http)
    resultado = servicio.registrar_nueva_empresa(datos, _construir_sesion_usuario(), "token_valido")

    assert resultado["nit"] == "901548231"
    assert resultado["email"] == "contacto@comercializadoravalle.co"
    assert resultado["regimen_fiscal_tributario"] == "ORDINARIO"
    assert repositorio_empresa.crear_empresa.call_args.args[0].id_clasificacion == "4"


def test_registrar_gran_empresa_conserva_clasificacion():
    repositorio_empresa = MagicMock()
    repositorio_empresa.obtener_empresa_por_nit.return_value = None
    repositorio_mipyme = MagicMock()
    repositorio_mipyme.obtener_clasificacion_por_id.return_value = object()
    cliente_http = MagicMock()
    cliente_http.vincular_usuario_creador_en_agw.return_value = {"codigo": 201, "respuesta": {"ok": True}}
    datos = _construir_payload_empresa_valido()
    datos.update(id_clasificacion="10", sector_economico_mipyme="Manufactura", clasificacion_mipyme="grande")

    EmpresaServicio(repositorio_empresa, repositorio_mipyme, cliente_http).registrar_nueva_empresa(
        datos, _construir_sesion_usuario(), "token_valido"
    )

    assert repositorio_empresa.crear_empresa.call_args.args[0].id_clasificacion == "10"


def test_registrar_empresa_rechaza_totales_historicos_que_no_puede_persistir():
    repositorio_empresa = MagicMock()
    servicio = EmpresaServicio(repositorio_empresa, MagicMock(), MagicMock())
    datos = _construir_payload_empresa_valido()
    datos["total_debitos"] = 100
    datos["total_creditos"] = 100

    with pytest.raises(ExcepcionEntidadNoProcesable) as error_capturado:
        servicio.registrar_nueva_empresa(datos, _construir_sesion_usuario(), "token_valido")

    assert error_capturado.value.codigo_http == 422
    repositorio_empresa.crear_empresa.assert_not_called()


def test_registrar_empresa_rechaza_digito_verificacion_incorrecto():
    servicio = EmpresaServicio(MagicMock(), MagicMock(), MagicMock())
    datos = _construir_payload_empresa_valido()
    datos["digito_verificacion"] = 9  # El correcto para 901548231 es 6

    with pytest.raises(ExcepcionDominio) as error_capturado:
        servicio.registrar_nueva_empresa(datos, _construir_sesion_usuario(), "token")

    assert error_capturado.value.codigo_http == 400
    assert "Digito de verificacion incorrecto" in error_capturado.value.mensaje


@pytest.mark.parametrize("nit", ["00000000", "000000000", "00000000000", "1234567", "1234567890", "12345678a"])
def test_registrar_empresa_rechaza_nit_no_permitido(nit):
    repositorio_empresa = MagicMock()
    servicio = EmpresaServicio(repositorio_empresa, MagicMock(), MagicMock())
    datos = _construir_payload_empresa_valido()
    datos["nit"] = nit
    datos["digito_verificacion"] = 0

    with pytest.raises(ExcepcionDominio, match="8 o 9 dígitos"):
        servicio.registrar_nueva_empresa(datos, _construir_sesion_usuario(), "token")

    repositorio_empresa.obtener_empresa_por_nit.assert_not_called()
    repositorio_empresa.crear_empresa.assert_not_called()


@pytest.mark.parametrize("dv", ["00", "6.0", "x"])
def test_registrar_empresa_rechaza_dv_de_mas_de_un_digito(dv):
    repositorio_empresa = MagicMock()
    servicio = EmpresaServicio(repositorio_empresa, MagicMock(), MagicMock())
    datos = _construir_payload_empresa_valido()
    datos["digito_verificacion"] = dv

    with pytest.raises(ExcepcionDominio, match="verificación"):
        servicio.registrar_nueva_empresa(datos, _construir_sesion_usuario(), "token")

    repositorio_empresa.obtener_empresa_por_nit.assert_not_called()


def test_registrar_empresa_rechaza_nit_duplicado_con_409():
    repositorio_empresa = MagicMock()
    repositorio_empresa.obtener_empresa_por_nit.return_value = MagicMock(spec=EmpresaModelo)
    servicio = EmpresaServicio(repositorio_empresa, MagicMock(), MagicMock())

    with pytest.raises(ExcepcionConflicto) as error_capturado:
        servicio.registrar_nueva_empresa(
            _construir_payload_empresa_valido(),
            _construir_sesion_usuario(),
            "token",
        )

    assert error_capturado.value.codigo_http == 409


def test_obtener_ficha_empresa_inexistente_lanza_404():
    repositorio_empresa = MagicMock()
    repositorio_empresa.obtener_empresa_por_nit.return_value = None
    servicio = EmpresaServicio(repositorio_empresa, MagicMock(), MagicMock())

    with pytest.raises(ExcepcionNoEncontrado) as error_capturado:
        servicio.obtener_ficha_empresa("999999999")

    assert error_capturado.value.codigo_http == 404


def test_cambiar_estado_operativo_acepta_activo_e_inactivo():
    empresa_existente = EmpresaModelo(**_construir_payload_empresa_valido())
    repositorio_empresa = MagicMock()
    repositorio_empresa.obtener_empresa_por_nit.return_value = empresa_existente
    servicio = EmpresaServicio(repositorio_empresa, MagicMock(), MagicMock())

    resultado = servicio.cambiar_estado_operativo_empresa(
        nit="901548231",
        datos_estado={"estado": "INACTIVO", "motivo": "Cierre temporal"},
        sesion_usuario=_construir_sesion_usuario(),
    )

    assert resultado["estado"] == "INACTIVO"
    repositorio_empresa.cambiar_estado_empresa.assert_called_once_with(
        "901548231", "INACTIVO", "carlos.ramirez"
    )


def test_cambiar_estado_operativo_rechaza_estado_no_permitido():
    empresa_existente = EmpresaModelo(**_construir_payload_empresa_valido())
    repositorio_empresa = MagicMock()
    repositorio_empresa.obtener_empresa_por_nit.return_value = empresa_existente
    servicio = EmpresaServicio(repositorio_empresa, MagicMock(), MagicMock())

    with pytest.raises((ExcepcionEntidadNoProcesable, ExcepcionDominio)):
        servicio.cambiar_estado_operativo_empresa(
            nit="901548231",
            datos_estado={"estado": "SUSPENDIDA"},
            sesion_usuario=_construir_sesion_usuario(),
        )


def test_eliminar_empresa_inactiva_sin_borrar_su_historial():
    empresa_existente = EmpresaModelo(**_construir_payload_empresa_valido())
    repositorio_empresa = MagicMock()
    repositorio_empresa.obtener_empresa_por_nit.return_value = empresa_existente
    servicio = EmpresaServicio(repositorio_empresa, MagicMock(), MagicMock())

    resultado = servicio.eliminar_empresa("901548231", _construir_sesion_usuario())

    assert resultado["estado"] == "INACTIVO"
    assert "historial contable se conserva" in resultado["mensaje"]
    repositorio_empresa.cambiar_estado_empresa.assert_called_once_with(
        "901548231", "INACTIVO", "carlos.ramirez"
    )


def test_consultar_empresas_exige_usuario_y_filtra_por_asignacion():
    repositorio_empresa = MagicMock()
    repositorio_empresa.listar_empresas_filtradas.return_value = (0, [])
    servicio = EmpresaServicio(repositorio_empresa, MagicMock(), MagicMock())

    resultado = servicio.consultar_empresas({}, "USR-001")

    assert resultado["data"] == []
    repositorio_empresa.listar_empresas_filtradas.assert_called_once()
    assert repositorio_empresa.listar_empresas_filtradas.call_args.kwargs["id_usuario"] == "USR-001"

    with pytest.raises(ExcepcionDominio) as error:
        servicio.consultar_empresas({}, "")
    assert error.value.codigo_http == 401