import json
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
    public static function database(): never {
        throw new RuntimeException('persistence reached');
    }
}
$method = new ReflectionMethod(EmpresasBackend::class, 'createCompany');
$data = json_decode($argv[1], true, 512, JSON_THROW_ON_ERROR);
try {
    $method->invoke(new EmpresasBackend(), $data, [], 'test');
    echo json_encode(['type' => 'unexpected']);
} catch (Throwable $error) {
    echo json_encode(['type' => get_class($error), 'message' => $error->getMessage()]);
}
"""
CIIU_SCRIPT = r"""
require 'empresas/backend/php/ExcepcionesDominio.php';
require 'empresas/backend/php/EmpresasBackend.php';
$method = new ReflectionMethod(EmpresasBackend::class, 'normalizeCiiuCode');
$method->setAccessible(true);
$backend = new EmpresasBackend();
$values = ['6201 - Actividad', '123 - Actividad', '0113', 'sin código'];
echo json_encode(array_map(
    static fn(string $value): string => $method->invoke($backend, $value),
    $values
));
"""


@unittest.skipUnless(PHP, "PHP no está disponible.")
class ValidacionNitEmpresaTests(unittest.TestCase):
    def validar(self, nit, dv):
        result = subprocess.run(
            [PHP, "-r", SCRIPT, json.dumps({"nit": nit, "dv": dv})],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        return json.loads(result.stdout)

    def test_rechaza_nit_invalido_antes_de_consultar_base(self):
        for nit in ("00000000", "000000000", "00000000000", "1234567", "1234567890", "12345678a"):
            with self.subTest(nit=nit):
                result = self.validar(nit, "0")
                self.assertEqual(result["type"], "ApiError")
                self.assertIn("8 o 9 dígitos", result["message"])

    def test_acepta_nit_no_nulo_con_dv_correcto(self):
        for nit, dv in (("901548231", "6"), ("90173856", "7"), ("000000001", "8")):
            with self.subTest(nit=nit):
                result = self.validar(nit, dv)
                self.assertEqual(result, {"type": "RuntimeException", "message": "persistence reached"})

    def test_rechaza_dv_incorrecto_o_con_mas_de_un_digito(self):
        for dv in ("9", "00"):
            with self.subTest(dv=dv):
                result = self.validar("901548231", dv)
                self.assertEqual(result["type"], "ApiError")
                self.assertIn("verificaci", result["message"].lower())


@unittest.skipUnless(PHP, "PHP no está disponible.")
class NormalizacionCodigoCiiuTests(unittest.TestCase):
    def test_separa_codigo_de_descripcion_y_conserva_codigos_sin_etiqueta(self):
        result = subprocess.run(
            [PHP, "-r", CIIU_SCRIPT],
            cwd=ROOT, capture_output=True, text=True, check=True,
        )
        self.assertEqual(
            json.loads(result.stdout),
            ["6201", "123", "0113", "sin código"],
        )


if __name__ == "__main__":
    unittest.main()
