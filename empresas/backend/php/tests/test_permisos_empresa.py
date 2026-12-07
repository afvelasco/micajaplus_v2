import json
import os
from pathlib import Path
import shutil
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[4]
PHP = shutil.which("php")
SCRIPT = r"""
require 'empresas/backend/php/ExcepcionesDominio.php';
require 'empresas/backend/php/EmpresasBackend.php';
class Runtime {
    public static function authorize(string $token, string $module, string $nit = ''): array {
        return [
            'rol' => getenv('TEST_GLOBAL_ROLE') ?: 'AUXILIAR',
            'rol_en_empresa' => getenv('TEST_COMPANY_ROLE') ?: 'AUXILIAR',
        ];
    }
    public static function companyHeader(): string {
        return getenv('TEST_COMPANY_NIT') ?: '';
    }
}
$backend = new EmpresasBackend();
try {
    $result = $backend->handle($argv[1], $argv[2], [], [], 'test-token');
    echo json_encode($result, JSON_THROW_ON_ERROR);
} catch (Throwable $error) {
    echo json_encode([
        'status' => $error instanceof ExcepcionDominio ? $error->httpStatus : 500,
        'error' => $error->getMessage(),
    ], JSON_THROW_ON_ERROR);
}
"""


@unittest.skipUnless(PHP, "PHP no está disponible.")
class PermisosEmpresaPhpTests(unittest.TestCase):
    def ejecutar(self, method, path, **variables):
        env = {
            **os.environ,
            "TEST_GLOBAL_ROLE": variables.get("global_role", "AUXILIAR"),
            "TEST_COMPANY_ROLE": variables.get("company_role", "AUXILIAR"),
            "TEST_COMPANY_NIT": variables.get("company_nit", ""),
        }
        result = subprocess.run(
            [PHP, "-r", SCRIPT, method, path],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
            env=env,
        )
        return json.loads(result.stdout)

    def test_contador_global_puede_crear_sin_empresa_seleccionada(self):
        result = self.ejecutar(
            "GET",
            "/api/v1/permisos/empresas",
            global_role="CONTADOR",
        )

        self.assertEqual(result["status"], 200)
        self.assertEqual(result["body"]["rol"], "CONTADOR")
        self.assertTrue(result["body"]["puede_crear"])
        self.assertFalse(result["body"]["puede_editar"])

    def test_auxiliar_no_puede_crear_empresa(self):
        result = self.ejecutar("GET", "/api/v1/permisos/empresas")

        self.assertFalse(result["body"]["puede_crear"])

    def test_permiso_de_empresa_usa_rol_del_vinculo(self):
        result = self.ejecutar(
            "GET",
            "/api/v1/permisos/empresas",
            company_nit="901548231",
            company_role="CONTADOR",
        )

        self.assertFalse(result["body"]["puede_crear"])
        self.assertTrue(result["body"]["puede_editar"])
        self.assertTrue(result["body"]["puede_eliminar"])

    def test_backend_php_rechaza_al_auxiliar_al_crear(self):
        result = self.ejecutar("POST", "/api/v1/empresas")

        self.assertEqual(result["status"], 403)
        self.assertIn("CONTADOR", result["error"])


if __name__ == "__main__":
    unittest.main()
