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
class Catalogo {
    public function __construct(private array $rows) {}
    public function query(string $sql): object {
        return new class($this->rows) {
            public function __construct(private array $rows) {}
            public function fetchAll(): array { return $this->rows; }
        };
    }
}
class Runtime {
    public static array $rows = [];
    public static function database(): Catalogo { return new Catalogo(self::$rows); }
}
$case = json_decode($argv[1], true, 512, JSON_THROW_ON_ERROR);
Runtime::$rows = $case['rows'];
try {
    $method = new ReflectionMethod(EmpresasBackend::class, $case['method'] ?? 'calculateClassification');
    $result = isset($case['method'])
        ? $method->invoke(new EmpresasBackend(), '', '', $case['input']['id'])
        : $method->invoke(new EmpresasBackend(), $case['input']);
    echo json_encode(['result' => $result]);
} catch (ApiError $error) {
    echo json_encode(['error' => $error->getMessage(), 'status' => $error->httpStatus]);
}
"""

LIMITES = {
    "Manufactura": (1234088562, 10736408130, 90950855310),
    "Servicios": (1727713512, 6910801674, 25298422716),
    "Comercio": (2344731606, 22583459304, 113164082808),
}


@unittest.skipUnless(PHP, "PHP no está disponible.")
class ClasificacionMiPyMETests(unittest.TestCase):
    def setUp(self):
        self.rows = []
        for sector, limites in LIMITES.items():
            minimo = 0
            for tamano, maximo in zip(("micro", "pequeña", "mediana"), limites):
                id_clasificacion = str(len(self.rows) + 1)
                self.rows.append({
                    "id_clasificacion": id_clasificacion, "configuracion_id": id_clasificacion, "actividad": sector,
                    "tamano": tamano, "tipo_mipyme": f"{sector} {tamano}",
                    "ingreso_min": str(minimo), "ingreso_max": str(maximo),
                    "fecha_inicializacion": None, "autorizado_por": "sistema",
                })
                minimo = maximo
            id_clasificacion = str(len(self.rows) + 1)
            self.rows.append({
                "id_clasificacion": id_clasificacion, "configuracion_id": id_clasificacion,
                "actividad": sector, "tamano": "grande", "tipo_mipyme": f"{sector} grande",
                "ingreso_min": str(minimo), "ingreso_max": None,
                "fecha_inicializacion": None, "autorizado_por": "sistema",
            })

    def calcular(self, sector, ingreso):
        payload = {"rows": self.rows, "input": {"actividad": sector, "ingreso_anual": ingreso}}
        result = subprocess.run(
            [PHP, "-r", SCRIPT, json.dumps(payload)], cwd=ROOT, capture_output=True,
            text=True, check=True,
        )
        return json.loads(result.stdout)

    def test_fronteras_y_gran_empresa(self):
        for sector, limites in LIMITES.items():
            for index, limite in enumerate(limites):
                for ingreso, esperado in (
                    (str(limite), ("micro", "pequeña", "mediana")[index]),
                    (f"{limite}.01", ("pequeña", "mediana", "grande")[index]),
                    (str(limite + 1), ("pequeña", "mediana", "grande")[index]),
                ):
                    with self.subTest(sector=sector, ingreso=ingreso):
                        self.assertEqual(self.calcular(sector, ingreso)["result"]["tamano"], esperado)

    def test_uvt_ausente_no_clasifica(self):
        self.rows[0]["configuracion_id"] = None
        resultado = self.calcular("Manufactura", "1")
        self.assertEqual(resultado["status"], 503)
        self.assertIn("UVT", resultado["error"])

    def test_empresa_grande_conserva_id_de_clasificacion(self):
        id_grande = next(row["id_clasificacion"] for row in self.rows if row["tamano"] == "grande")
        payload = {"rows": self.rows, "method": "resolveClassificationId", "input": {"id": id_grande}}
        result = subprocess.run(
            [PHP, "-r", SCRIPT, json.dumps(payload)], cwd=ROOT, capture_output=True,
            text=True, check=True,
        )
        self.assertEqual(json.loads(result.stdout)["result"], id_grande)


if __name__ == "__main__":
    unittest.main()
