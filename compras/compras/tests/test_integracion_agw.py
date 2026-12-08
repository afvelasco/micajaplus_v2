from http.server import ThreadingHTTPServer
import threading
import unittest
from unittest.mock import patch

from compras.tests.soporte import (
    instalar_stub_mysql,
    levantar_servidor_prueba,
    peticion_json,
)

instalar_stub_mysql()

from login.seguridad import generar_token_identidad  # noqa: E402
from login.servidor_agw import ManejadorAGWUsuarios  # noqa: E402
from compras.servidor_compras import crear_enrutador_compras  # noqa: E402


class TestIntegracionHTTPConAGW(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.agw_srv = ThreadingHTTPServer(("127.0.0.1", 0), ManejadorAGWUsuarios)
        cls.agw_puerto = cls.agw_srv.server_address[1]
        cls.agw_hilo = threading.Thread(target=cls.agw_srv.serve_forever, daemon=True)
        cls.agw_hilo.start()

        cls.compras_srv, cls.compras_puerto = levantar_servidor_prueba(
            "compras", crear_enrutador_compras()
        )
        cls.token_contador = generar_token_identidad("USR010", "CONTADOR", uso="SESION")
        cls.token_vendedor = generar_token_identidad("USR003", "VENDEDORES", uso="SESION")

    @classmethod
    def tearDownClass(cls):
        cls.compras_srv.shutdown()
        cls.compras_srv.server_close()
        cls.agw_srv.shutdown()
        cls.agw_srv.server_close()

    @patch("compras.servicios.proveedor_servicio.listar_proveedores", return_value=[{"numero_documento": "900123456"}])
    @patch("login.servidor_agw.cerrar_conexion_request")
    @patch("login.servidor_agw.iniciar_conexion_request")
    @patch("servicios.autenticacion_servicio.verificar_vinculo_activo", return_value={"rol": "CONTADOR", "estado": "ACTIVO"})
    @patch("servicios.autenticacion_servicio.obtener_por_id", return_value={"id_usuario": "USR010", "nombre": "Ana", "estado": "ACTIVO", "rol": "CONTADOR"})
    def test_flujo_real_compras_hacia_agw_login(self, *_mocks):
        url_test = f"http://127.0.0.1:{self.agw_puerto}/agw/verificar-acceso"
        with patch("compras.seguridad.cliente_agw.URL_AGW_USUARIOS", url_test):
            status_401, body_401 = peticion_json(
                self.compras_puerto, "GET", "/compras/proveedores"
            )
            self.assertEqual(status_401, 401)
            self.assertEqual(body_401.get("redirigir_a"), "/index.html")

            status_403, body_403 = peticion_json(
                self.compras_puerto,
                "GET",
                "/compras/proveedores",
                token=self.token_vendedor,
            )
            self.assertEqual(status_403, 403)
            self.assertEqual(body_403.get("redirigir_a"), "/empresas")

            status_sin_nit, body_sin_nit = peticion_json(
                self.compras_puerto,
                "GET",
                "/compras/proveedores",
                token=self.token_contador,
            )
            self.assertEqual(status_sin_nit, 400)
            self.assertEqual(body_sin_nit.get("redirigir_a"), "/dashboard_principal.html")

            status_200, body_200 = peticion_json(
                self.compras_puerto,
                "GET",
                "/compras/proveedores?nit_empresa=900100001",
                token=self.token_contador,
            )
            self.assertEqual(status_200, 200)
            self.assertEqual(body_200["total"], 1)


if __name__ == "__main__":
    unittest.main()
