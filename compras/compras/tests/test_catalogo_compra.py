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
from compras.modelos import CompraProductoServicioModelo  # noqa: E402
from compras.servicios import crear_producto_compra_servicio  # noqa: E402
from compras.servidor_compras import crear_enrutador_compras  # noqa: E402


class TestMicroservicioCatalogoCompra(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.servidor, cls.puerto = levantar_servidor_prueba(
            "compras", crear_enrutador_compras()
        )
        cls.token_auxiliar = generar_token_identidad("USR001", "AUXILIAR", uso="SESION")

    @classmethod
    def tearDownClass(cls):
        cls.servidor.shutdown()
        cls.servidor.server_close()

    def test_modelo_rechaza_iva_fuera_de_rango_decimal_6_4(self):
        with self.assertRaises(ValueError):
            CompraProductoServicioModelo(
                id_codigo_item="ITEM001",
                nombre_pro_ser="Resma Papel",
                tipo="PRODUCTO",
                proveedor_documento="900123456",
                precio_compra="15000.00",
                monto_iva="150.0000",
            )

    @patch("compras.servicios.catalogo_compra_servicio.crear_producto_compra", return_value=True)
    @patch("compras.servicios.catalogo_compra_servicio.existe_subcuenta_puc", return_value=True)
    @patch("compras.servicios.catalogo_compra_servicio.obtener_proveedor_por_documento", return_value={"numero_documento": "900123456", "estado_proveedor": "ACTIVO"})
    @patch("compras.servicios.catalogo_compra_servicio.obtener_producto_compra_por_id", return_value=None)
    @patch("compras.seguridad.cliente_agw.consultar_agw_usuarios", side_effect=simular_agw_con_guardia())
    def test_crear_producto_compra_exitoso(self, *_mocks):
        res = crear_producto_compra_servicio(
            self.token_auxiliar,
            datos={
                "id_codigo_item": "ITEM001",
                "nombre_pro_ser": "Toner HP",
                "tipo": "PRODUCTO",
                "proveedor_documento": "900123456",
                "subcuenta": "143501",
                "precio_compra": "120000.00",
                "monto_iva": "19.0000",
            },
        )
        self.assertEqual(res["codigo"], 201)
        self.assertTrue(res["ok"])

    @patch("compras.servicios.catalogo_compra_servicio.actualizar_producto_compra", return_value=True)
    @patch(
        "compras.servicios.catalogo_compra_servicio.obtener_producto_compra_por_id",
        return_value={"id_codigo_item": "ITEM001", "nit_empresa": "900100001"},
    )
    @patch("compras.seguridad.cliente_agw.consultar_agw_usuarios", side_effect=simular_agw_con_guardia())
    def test_actualizar_producto_compra_http(self, *_mocks):
        status, body = peticion_json(
            self.puerto,
            "PATCH",
            "/compras/productos-servicios/ITEM001?nit_empresa=900100001",
            cuerpo={"precio_compra": "135000.00"},
            token=self.token_auxiliar,
        )
        self.assertEqual(status, 200)
        self.assertTrue(body["ok"])

        status_idor, _ = peticion_json(
            self.puerto,
            "PATCH",
            "/compras/productos-servicios/ITEM001?nit_empresa=800999888",
            cuerpo={"precio_compra": "135000.00"},
            token=self.token_auxiliar,
        )
        self.assertEqual(status_idor, 404)

    @patch("compras.servicios.catalogo_compra_servicio.crear_producto_compra", return_value=True)
    @patch("compras.servicios.puc_validacion.obtener_subcuenta_puc", return_value={"cod_subcuenta": "143501", "cod_cuenta": "1435"})
    @patch("compras.servicios.catalogo_compra_servicio.existe_subcuenta_puc", return_value=True)
    @patch("compras.servicios.catalogo_compra_servicio.obtener_proveedor_por_documento", return_value={"numero_documento": "900123456", "estado_proveedor": "ACTIVO"})
    @patch("compras.servicios.catalogo_compra_servicio.obtener_producto_compra_por_id", return_value=None)
    @patch("compras.seguridad.cliente_agw.consultar_agw_usuarios", side_effect=simular_agw_con_guardia())
    def test_codigo_cuenta_debe_corresponder_a_subcuenta(self, *_mocks):
        base = {
            "id_codigo_item": "ITEM001",
            "nombre_pro_ser": "Toner HP",
            "tipo": "PRODUCTO",
            "proveedor_documento": "900123456",
            "subcuenta": "143501",
            "precio_compra": "120000.00",
        }
        ok = crear_producto_compra_servicio(
            self.token_auxiliar, datos={**base, "codigo_cuenta": "1435"}
        )
        self.assertEqual(ok["codigo"], 201)

        distinta = crear_producto_compra_servicio(
            self.token_auxiliar, datos={**base, "codigo_cuenta": "1105"}
        )
        self.assertEqual(distinta["codigo"], 400)

        sin_subcuenta = crear_producto_compra_servicio(
            self.token_auxiliar,
            datos={**base, "subcuenta": None, "codigo_cuenta": "1435"},
        )
        self.assertEqual(sin_subcuenta["codigo"], 400)


if __name__ == "__main__":
    unittest.main()
