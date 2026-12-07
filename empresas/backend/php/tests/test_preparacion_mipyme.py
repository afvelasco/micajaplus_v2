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
class Resultado extends PDOStatement {
    public function __construct(private array $rows = [], private mixed $value = null) {}
    public function execute(?array $params = null): bool { return true; }
    public function fetchColumn(int $column = 0): mixed { return $this->value; }
    public function fetchAll(int $mode = PDO::FETCH_DEFAULT, mixed ...$args): array { return $this->rows; }
}
class BaseSimulada extends PDO {
    public int $writes = 0;
    public int $releases = 0;
    private bool $initialized;
    public function __construct(public string $scenario) {
        $this->initialized = $scenario === 'existente';
    }
    public function prepare(string $query, array $options = []): PDOStatement|false {
        if (str_contains($query, 'RELEASE_LOCK')) $this->releases++;
        return new Resultado([], 1);
    }
    public function query(string $query, ?int $fetchMode = null, mixed ...$fetchModeArgs): PDOStatement|false {
        if ($query === 'SELECT DATABASE()') return new Resultado([], 'prueba');
        if (str_contains($query, 'information_schema.TABLES')) {
            return new Resultado($this->scenario === 'parcial' ? ['mipyme_uvt_anual'] : []);
        }
        if (str_contains($query, 'SELECT id_clasificacion, actividad, tamano')) {
            $rows = [];
            $id = 1;
            foreach (['Manufactura', 'Servicios', 'Comercio'] as $sector) {
                foreach (['micro', 'pequeña', 'mediana'] as $size) {
                    $rows[] = ['id_clasificacion' => (string)$id++, 'actividad' => $sector, 'tamano' => $size];
                }
            }
            if ($this->scenario === 'catalogo_distinto') $rows[0]['actividad'] = 'Comercio';
            return new Resultado($rows);
        }
        if (str_contains($query, 'LEFT JOIN clasificacion_mipyme_vigente')) {
            if (!$this->initialized) {
                $error = new PDOException("Table 'prueba.clasificacion_mipyme_vigente' doesn't exist");
                $error->errorInfo = ['42S02', 1146, $error->getMessage()];
                throw $error;
            }
            return new Resultado([[
                'id_clasificacion' => '1', 'configuracion_id' => '1',
                'actividad' => 'Manufactura', 'tamano' => 'micro', 'tipo_mipyme' => 'Manufactura micro',
                'ingreso_min' => '0', 'ingreso_max' => '1234088562',
                'fecha_inicializacion' => null, 'autorizado_por' => 'sistema',
            ]]);
        }
        throw new RuntimeException('Consulta inesperada: ' . $query);
    }
    public function exec(string $statement): int|false {
        if ($this->scenario === 'sin_permisos') throw new PDOException('Permiso denegado');
        $this->writes++;
        $this->initialized = true;
        return 0;
    }
}
class Runtime {
    public static BaseSimulada $pdo;
    public static function database(): PDO { return self::$pdo; }
    public static function authorize(string $token, string $module): array { return []; }
}
Runtime::$pdo = new BaseSimulada($argv[1]);
try {
    $result = (new EmpresasBackend())->handle('GET', '/api/v1/mipyme', [], [], 'prueba');
    $status = $result['status'];
    $message = '';
} catch (ApiError $error) {
    $status = $error->httpStatus;
    $message = $error->getMessage();
}
echo json_encode(['status' => $status, 'message' => $message,
    'writes' => Runtime::$pdo->writes, 'releases' => Runtime::$pdo->releases]);
"""


@unittest.skipUnless(PHP, "PHP no está disponible.")
class PreparacionMiPyMETests(unittest.TestCase):
    def ejecutar(self, scenario):
        result = subprocess.run(
            [PHP, "-r", SCRIPT, scenario], cwd=ROOT, capture_output=True,
            text=True, encoding="utf-8", check=True,
        )
        return json.loads(result.stdout)

    def test_prepara_si_falta_y_no_modifica_si_ya_existe(self):
        self.assertEqual(self.ejecutar("ausente"), {
            "status": 200, "message": "", "writes": 1, "releases": 1,
        })
        self.assertEqual(self.ejecutar("existente"), {
            "status": 200, "message": "", "writes": 0, "releases": 0,
        })

    def test_no_modifica_configuracion_parcial_o_catalogo_incompatible(self):
        for scenario in ("parcial", "catalogo_distinto"):
            with self.subTest(scenario=scenario):
                result = self.ejecutar(scenario)
                self.assertEqual(result["status"], 503)
                self.assertEqual(result["writes"], 0)
                self.assertEqual(result["releases"], 1)

    def test_error_de_permisos_es_explicito(self):
        result = self.ejecutar("sin_permisos")
        self.assertEqual(result["status"], 503)
        self.assertIn("permisos", result["message"])
        self.assertEqual(result["releases"], 1)


if __name__ == "__main__":
    unittest.main()
