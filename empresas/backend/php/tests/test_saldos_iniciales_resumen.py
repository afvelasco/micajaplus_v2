import json
from pathlib import Path
import shutil
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[4]
PHP = shutil.which("php")
SCRIPT = r"""
require 'empresas/backend/php/ExcepcionesDominio.php';
require 'empresas/backend/php/SaldosBackend.php';
$backend = new SaldosBackend();
$method = new ReflectionMethod(SaldosBackend::class, $argv[1]);
$method->setAccessible(true);
$input = json_decode($argv[2], true, 512, JSON_THROW_ON_ERROR);
try {
    if ($argv[1] === 'totalsFromInput') {
        $result = $method->invoke($backend, $input, []);
    } else {
        $result = $method->invoke(
            $backend,
            $input['imagen_balance_general'] ?? null,
            $input['imagen_nombre'] ?? null
        );
        if ($result['data'] !== null) {
            $result['data'] = base64_encode($result['data']);
        }
    }
    echo json_encode(['ok' => true, 'result' => $result], JSON_THROW_ON_ERROR);
} catch (Throwable $error) {
    echo json_encode([
        'ok' => false,
        'status' => $error instanceof ExcepcionDominio ? $error->httpStatus : 500,
        'message' => $error->getMessage(),
    ], JSON_THROW_ON_ERROR);
}
"""


@unittest.skipUnless(PHP, "PHP no está disponible.")
class SaldosInicialesResumenTests(unittest.TestCase):
    def invoke(self, method, payload):
        result = subprocess.run(
            [PHP, "-r", SCRIPT, method, json.dumps(payload)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        )
        return json.loads(result.stdout)

    def test_acepta_totales_enteros_iguales(self):
        result = self.invoke("totalsFromInput", {
            "total_debitos": 5000000,
            "total_creditos": 5000000,
        })

        self.assertEqual(result, {"ok": True, "result": [500000000, 500000000]})

    def test_rechaza_totales_que_no_cuadran(self):
        result = self.invoke("totalsFromInput", {
            "total_debitos": 5000000,
            "total_creditos": 4999999,
        })

        self.assertFalse(result["ok"])
        self.assertEqual(result["status"], 422)
        self.assertIn("debe cuadrar", result["message"])

    def test_valida_imagen_de_balance_y_limpia_nombre_de_archivo(self):
        data_url = (
            "data:image/png;base64,"
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
        )
        result = self.invoke("validatedImage", {
            "imagen_balance_general": data_url,
            "imagen_nombre": r"C:\temp\balance.png",
        })

        self.assertTrue(result["ok"])
        self.assertEqual(result["result"]["mime"], "image/png")
        self.assertEqual(result["result"]["name"], "balance.png")
        self.assertEqual(result["result"]["data"], data_url.split(",", 1)[1])

    def test_rechaza_imagen_con_mime_no_permitido(self):
        result = self.invoke("validatedImage", {
            "imagen_balance_general": "data:image/gif;base64,R0lGODlhAQABAAD/ACwAAAAAAQABAAACADs=",
        })

        self.assertFalse(result["ok"])
        self.assertIn("PNG, JPG o WEBP", result["message"])


if __name__ == "__main__":
    unittest.main()
