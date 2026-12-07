import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


ROOT = Path(__file__).resolve().parents[4]


class Upstream(BaseHTTPRequestHandler):
    def handle_request(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        if self.path == "/agw/no-disponible":
            self.connection.shutdown(socket.SHUT_RDWR)
            self.connection.close()
            return
        if self.path == "/codigo.html":
            response = {}
            self.send_response(302)
            self.send_header("Location", "/index.html")
        elif self.path == "/agw/logout":
            response = {"path": self.path, "body": body.decode()}
            self.send_response(200)
            self.send_header("Set-Cookie", "agw_sesion=; Path=/; Max-Age=0")
        elif self.path == "/agw/login":
            response = {
                "ok": True,
                "token": "test-token",
                "redirigir_a": "http://internal.example:9999/dashboard",
            }
            self.send_response(200)
            self.send_header("Set-Cookie", "agw_sesion=test-token; Path=/; HttpOnly")
        elif self.path == "/index.html":
            response = {"page": "login"}
            self.send_response(200)
        else:
            response = {
                "method": self.command,
                "path": self.path,
                "authorization": self.headers.get("Authorization"),
                "nit": self.headers.get("X-Nit-Empresa"),
                "empresa_nit": self.headers.get("X-Empresa-Nit"),
                "company": self.headers.get("X-Company-NIT"),
                "body": body.decode(),
            }
            self.send_response(201)
            self.send_header("Location", "/api/v1/empresas/123")
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(response).encode())

    do_GET = handle_request
    do_POST = handle_request
    do_PUT = handle_request
    do_DELETE = handle_request

    def log_message(self, format, *args):
        pass


class EntradaWebTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        php = shutil.which("php")
        if php is None:
            raise unittest.SkipTest("PHP no está disponible.")
        cls.temp = tempfile.TemporaryDirectory()
        temp_root = Path(cls.temp.name) / "empresas"
        php_dir = temp_root / "backend" / "php"
        frontend = temp_root / "frontend"
        php_dir.mkdir(parents=True)
        frontend.mkdir()
        sales_root = Path(cls.temp.name) / "ventas" / "Frontend"
        sales_page = sales_root / "screen_ventas"
        sales_page.mkdir(parents=True)
        (sales_page / "ventas.html").write_text("<h1>Ventas</h1>", encoding="utf-8")
        sales_scripts = sales_root / "js"
        sales_scripts.mkdir(parents=True)
        (sales_scripts / "app.js").write_text("window.salesReady = true;", encoding="utf-8")
        for name in ("entrada_web.php", "Runtime.php"):
            shutil.copy(ROOT / "empresas" / "backend" / "php" / name, php_dir / name)
        (frontend / "dashboard_principal.html").write_text("dashboard", encoding="utf-8")
        cls.upstream = ThreadingHTTPServer(("127.0.0.1", 0), Upstream)
        cls.thread = threading.Thread(target=cls.upstream.serve_forever, daemon=True)
        cls.thread.start()
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            gateway_port = sock.getsockname()[1]
        cls.url = f"http://127.0.0.1:{gateway_port}"
        port = str(cls.upstream.server_port)
        env = os.environ.copy()
        env.update({
            "URL_BASE_AGW_USUARIOS": f"http://127.0.0.1:{port}",
            "PUERTO_MS_EMPRESAS": port,
            "PUERTO_MS_SALDOS": port,
            "PUERTO_MS_ARTICULOS": port,
            "PUERTO_MS_VENTAS": port,
        })
        cls.process = subprocess.Popen(
            [php, "-S", f"127.0.0.1:{gateway_port}", "-t", str(frontend),
            str(php_dir / "entrada_web.php")],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            env=env,
        )
        for _ in range(50):
            try:
                with urllib.request.urlopen(cls.url + "/dashboard_principal.html", timeout=1):
                    return
            except (OSError, urllib.error.URLError):
                if cls.process.poll() is not None:
                    break
                time.sleep(0.1)
        cls.tearDownClass()
        raise RuntimeError("No fue posible iniciar la entrada web PHP.")

    @classmethod
    def tearDownClass(cls):
        cls.process.terminate()
        cls.process.wait(timeout=5)
        cls.process.stderr.close()
        cls.upstream.shutdown()
        cls.upstream.server_close()
        cls.thread.join()
        cls.temp.cleanup()

    def test_login_no_expone_destino_interno_y_conserva_cookie(self):
        request = urllib.request.Request(
            self.url + "/agw/login", data=b"{}", headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(request) as response:
            result = json.load(response)
            self.assertEqual(result["redirigir_a"], "/dashboard_principal.html")
            self.assertEqual(result["token"], "test-token")
            self.assertIn("agw_sesion=test-token", response.headers["Set-Cookie"])
        with urllib.request.urlopen(self.url + "/auth/index.html") as response:
            self.assertEqual(json.load(response), {"page": "login"})

    def test_redireccion_agw_a_pagina_publica_se_mapea_a_prefijo_x(self):
        class SinRedireccion(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                return None

        opener = urllib.request.build_opener(SinRedireccion)
        with self.assertRaises(urllib.error.HTTPError) as error:
            opener.open(self.url + "/x/codigo.html")
        with error.exception as response:
            self.assertEqual(response.code, 302)
            self.assertEqual(response.headers.get("Location"), "/x/index.html")

    def test_logout_agw_se_reenvia_y_conserva_cookie_de_cierre(self):
        request = urllib.request.Request(
            self.url + "/agw/logout",
            data=b'{"token":"test-token"}',
            headers={
                "Authorization": "Bearer test-token",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(request) as response:
            result = json.load(response)
            self.assertEqual(response.status, 200)
            self.assertEqual(result["path"], "/agw/logout")
            self.assertEqual(result["body"], '{"token":"test-token"}')
            self.assertIn("Max-Age=0", response.headers["Set-Cookie"])

    def test_servicios_conservan_metodo_parametros_y_encabezados(self):
        for service in ("empresas", "saldos", "articulos"):
            with self.subTest(service=service):
                request = urllib.request.Request(
                    self.url + f"/servicios/{service}/empresas?limit=3",
                    data=b'{"nit":"123"}',
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": "Bearer test-token",
                        "X-Company-NIT": "123",
                        "X-Nit-Empresa": "123",
                        "X-Empresa-Nit": "123",
                    },
                )
                with urllib.request.urlopen(request) as response:
                    result = json.load(response)
                    self.assertEqual(response.status, 201)
                    self.assertEqual(response.headers["Location"],
                                    f"/servicios/{service}/empresas/123")
                    self.assertEqual(result["path"], "/api/v1/empresas?limit=3")
                    self.assertEqual(result["method"], "POST")
                    self.assertEqual(result["authorization"], "Bearer test-token")
                    self.assertEqual(result["company"], "123")
                    self.assertEqual(result["body"], '{"nit":"123"}')

    def test_api_ventas_reenvia_la_ruta_original_y_el_contexto(self):
        body = b'{"nit_empresa":"123"}'
        request = urllib.request.Request(
            self.url + "/api/v1/ventas/articulos?estado=ACTIVO",
            data=body,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer test-token",
                "X-Nit-Empresa": "123",
                "X-Empresa-Nit": "123",
                "X-Company-NIT": "123",
            },
        )
        with urllib.request.urlopen(request) as response:
                    result = json.load(response)
                    self.assertEqual(response.status, 201)
                    self.assertEqual(result["path"], "/api/v1/ventas/articulos?estado=ACTIVO")
                    self.assertEqual(result["method"], "POST")
                    self.assertEqual(result["authorization"], "Bearer test-token")
                    self.assertEqual(result["nit"], "123")
                    self.assertEqual(result["empresa_nit"], "123")
                    self.assertEqual(result["company"], "123")
                    self.assertEqual(result["body"], body.decode())
        
    def test_api_ventas_acepta_facturas_mayores_a_8_kb(self):
        body = b'{"items":["' + (b"x" * 9000) + b'"]}'
        request = urllib.request.Request(
            self.url + "/api/v1/ventas/registrar",
            data=body,
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request) as response:
            result = json.load(response)
            self.assertEqual(response.status, 201)
            self.assertEqual(result["body"], body.decode())

    def test_saldo_historico_acepta_imagenes_mayores_a_8_kb(self):
        body = b'{"imagen_balance_general":"data:image/png;base64,' + (b"A" * 20000) + b'"}'
        request = urllib.request.Request(
            self.url + "/x/a4",
            data=body,
            method="POST",
            headers={"Authorization": "Bearer test-token", "Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request) as response:
            result = json.load(response)
            self.assertEqual(response.status, 201)
            self.assertEqual(result["path"], "/api/v1/saldos-iniciales")
            self.assertEqual(result["body"], body.decode())
        
    def test_api_ventas_no_intercepta_prefijos_similares(self):
        request = urllib.request.Request(self.url + "/api/v1/ventas-extra", method="GET")
        with self.assertRaises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(request)
        with error.exception as response:
            self.assertEqual(response.code, 404)
        
    def test_frontend_ventas_se_sirve_desde_la_entrada_compartida(self):
        with urllib.request.urlopen(
            self.url + "/ventas/Frontend/screen_ventas/ventas.html"
        ) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(response.headers.get_content_type(), "text/html")
            self.assertEqual(response.read(), b"<h1>Ventas</h1>")

        with urllib.request.urlopen(self.url + "/ventas/Frontend/js/app.js") as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(response.headers.get_content_type(), "application/javascript")
            self.assertEqual(response.read(), b"window.salesReady = true;")
    def test_identificadores_resuelven_operaciones_y_preservan_solicitud(self):
        cases = [
            ("c0", "GET", "/api/v1/codigos-ciiu"),
            ("c1", "GET", "/api/v1/permisos/empresas"),
            ("c2/123", "DELETE", "/api/v1/empresas/123"),
            ("c3", "GET", "/api/v1/ubicaciones"),
            ("a0", "GET", "/api/v1/mipyme"),
            ("a1", "POST", "/api/v1/mipyme/calcular-clasificacion"),
            ("a2", "GET", "/api/v1/saldos-iniciales/subcuentas"),
            ("a3", "GET", "/api/v1/empresas"),
            ("a3", "POST", "/api/v1/empresas"),
            ("a4", "POST", "/api/v1/saldos-iniciales"),
            ("a5/ABC", "POST", "/api/v1/saldos-iniciales/ABC/consolidar"),
            ("a6/123", "GET", "/api/v1/empresas/123"),
            ("a6/123", "PUT", "/api/v1/empresas/123"),
            ("a7/ABC", "GET", "/api/v1/mipyme/ABC"),
            ("a8/123", "GET", "/api/v1/saldos-iniciales/empresa/123"),
            ("a9/123", "GET", "/api/v1/empresas/123/dashboard"),
            ("b1", "GET", "/api/v1/articulos"),
            ("b1", "POST", "/api/v1/articulos"),
            ("b2/ABC", "PUT", "/api/v1/articulos/ABC"),
            ("v1", "POST", "/agw/verificar-acceso"),
        ]
        for operation, method, expected in cases:
            with self.subTest(operation=operation, method=method):
                body = b'{"value":1}' if method != "GET" else None
                request = urllib.request.Request(
                    self.url + f"/x/{operation}?limit=3", data=body, method=method,
                    headers={"Authorization": "Bearer test-token", "X-Company-NIT": "123",
                            "Content-Type": "application/json"},
                )
                with urllib.request.urlopen(request) as response:
                    result = json.load(response)
                    self.assertEqual(result["path"], expected + "?limit=3")
                    self.assertEqual(result["method"], method)
                    self.assertEqual(result["authorization"], "Bearer test-token")
                    self.assertEqual(result["company"], "123")
                    self.assertEqual(result["body"], body.decode() if body else "")
                    self.assertIsNone(response.headers.get("Location"))

    def test_identificadores_invalidos_y_metodos_incompatibles(self):
        cases = [
            ("/x/b0", "GET", 404),
            ("/x/a3", "DELETE", 405),
            ("/x/a6", "GET", 400),
            ("/x/a6/123%2F456", "GET", 400),
            ("/x/a3/123", "GET", 400),
        ]
        for path, method, expected in cases:
            with self.subTest(path=path, method=method):
                request = urllib.request.Request(self.url + path, method=method)
                with self.assertRaises(urllib.error.HTTPError) as error:
                    urllib.request.urlopen(request)
                with error.exception as response:
                    self.assertEqual(response.code, expected)

    def test_login_tambien_disponible_en_identificador(self):
        for path in ("/x/l", "/x/index.html"):
            with self.subTest(path=path):
                with urllib.request.urlopen(self.url + path) as response:
                    self.assertEqual(json.load(response), {"page": "login"})

    def test_rechaza_traversal_y_archivos_fuera_del_frontend(self):
        for path in ("/auth/%2e%2e/Runtime.php", "/servicios/empresas/%2e%2e/health",
                    "/Runtime.php", "/auth/php/consultar_usuarios.php"):
            with self.subTest(path=path):
                with self.assertRaises(urllib.error.HTTPError) as error:
                    urllib.request.urlopen(self.url + path)
                self.assertIn(error.exception.code, (400, 404))
                error.exception.close()

    def test_servicio_no_disponible_devuelve_502_sin_direccion_interna(self):
        request = urllib.request.Request(self.url + "/agw/no-disponible", data=b"{}")
        with self.assertRaises(urllib.error.HTTPError) as error:
            urllib.request.urlopen(request)
        with error.exception as response:
            self.assertEqual(response.code, 502)
            body = response.read().decode()
            self.assertIn("no está disponible", body)
            self.assertNotIn(str(self.upstream.server_port), body)


if __name__ == "__main__":
    unittest.main()
