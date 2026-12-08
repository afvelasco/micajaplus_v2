import unittest
from unittest.mock import patch

from compras.tests.soporte import (
    instalar_stub_mysql,
    levantar_servidor_prueba,
    peticion_json,
    simular_agw_con_guardia,
)

instalar_stub_mysql()

from login.seguridad import generar_token_identidad  # noqa: E402
from compras.modelos import ProveedorModelo  # noqa: E402
from compras.seguridad import MySQLError, consultar_agw_usuarios  # noqa: E402
from compras.servicios import (  # noqa: E402
    actualizar_proveedor_servicio,
    cambiar_estado_proveedor_servicio,
    crear_proveedor_servicio,
)
from compras.servidor_compras import crear_enrutador_compras  # noqa: E402


def _datos_proveedor_valido(**overrides) -> dict:
    base = {
        "tipo_documento": "NIT",
        "numero_documento": "900123456",
        "nombre_empresa_proveedor": "Distribuidora Norte SAS",
        "razon_social_socidades": "Distribuidora Norte S.A.S.",
        "regimen_fiscal_tributario": "ORDINARIO",
        "pais": "Colombia",
        "departamento": "Antioquia",
        "ciudad": "Medellin",
        "direccion": "Cra 50 # 40-10",
        "telefono": "3001234567",
        "email": "contacto@norte.com",
        "tipo_entidad_pago": "BANCO",
        "nombre_banco": "Bancolombia",
        "tipo_cuenta": "CORRIENTE",
        "numero_cuenta": "1234567890",
        "titular_cuenta": "Distribuidora Norte SAS",
        "nombre_representante_legal": "Laura Gomez",
        "telefono_rprtte_legal": "3007654321",
    }
    base.update(overrides)
    return base


class TestMicroservicioProveedores(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.servidor, cls.puerto = levantar_servidor_prueba(
            "compras", crear_enrutador_compras()
        )
        cls.token_auxiliar = generar_token_identidad("USR001", "AUXILIAR", uso="SESION")
        cls.token_almacen = generar_token_identidad("USR002", "ALMACEN", uso="SESION")
        cls.token_vendedor = generar_token_identidad("USR003", "VENDEDORES", uso="SESION")
        cls.token_contador = generar_token_identidad("USR010", "CONTADOR", uso="SESION")

    @classmethod
    def tearDownClass(cls):
        cls.servidor.shutdown()
        cls.servidor.server_close()

    def test_modelo_normaliza_y_valida(self):
        modelo = ProveedorModelo(**_datos_proveedor_valido(email="  CONTACTO@NORTE.COM "))
        self.assertEqual(modelo.email, "contacto@norte.com")
        self.assertEqual(modelo.estado_proveedor, "ACTIVO")

        with self.assertRaises(ValueError):
            ProveedorModelo(**_datos_proveedor_valido(tipo_documento="DNI"))

        with self.assertRaises(ValueError):
            ProveedorModelo(**_datos_proveedor_valido(telefono="2001234567"))

        with self.assertRaises(ValueError):
            ProveedorModelo(**_datos_proveedor_valido(telefono="30012345"))

        with self.assertRaises(ValueError):
            ProveedorModelo(**_datos_proveedor_valido(numero_documento="900-123"))

    @patch.dict("os.environ", {"COMPRAS_MODO_DEV_SIN_AGW": "false"})
    @patch("compras.seguridad.cliente_agw.urllib.request.urlopen", side_effect=OSError("AGW caido"))
    def test_cliente_agw_retorna_503_si_agw_no_responde(self, _mock_open):
        res = consultar_agw_usuarios(self.token_auxiliar, "compras")
        self.assertFalse(res["ok"])
        self.assertEqual(res["codigo"], 503)

    @patch("compras.seguridad.cliente_agw.consultar_agw_usuarios", side_effect=simular_agw_con_guardia())
    def test_guardia_rechaza_sin_token_y_rol_no_autorizado(self, _mock_agw):
        sin_token = crear_proveedor_servicio("", datos=_datos_proveedor_valido())
        self.assertEqual(sin_token["codigo"], 401)

        rol_vendedor = crear_proveedor_servicio(
            self.token_vendedor, datos=_datos_proveedor_valido()
        )
        self.assertEqual(rol_vendedor["codigo"], 403)

    @patch("compras.servicios.proveedor_servicio.crear_proveedor", return_value=True)
    @patch("compras.servicios.proveedor_servicio.obtener_proveedor_por_documento", return_value=None)
    @patch("compras.seguridad.cliente_agw.consultar_agw_usuarios", side_effect=simular_agw_con_guardia())
    def test_crear_proveedor_guarda_auditoria(self, _agw, _get, mock_crear):
        res = crear_proveedor_servicio(self.token_auxiliar, datos=_datos_proveedor_valido())
        self.assertEqual(res["codigo"], 201)
        self.assertEqual(mock_crear.call_args.args[0].autorizado_por, "USR001 (AUXILIAR)")

    @patch("compras.servicios.proveedor_servicio.cambiar_estado_proveedor", return_value=True)
    @patch("compras.servicios.proveedor_servicio.actualizar_proveedor", return_value=True)
    @patch(
        "compras.servicios.proveedor_servicio.obtener_proveedor_por_documento",
        return_value={"numero_documento": "900123456", "nit_empresa": "900100001"},
    )
    @patch("compras.seguridad.cliente_agw.consultar_agw_usuarios", side_effect=simular_agw_con_guardia())
    def test_actualizar_y_estado_proveedor(self, _agw, _get, mock_upd, _est):
        bloqueado_upd = actualizar_proveedor_servicio(
            self.token_almacen,
            numero_documento="900123456",
            datos={"ciudad": "Bogota"},
            nit="900100001",
        )
        self.assertEqual(bloqueado_upd["codigo"], 403)

        bloqueado_est = cambiar_estado_proveedor_servicio(
            self.token_auxiliar,
            numero_documento="900123456",
            datos={"estado_proveedor": "INACTIVO"},
            nit="900100001",
        )
        self.assertEqual(bloqueado_est["codigo"], 403)

        res = actualizar_proveedor_servicio(
            self.token_contador,
            numero_documento="900123456",
            datos={"ciudad": "Bogota", "telefono": "3112223344"},
            nit="900100001",
        )
        self.assertEqual(res["codigo"], 200)
        self.assertEqual(mock_upd.call_args.args[1], {"ciudad": "Bogota", "telefono": "3112223344"})

        res_est = cambiar_estado_proveedor_servicio(
            self.token_contador,
            numero_documento="900123456",
            datos={"estado_proveedor": "INACTIVO"},
            nit="900100001",
        )
        self.assertEqual(res_est["estado_proveedor"], "INACTIVO")

        idor_upd = actualizar_proveedor_servicio(
            self.token_contador,
            numero_documento="900123456",
            datos={"ciudad": "Cali"},
            nit="800999888",
        )
        self.assertEqual(idor_upd["codigo"], 404)

    @patch("compras.servicios.proveedor_servicio.listar_proveedores", return_value=[{"numero_documento": "900123456"}])
    @patch("compras.seguridad.cliente_agw.consultar_agw_usuarios", side_effect=simular_agw_con_guardia())
    def test_http_proveedores(self, *_mocks):
        from urllib.parse import quote

        status_salud, body_salud = peticion_json(self.puerto, "GET", "/compras/salud")
        self.assertEqual(status_salud, 200)
        self.assertEqual(body_salud["modulo"], "compras")

        status_401, _ = peticion_json(self.puerto, "GET", "/compras/proveedores")
        self.assertEqual(status_401, 401)

        status_token_url, _ = peticion_json(
            self.puerto,
            "GET",
            f"/compras/proveedores?nit_empresa=900100001&token={quote(self.token_contador, safe='')}",
        )
        self.assertEqual(status_token_url, 401)

        status_sin_nit, body_sin_nit = peticion_json(
            self.puerto, "GET", "/compras/proveedores", token=self.token_contador
        )
        self.assertEqual(status_sin_nit, 400)
        self.assertEqual(body_sin_nit.get("redirigir_a"), "/dashboard_principal.html")

        status_405, _ = peticion_json(
            self.puerto, "POST", "/compras/salud", cuerpo={"x": 1}
        )
        self.assertEqual(status_405, 405)

        status_ok, body_ok = peticion_json(
            self.puerto,
            "GET",
            "/compras/proveedores?nit_empresa=900100001&estado=ACTIVO&limite=10",
            token=self.token_contador,
        )
        self.assertEqual(status_ok, 200)
        self.assertEqual(body_ok["total"], 1)

    @patch("compras.servicios.proveedor_servicio.listar_proveedores", side_effect=RuntimeError("fallo inesperado"))
    @patch("compras.seguridad.cliente_agw.consultar_agw_usuarios", side_effect=simular_agw_con_guardia())
    def test_http_retorna_500_ante_error_inesperado(self, *_mocks):
        status, body = peticion_json(
            self.puerto,
            "GET",
            "/compras/proveedores?nit_empresa=900100001",
            token=self.token_contador,
        )
        self.assertEqual(status, 500)
        self.assertFalse(body["ok"])

    @patch("compras.servicios.proveedor_servicio.obtener_proveedor_por_documento", return_value=None)
    @patch("compras.seguridad.cliente_agw.consultar_agw_usuarios", side_effect=simular_agw_con_guardia())
    def test_mapeo_mysql_error_duplicado_a_409(self, *_mocks):
        err_dup = MySQLError("Duplicate entry")
        err_dup.errno = 1062
        with patch(
            "compras.servicios.proveedor_servicio.crear_proveedor",
            side_effect=err_dup,
        ):
            res = crear_proveedor_servicio(self.token_auxiliar, datos=_datos_proveedor_valido())
            self.assertEqual(res["codigo"], 409)
            self.assertFalse(res["ok"])


if __name__ == "__main__":
    unittest.main()
