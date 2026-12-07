import json
from pathlib import Path
import shutil
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[4]
PHP = shutil.which("php")
SCRIPT = r"""
require 'empresas/backend/php/ExcepcionesDominio.php';
require 'empresas/backend/php/PreparacionCiiu.php';
class Resultado extends PDOStatement {
    public function __construct() {}
}
class BaseSimulada extends PDO {
    public int $writes = 0;
    private bool $exists;
    public function __construct(public string $scenario) { $this->exists = $scenario === 'existente'; }
    public function query(string $query, ?int $fetchMode = null, mixed ...$args): PDOStatement|false {
        if ($this->exists) return new Resultado();
        $name = $this->scenario === 'otra_tabla' ? 'otra_tabla' : 'empresas_codigos_ciiu';
        $error = new PDOException("Table 'prueba.$name' doesn't exist");
        $error->errorInfo = ['42S02', 1146, $error->getMessage()];
        throw $error;
    }
    public function exec(string $statement): int|false {
        if ($this->scenario === 'sin_permisos') throw new PDOException('Permiso denegado');
        $this->writes++;
        $this->exists = true;
        return 0;
    }
}
$db = new BaseSimulada($argv[1]);
try {
    PreparacionCiiu::asegurar($db);
    PreparacionCiiu::asegurar($db);
    $result = ['status' => 200, 'message' => ''];
} catch (ApiError $error) {
    $result = ['status' => $error->httpStatus, 'message' => $error->getMessage()];
} catch (PDOException $error) {
    $result = ['status' => 500, 'message' => 'error de otra tabla'];
}
$result['writes'] = $db->writes;
echo json_encode($result);
"""


@unittest.skipUnless(PHP, "PHP no está disponible.")
class PreparacionCiiuTests(unittest.TestCase):
    def ejecutar(self, scenario):
        result = subprocess.run(
            [PHP, "-r", SCRIPT, scenario], cwd=ROOT, capture_output=True,
            text=True, encoding="utf-8", check=True,
        )
        return json.loads(result.stdout)

    def test_crea_solo_si_no_existe(self):
        self.assertEqual(self.ejecutar("ausente"), {"status": 200, "message": "", "writes": 1})
        self.assertEqual(self.ejecutar("existente"), {"status": 200, "message": "", "writes": 0})

    def test_error_de_permisos_y_error_ajeno(self):
        result = self.ejecutar("sin_permisos")
        self.assertEqual(result["status"], 503)
        self.assertIn("permisos", result["message"])
        other = self.ejecutar("otra_tabla")
        self.assertEqual(other["status"], 500)
        self.assertEqual(other["writes"], 0)

    def test_preparacion_del_rango_mipyme(self):
        script = SCRIPT.replace("PreparacionCiiu", "PreparacionRangoMiPyME").replace(
            "empresas_codigos_ciiu", "empresas_rango_ingresos_mipyme"
        )
        for scenario, expected_status, expected_writes in (
            ("ausente", 200, 1),
            ("existente", 200, 0),
            ("sin_permisos", 503, 0),
            ("otra_tabla", 500, 0),
        ):
            with self.subTest(scenario=scenario):
                result = subprocess.run(
                    [PHP, "-r", script, scenario], cwd=ROOT, capture_output=True,
                    text=True, encoding="utf-8", check=True,
                )
                response = json.loads(result.stdout)
                self.assertEqual(response["status"], expected_status)
                self.assertEqual(response["writes"], expected_writes)


if __name__ == "__main__":
    unittest.main()
