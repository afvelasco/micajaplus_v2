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
class Catalogo {
    public function query(string $sql): self {
        if ($sql !== 'SELECT DISTINCT departamento, ciudad FROM deptos_ciudades ORDER BY departamento, ciudad') {
            throw new RuntimeException('Consulta de ubicaciones inesperada.');
        }
        return $this;
    }
    public function fetchAll(): array {
        return getenv('TEST_VACIO') === '1' ? [] : [
            ['departamento' => 'Antioquia', 'ciudad' => 'Medellín'],
            ['departamento' => 'Valle del Cauca', 'ciudad' => 'Tuluá'],
        ];
    }
}
class Runtime {
    public static function authorize(string $token, string $module): array {
        if ($token !== 'valido' || $module !== 'empresas') {
            throw new ApiError('No autorizado.', 401);
        }
        return [];
    }
    public static function database(): Catalogo { return new Catalogo(); }
}
try {
    $result = (new EmpresasBackend())->handle('GET', '/api/v1/ubicaciones', [], [], $argv[1]);
    echo json_encode($result, JSON_THROW_ON_ERROR);
} catch (ApiError $error) {
    echo json_encode(['status' => $error->httpStatus, 'error' => $error->getMessage()], JSON_THROW_ON_ERROR);
}
"""


@unittest.skipUnless(PHP, "PHP no está disponible.")
class UbicacionesPhpTests(unittest.TestCase):
    def ejecutar(self, token="valido", vacio=False):
        result = subprocess.run(
            [PHP, "-r", SCRIPT, token],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
            env={**os.environ, "TEST_VACIO": "1" if vacio else "0"},
        )
        return json.loads(result.stdout)

    def test_catalogo_requiere_sesion(self):
        self.assertEqual(self.ejecutar(token="invalido")["status"], 401)

    def test_devuelve_ubicaciones_del_catalogo(self):
        result = self.ejecutar()
        self.assertEqual(result["status"], 200)
        self.assertEqual(result["body"], [
            {"departamento": "Antioquia", "ciudad": "Medellín"},
            {"departamento": "Valle del Cauca", "ciudad": "Tuluá"},
        ])

    def test_catalogo_vacio_informa_error(self):
        result = self.ejecutar(vacio=True)
        self.assertEqual(result["status"], 503)
        self.assertIn("vacío", result["error"])


if __name__ == "__main__":
    unittest.main()
