from decimal import Decimal
import unittest
from unittest.mock import MagicMock, patch

from compras.tests.soporte import (
    instalar_stub_mysql,
    levantar_servidor_prueba,
    peticion_json,
    simular_agw_con_guardia,
)

instalar_stub_mysql()

from login.seguridad import generar_token_identidad  # noqa: E402
from compras.modelos import CompraModelo, ElementoFacturaCompraModelo  # noqa: E402
from compras.repositorios.factura_compra_repositorio import (  # noqa: E402
    listar_compras,
    obtener_siguiente_codigo_compra,
    obtener_siguiente_numero_elemento,
    registrar_compra_con_elementos,
    verificar_codigo_y_contexto_compra,
)
from compras.servicios import (  # noqa: E402
    obtener_compra_servicio,
    registrar_abono_compra_servicio,
    registrar_compra_servicio,
)
from compras.servidor_compras import crear_enrutador_compras  # noqa: E402


class TestMicroservicioFacturasCompra(unittest.TestCase):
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

    def test_elemento_calcula_valor_bruto_y_valida_fechas(self):
        elem = ElementoFacturaCompraModelo(
            id_elemento_factura="ELM001",
            id_compra="CMP001",
            proveedor_documento="900123456",
            id_codigo_item="ITEM001",
            cantidad_item=3,
            valor_unitario="10000.00",
            valor_neto="35700.00",
        )
        self.assertEqual(elem.valor_bruto, Decimal("30000.00"))

        with self.assertRaises(ValueError):
            CompraModelo(
                id_compra="CMP001",
                nit_empresa="800111222",
                proveedor_documento="900123456",
                fecha_emision="2026-11-10",
                fecha_vencimiento=None,
                forma_pago="CREDITO",
                total_pagado="35700.00",
                saldo_credito_pagado="0.00",
                elementos=(elem,),
            )

        with self.assertRaises(ValueError):
            CompraModelo(
                id_compra="CMP001",
                nit_empresa="800111222",
                proveedor_documento="900123456",
                fecha_emision="2026-11-10",
                fecha_vencimiento="2026-11-01",
                forma_pago="CREDITO",
                total_pagado="35700.00",
                saldo_credito_pagado="0.00",
                elementos=(elem,),
            )

    @patch(
        "compras.seguridad.cliente_agw.consultar_agw_usuarios",
        side_effect=simular_agw_con_guardia(nits_autorizados={"800111222"}),
    )
    def test_bloquea_empresa_no_asignada(self, _agw):
        res = registrar_compra_servicio(
            self.token_auxiliar,
            datos={
                "id_compra": "CMP001",
                "nit_empresa": "800999888",
                "proveedor_documento": "900123456",
                "fecha_emision": "2026-11-11",
                "forma_pago": "CONTADO",
                "total_pagado": "100000.00",
                "elementos": [],
            },
            nit="800999888",
        )
        self.assertEqual(res["codigo"], 403)

    @patch("compras.servicios.factura_compra_servicio.registrar_compra_con_elementos", return_value=True)
    @patch("compras.servicios.factura_compra_servicio.obtener_producto_compra_por_id", return_value={"id_codigo_item": "ITEM001", "proveedor_documento": "900123456"})
    @patch("compras.servicios.factura_compra_servicio.obtener_proveedor_por_documento", return_value={"numero_documento": "900123456", "estado_proveedor": "ACTIVO"})
    @patch("compras.servicios.factura_compra_servicio.existe_empresa_activa", return_value=True)
    @patch("compras.servicios.factura_compra_servicio.obtener_compra_por_id", return_value=None)
    @patch(
        "compras.seguridad.cliente_agw.consultar_agw_usuarios",
        side_effect=simular_agw_con_guardia(nits_autorizados={"800111222"}),
    )
    def test_registrar_compra_con_elementos_exitoso(self, *_mocks):
        status, body = peticion_json(
            self.puerto,
            "POST",
            "/compras/facturas",
            cuerpo={
                "id_compra": "CMP001",
                "nit_empresa": "800111222",
                "proveedor_documento": "900123456",
                "fecha_emision": "2026-11-11",
                "forma_pago": "CREDITO",
                "fecha_vencimiento": "2026-12-11",
                "total_pagado": "200000.00",
                "metodo_pago": "TRANSFERENCIA",
                "saldo_credito_pagado": "50000.00",
                "elementos": [
                    {
                        "id_elemento_factura": "ELM001",
                        "id_codigo_item": "ITEM001",
                        "cantidad_item": 2,
                        "valor_unitario": "100000.00",
                        "valor_neto": "200000.00",
                    }
                ],
            },
            token=self.token_auxiliar,
        )
        self.assertEqual(status, 201)
        self.assertEqual(body["total_elementos"], 1)

    @patch("compras.servicios.factura_compra_servicio.registrar_abono_credito", return_value=True)
    @patch(
        "compras.servicios.factura_compra_servicio.obtener_compra_por_id",
        return_value={
            "id_compra": "CMP001",
            "nit_empresa": "800111222",
            "forma_pago": "CREDITO",
            "total_pagado": Decimal("200000.00"),
            "saldo_credito_pagado": Decimal("50000.00"),
        },
    )
    @patch("compras.seguridad.cliente_agw.consultar_agw_usuarios", side_effect=simular_agw_con_guardia())
    def test_abono_credito_y_consulta(self, *_mocks):
        ok = registrar_abono_compra_servicio(
            self.token_auxiliar,
            id_compra="CMP001",
            datos={"monto_abono": "100000.00", "metodo_pago": "PSE"},
        )
        self.assertEqual(ok["saldo_credito_pagado"], Decimal("150000.00"))
        self.assertEqual(ok["saldo_pendiente"], Decimal("50000.00"))

        exceso = registrar_abono_compra_servicio(
            self.token_auxiliar,
            id_compra="CMP001",
            datos={"monto_abono": "180000.00", "metodo_pago": "PSE"},
        )
        self.assertEqual(exceso["codigo"], 400)

        detalle = obtener_compra_servicio(self.token_auxiliar, id_compra="CMP001")
        self.assertEqual(detalle["codigo"], 200)

    def test_transaccion_commit_y_rollback(self):
        conexion = MagicMock()
        cursor = MagicMock()
        conexion.cursor.return_value = cursor

        elem = ElementoFacturaCompraModelo(
            id_elemento_factura="ELM001",
            id_compra="CMP001",
            proveedor_documento="900123456",
            id_codigo_item="ITEM001",
            valor_neto="50000.00",
        )
        compra = CompraModelo(
            id_compra="CMP001",
            nit_empresa="800111222",
            proveedor_documento="900123456",
            fecha_emision="2026-11-11",
            forma_pago="CONTADO",
            total_pagado="50000.00",
            saldo_credito_pagado="50000.00",
            elementos=(elem,),
        )

        with patch("compras.repositorios.base_repositorio.configuracion.obtener_conexion", return_value=conexion):
            self.assertTrue(registrar_compra_con_elementos(compra))
            conexion.commit.assert_called_once()
            conexion.rollback.assert_not_called()

        conexion.reset_mock()
        cursor.executemany.side_effect = RuntimeError("Fallo detalle")
        with patch("compras.repositorios.base_repositorio.configuracion.obtener_conexion", return_value=conexion):
            with self.assertRaises(RuntimeError):
                registrar_compra_con_elementos(compra)
            conexion.rollback.assert_called_once()
            conexion.commit.assert_not_called()

    @patch("compras.servicios.factura_compra_servicio.listar_compras", return_value=[{"id_compra": "CMP001", "estado": "ANULADA"}])
    @patch("compras.seguridad.cliente_agw.consultar_agw_usuarios", side_effect=simular_agw_con_guardia())
    def test_listar_compras_filtra_por_estado_http(self, _agw, mock_listar):
        status_ok, body_ok = peticion_json(
            self.puerto,
            "GET",
            "/compras/facturas?nit_empresa=800111222&estado=anulada",
            token=self.token_auxiliar,
        )
        self.assertEqual(status_ok, 200)
        self.assertEqual(body_ok["total"], 1)
        self.assertEqual(mock_listar.call_args.kwargs["estado"], "ANULADA")

        status_err, body_err = peticion_json(
            self.puerto,
            "GET",
            "/compras/facturas?nit_empresa=800111222&estado=ELIMINADA",
            token=self.token_auxiliar,
        )
        self.assertEqual(status_err, 400)
        self.assertFalse(body_err["ok"])

    def test_repositorio_listar_compras_sql_por_estado(self):
        conexion = MagicMock()
        cursor = MagicMock()
        cursor.fetchall.return_value = []
        conexion.cursor.return_value = cursor

        with patch("compras.repositorios.base_repositorio.configuracion.obtener_conexion", return_value=conexion):
            listar_compras(estado="ANULADA")
            sql_anulada = cursor.execute.call_args.args[0]
            self.assertIn("EXISTS (", sql_anulada)
            self.assertNotIn("NOT (EXISTS", sql_anulada)

            listar_compras(estado="REGISTRADA")
            sql_registrada = cursor.execute.call_args.args[0]
            self.assertIn("NOT (EXISTS", sql_registrada)

            with self.assertRaises(ValueError):
                listar_compras(estado="OTRO")

    def test_obtener_siguiente_codigo_compra_global_y_elementos(self):
        conexion = MagicMock()
        cursor = MagicMock()
        conexion.cursor.return_value = cursor

        cursor.fetchall.return_value = [
            {"id_compra": "COM000001"},
            {"id_compra": "COM000003"},
            {"id_compra": "COM000015"},
            {"id_compra": "CMP001"},
        ]
        with patch("compras.repositorios.base_repositorio.configuracion.obtener_conexion", return_value=conexion):
            self.assertEqual(obtener_siguiente_codigo_compra(), "COM000016")

            cursor.fetchall.return_value = []
            self.assertEqual(obtener_siguiente_codigo_compra(), "COM000001")

            cursor.fetchall.return_value = [
                {"id_elemento_factura": "EFC000002"},
                {"id_elemento_factura": "EFC000015"},
            ]
            self.assertEqual(obtener_siguiente_numero_elemento(), 16)

    def test_verificar_codigo_y_contexto_compra_repositorio(self):
        conexion = MagicMock()
        cursor = MagicMock()
        conexion.cursor.return_value = cursor

        cursor.fetchall.return_value = [{"id_compra": "COM000003"}, {"id_compra": "COM000015"}]
        cursor.fetchone.side_effect = [
            {"existe": 1},
            {"total_previas": 2, "ultima_compra": "COM000003"},
        ]

        with patch("compras.repositorios.base_repositorio.configuracion.obtener_conexion", return_value=conexion):
            res = verificar_codigo_y_contexto_compra(
                id_compra="COM000003",
                nit_empresa="900100001",
                proveedor_documento="800000001",
                id_codigo_item="CPS000001",
            )
            self.assertEqual(res["siguiente_codigo"], "COM000016")
            self.assertEqual(res["codigo_verificado"], "COM000003")
            self.assertFalse(res["disponible"])
            self.assertEqual(res["compras_previas"], 2)
            self.assertEqual(res["ultima_compra"], "COM000003")

    @patch(
        "compras.servicios.factura_compra_servicio.verificar_codigo_y_contexto_compra",
        return_value={
            "siguiente_codigo": "COM000016",
            "codigo_verificado": "COM000003",
            "disponible": False,
            "compras_previas": 1,
            "ultima_compra": "COM000001",
        },
    )
    @patch("compras.seguridad.cliente_agw.consultar_agw_usuarios", side_effect=simular_agw_con_guardia())
    def test_siguiente_codigo_compra_http_ruta_no_colisiona(self, _agw, mock_verificar):
        status, body = peticion_json(
            self.puerto,
            "GET",
            "/compras/facturas/siguiente-codigo?nit_empresa=900100001&verificar=com000003&proveedor_documento=800000001&id_codigo_item=CPS000001",
            token=self.token_auxiliar,
        )
        self.assertEqual(status, 200)
        self.assertTrue(body["ok"])
        self.assertEqual(body["siguiente_codigo"], "COM000016")
        self.assertFalse(body["disponible"])
        self.assertEqual(body["compras_previas"], 1)
        self.assertEqual(mock_verificar.call_args.kwargs["id_compra"], "COM000003")

        with patch(
            "compras.servicios.factura_compra_servicio.obtener_compra_por_id",
            return_value={"id_compra": "CMP001", "nit_empresa": "800111222"},
        ):
            status_idor, _ = peticion_json(
                self.puerto,
                "GET",
                "/compras/facturas/CMP001?nit_empresa=900100001",
                token=self.token_auxiliar,
            )
            self.assertEqual(status_idor, 404)

    @patch("compras.servicios.factura_compra_servicio.registrar_compra_con_elementos", return_value=True)
    @patch("compras.servicios.factura_compra_servicio.obtener_siguiente_numero_elemento", return_value=16)
    @patch("compras.servicios.factura_compra_servicio.obtener_siguiente_codigo_compra", return_value="COM000016")
    @patch("compras.servicios.factura_compra_servicio.obtener_producto_compra_por_id", return_value={"id_codigo_item": "CPS000001", "proveedor_documento": "800000001"})
    @patch("compras.servicios.factura_compra_servicio.obtener_proveedor_por_documento", return_value={"numero_documento": "800000001", "estado_proveedor": "ACTIVO"})
    @patch("compras.servicios.factura_compra_servicio.existe_empresa_activa", return_value=True)
    @patch("compras.servicios.factura_compra_servicio.obtener_compra_por_id", return_value=None)
    @patch("compras.seguridad.cliente_agw.consultar_agw_usuarios", side_effect=simular_agw_con_guardia())
    def test_registrar_compra_con_id_y_elementos_auto(self, _agw, _get, _emp, _prov, _item, _sig_c, _sig_e, mock_reg):
        res = registrar_compra_servicio(
            self.token_auxiliar,
            datos={
                "id_compra": "AUTO",
                "nit_empresa": "900100001",
                "proveedor_documento": "800000001",
                "fecha_emision": "2026-12-07",
                "forma_pago": "CONTADO",
                "total_pagado": "9996.00",
                "elementos": [
                    {
                        "id_elemento_factura": "AUTO",
                        "id_codigo_item": "CPS000001",
                        "cantidad_item": 1,
                        "valor_unitario": "8400.00",
                        "valor_neto": "9996.00",
                    }
                ],
            },
        )
        self.assertEqual(res["codigo"], 201)
        self.assertEqual(res["id_compra"], "COM000016")
        compra_guardada = mock_reg.call_args.args[0]
        self.assertEqual(compra_guardada.elementos[0].id_elemento_factura, "EFC000016")

    @patch("compras.servicios.factura_compra_servicio.obtener_siguiente_codigo_compra", return_value="COM000016")
    @patch("compras.servicios.factura_compra_servicio.obtener_compra_por_id", return_value={"id_compra": "COM000003"})
    @patch("compras.seguridad.cliente_agw.consultar_agw_usuarios", side_effect=simular_agw_con_guardia())
    def test_registrar_compra_duplicada_sugiere_siguiente_codigo(self, *_mocks):
        res = registrar_compra_servicio(
            self.token_auxiliar,
            datos={
                "id_compra": "COM000003",
                "nit_empresa": "900100001",
                "proveedor_documento": "800000001",
                "fecha_emision": "2026-12-07",
                "forma_pago": "CONTADO",
                "total_pagado": "9996.00",
                "elementos": [],
            },
        )
        self.assertEqual(res["codigo"], 409)
        self.assertIn("COM000003", res["error"])
        self.assertEqual(res["siguiente_codigo"], "COM000016")

    @patch("compras.servicios.factura_compra_servicio.validar_cuenta_con_subcuenta", return_value=None)
    @patch("compras.servicios.factura_compra_servicio.existe_subcuenta_puc", return_value=True)
    @patch("compras.servicios.factura_compra_servicio.registrar_compra_con_elementos", return_value=True)
    @patch("compras.servicios.factura_compra_servicio.obtener_siguiente_numero_elemento", return_value=1)
    @patch("compras.servicios.factura_compra_servicio.obtener_siguiente_codigo_compra", return_value="COM000001")
    @patch("compras.servicios.factura_compra_servicio.obtener_producto_compra_por_id", return_value={"id_codigo_item": "CPS000006", "proveedor_documento": "800000006", "monto_iva": "0.1900"})
    @patch("compras.servicios.factura_compra_servicio.obtener_proveedor_por_documento", return_value={"numero_documento": "800000006", "estado_proveedor": "ACTIVO"})
    @patch("compras.servicios.factura_compra_servicio.existe_empresa_activa", return_value=True)
    @patch("compras.servicios.factura_compra_servicio.obtener_compra_por_id", return_value=None)
    @patch("compras.seguridad.cliente_agw.consultar_agw_usuarios", side_effect=simular_agw_con_guardia())
    def test_registrar_compra_recalcula_monto_total_manipulado(self, _agw, _get, _emp, _prov, _item, _sig_c, _sig_e, mock_reg, _puc, _cuenta):
        res = registrar_compra_servicio(
            self.token_auxiliar,
            datos={
                "id_compra": "AUTO",
                "nit_empresa": "900100001",
                "proveedor_documento": "800000006",
                "subcuenta": "110505",
                "fecha_emision": "2026-12-08",
                "fecha_vencimiento": None,
                "forma_pago": "CONTADO",
                "monto_prod_iva": "0.0000",
                "monto_prod_retencion": "0.0000",
                "total_pagado": "1.00",
                "metodo_pago": "TRANSFERENCIA",
                "saldo_credito_pagado": "1.00",
                "elementos": [
                    {
                        "id_elemento_factura": "AUTO",
                        "id_codigo_item": "CPS000006",
                        "porcentaje_iva_aplicado": 0.19,
                        "subcuenta": "110505",
                        "codigo_cuenta": "1105",
                        "cantidad_item": 2,
                        "valor_unitario": "5000.00",
                        "valor_bruto": "10000.00",
                        "valor_neto": "11900.00"
                    }
                ]
            },
        )
        self.assertEqual(res["codigo"], 201)
        compra_guardada = mock_reg.call_args.args[0]
        self.assertEqual(compra_guardada.total_pagado, Decimal("11900.00"))
        self.assertEqual(compra_guardada.saldo_credito_pagado, Decimal("11900.00"))
        self.assertEqual(compra_guardada.monto_prod_iva, Decimal("0.1900"))
        self.assertEqual(compra_guardada.elementos[0].valor_bruto, Decimal("10000.00"))
        self.assertEqual(compra_guardada.elementos[0].valor_neto, Decimal("11900.00"))


if __name__ == "__main__":
    unittest.main()

