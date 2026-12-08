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
from compras.servicios import listar_notas_compra_servicio  # noqa: E402
from compras.servidor_compras import crear_enrutador_compras  # noqa: E402


class TestMicroservicioNotasContables(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.servidor, cls.puerto = levantar_servidor_prueba(
            "compras", crear_enrutador_compras()
        )
        cls.token_auxiliar = generar_token_identidad("USR001", "AUXILIAR", uso="SESION")
        cls.token_contador = generar_token_identidad("USR010", "CONTADOR", uso="SESION")

    @classmethod
    def tearDownClass(cls):
        cls.servidor.shutdown()
        cls.servidor.server_close()

    @patch("compras.servicios.nota_contable_servicio.registrar_nota_contable_compra", return_value=True)
    @patch("compras.servicios.nota_contable_servicio.obtener_nota_contable_por_id", return_value=None)
    @patch("compras.servicios.nota_contable_servicio.obtener_compra_por_id", return_value={"id_compra": "CMP001", "nit_empresa": "800111222"})
    @patch("compras.seguridad.cliente_agw.consultar_agw_usuarios", side_effect=simular_agw_con_guardia())
    def test_registrar_y_listar_notas_http(self, *_mocks):
        payload = {
            "id_nota": "NC001",
            "id_compra": "CMP001",
            "tipo_nota": "CREDITO",
            "valor_modificacion": "25000.00",
            "fecha": "2026-11-11",
        }
        status_403, _ = peticion_json(
            self.puerto,
            "POST",
            "/compras/notas-contables?nit_empresa=800111222",
            cuerpo=payload,
            token=self.token_auxiliar,
        )
        self.assertEqual(status_403, 403)

        status, body = peticion_json(
            self.puerto,
            "POST",
            "/compras/notas-contables?nit_empresa=800111222",
            cuerpo=payload,
            token=self.token_contador,
        )
        self.assertEqual(status, 201)
        self.assertTrue(body["ok"])

        status_idor, _ = peticion_json(
            self.puerto,
            "POST",
            "/compras/notas-contables?nit_empresa=900999999",
            cuerpo=payload,
            token=self.token_contador,
        )
        self.assertEqual(status_idor, 404)

        with patch(
            "compras.servicios.nota_contable_servicio.listar_notas_por_compra",
            return_value=[{"id_nota": "NC001", "tipo_nota": "CREDITO"}],
        ):
            res = listar_notas_compra_servicio(
                self.token_auxiliar, id_compra="CMP001", nit="800111222"
            )
            self.assertEqual(res["codigo"], 200)
            self.assertEqual(res["total"], 1)

            res_idor = listar_notas_compra_servicio(
                self.token_auxiliar, id_compra="CMP001", nit="900999999"
            )
            self.assertEqual(res_idor["codigo"], 404)

    @patch(
        "compras.servicios.nota_contable_servicio.obtener_compra_por_id",
        return_value={"id_compra": "CMP001", "nit_empresa": "800111222"},
    )
    @patch(
        "compras.servicios.nota_contable_servicio.obtener_nota_contable_por_id",
        return_value={"id_nota": "NC001", "id_compra": "CMP001", "tipo_nota": "CREDITO"},
    )
    @patch("compras.seguridad.cliente_agw.consultar_agw_usuarios", side_effect=simular_agw_con_guardia())
    def test_obtener_nota_por_id_http(self, *_mocks):
        status, body = peticion_json(
            self.puerto,
            "GET",
            "/compras/notas-contables/NC001?nit_empresa=800111222",
            token=self.token_auxiliar,
        )
        self.assertEqual(status, 200)
        self.assertEqual(body["nota_contable"]["id_nota"], "NC001")

        status_idor, _ = peticion_json(
            self.puerto,
            "GET",
            "/compras/notas-contables/NC001?nit_empresa=900999999",
            token=self.token_auxiliar,
        )
        self.assertEqual(status_idor, 404)


if __name__ == "__main__":
    unittest.main()
