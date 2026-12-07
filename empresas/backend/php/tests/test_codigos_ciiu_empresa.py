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
    public static PDO $pdo;
    public static function database(): PDO { return self::$pdo; }
    public static function authorize(string $token, string $module, string $nit = ''): array {
        return [
            'id_usuario' => '1', 'rol' => $token, 'rol_en_empresa' => $token,
            'autorizado_por' => 'prueba',
        ];
    }
    public static function requireCompany(string $token, string $nit, string $module): array {
        return self::authorize($token, $module, $nit);
    }
    public static function requestAgwApi(string $path, string $token, array $data): array {
        return ['status' => 201, 'body' => ['ok' => true]];
    }
}
Runtime::$pdo = new PDO('sqlite::memory:', null, null, [
    PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
    PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
]);
Runtime::$pdo->exec("CREATE TABLE codigo_ciiu (codigo_actividad_economica TEXT PRIMARY KEY, estado TEXT);
INSERT INTO codigo_ciiu VALUES ('6201','ACTIVO'), ('4711','ACTIVO'), ('0113','ACTIVO'),
    ('5611','ACTIVO'), ('9999','INACTIVO');
CREATE TABLE empresas (
    nit TEXT PRIMARY KEY, digito_verificacion INTEGER, nombre_comercial TEXT, razon_social TEXT,
    codigo_actividad_economica TEXT, pais TEXT, departamento TEXT, ciudad TEXT, codigo_dane TEXT NOT NULL, direccion TEXT,
    telefono TEXT, email TEXT, regimen_fiscal_tributario TEXT, fecha_inicio_fiscal TEXT,
    modo_inicializacion TEXT, apertura_bloqueada INTEGER, id_clasificacion TEXT, estado TEXT,
    autorizado_por TEXT, representante_legal TEXT, numero_identificacion_representante TEXT
);
CREATE TABLE deptos_ciudades (
    departamento TEXT NOT NULL, ciudad TEXT NOT NULL, codigo_dane TEXT NOT NULL,
    PRIMARY KEY (departamento, ciudad, codigo_dane)
);
INSERT INTO deptos_ciudades VALUES ('Antioquia', 'Medellin', '05001'), ('Valle del Cauca', 'Tuluá', '76834');
CREATE TABLE empresas_codigos_ciiu (
    nit TEXT, codigo_actividad_economica TEXT, posicion INTEGER,
    PRIMARY KEY (nit, codigo_actividad_economica), UNIQUE (nit, posicion)
);
CREATE TABLE empresas_rango_ingresos_mipyme (
    nit TEXT PRIMARY KEY, ingreso_minimo INTEGER NOT NULL, ingreso_maximo INTEGER
);
CREATE TABLE clasificacion_mipyme (
    id_clasificacion TEXT PRIMARY KEY, actividad TEXT, tamano TEXT, tipo_mipyme TEXT,
    fecha_inicializacion TEXT, autorizado_por TEXT
);
CREATE TABLE clasificacion_mipyme_vigente (
    id_clasificacion TEXT, ingreso_min INTEGER, ingreso_max INTEGER
);
INSERT INTO clasificacion_mipyme VALUES
    ('4', 'Servicios', 'micro', 'Servicios micro', NULL, 'sistema'),
    ('5', 'Servicios', 'pequeña', 'Servicios pequeña', NULL, 'sistema'),
    ('11', 'Servicios', 'grande', 'Servicios grande', NULL, 'sistema');
INSERT INTO clasificacion_mipyme_vigente VALUES
    ('4', 0, 1727713512), ('5', 1727713512, 6910801674), ('11', 6910801674, NULL)");
$case = json_decode($argv[1], true, 512, JSON_THROW_ON_ERROR);
$backend = new EmpresasBackend();
$company = [
    'nit' => '901548231', 'dv' => '6', 'nombre_comercial' => 'Empresa',
    'razon_social' => 'Empresa', 'pais' => 'Colombia', 'departamento' => 'Antioquia',
    'ciudad' => 'Medellin', 'direccion' => 'Calle 1', 'telefono' => '3001234567',
    'representante_legal' => 'Representante', 'numero_identificacion_representante' => '123456',
    'modo_inicializacion' => 'EN_BLANCO',
];
$responses = [];
foreach ($case as $step) {
    if ($step['method'] === 'FAIL_INSERT') {
        Runtime::$pdo->exec("CREATE TRIGGER falla_ciiu BEFORE INSERT ON empresas_codigos_ciiu
            WHEN NEW.codigo_actividad_economica = '5611' BEGIN SELECT RAISE(ABORT, 'fallo simulado'); END");
        continue;
    }
    if ($step['method'] === 'FAIL_RANGE_INSERT') {
        Runtime::$pdo->exec("CREATE TRIGGER falla_rango BEFORE INSERT ON empresas_rango_ingresos_mipyme
            BEGIN SELECT RAISE(ABORT, 'fallo simulado'); END");
        continue;
    }
    try {
        $body = $step['body'] ?? [];
        if ($step['method'] === 'POST') $body = array_merge($company, $body);
        $path = $step['method'] === 'POST' ? '/api/v1/empresas' : '/api/v1/empresas/901548231';
        $responses[] = $backend->handle($step['method'], $path, [], $body, $step['role'] ?? 'CONTADOR');
    } catch (Throwable $error) {
        $responses[] = [
            'status' => $error instanceof ApiError ? $error->httpStatus : 500,
            'error' => $error->getMessage(),
        ];
    }
}
echo json_encode($responses, JSON_THROW_ON_ERROR);
"""


@unittest.skipUnless(PHP, "PHP no está disponible.")
class CodigosCiiuEmpresaTests(unittest.TestCase):
    def ejecutar(self, *steps):
        result = subprocess.run(
            [PHP, "-r", SCRIPT, json.dumps(steps)], cwd=ROOT, capture_output=True,
            text=True, encoding="utf-8", check=True,
        )
        return json.loads(result.stdout)

    def test_crea_y_actualiza_hasta_cuatro_codigos(self):
        created, updated, fetched = self.ejecutar(
            {"method": "POST", "body": {"codigos_actividad_economica": ["6201", "4711", "0113", "5611"]}},
            {"method": "PUT", "body": {"codigos_actividad_economica": ["4711", "0113"]}},
            {"method": "GET"},
        )
        self.assertEqual(created["status"], 201)
        self.assertEqual(created["body"]["codigo_actividad_economica"], "6201")
        self.assertEqual(created["body"]["codigo_dane"], "05001")
        self.assertEqual(len(created["body"]["codigos_actividad_economica"]), 4)
        self.assertEqual(updated["body"]["codigos_actividad_economica"], ["4711", "0113"])
        self.assertEqual(fetched["body"]["codigos_actividad_economica"], ["4711", "0113"])

    def test_creacion_rechaza_ciudad_que_no_pertenece_al_catalogo(self):
        created, = self.ejecutar(
            {"method": "POST", "body": {"ciudad": "Ciudad inexistente"}},
        )
        self.assertEqual(created["status"], 422)
        self.assertIn("catálogo de ubicaciones", created["error"])

    def test_creacion_rechaza_telefonos_y_documentos_solo_con_ceros(self):
        for field, value in (
            ("telefono", "0000000000"),
            ("numero_identificacion_representante", "000000"),
        ):
            with self.subTest(field=field):
                result, = self.ejecutar({"method": "POST", "body": {field: value}})
                self.assertEqual(result["status"], 400)
                self.assertIn("solo ceros", result["error"])

    def test_creacion_y_edicion_rechazan_caracteres_no_numericos(self):
        for field, invalid in (
            ("telefono", "30012a4567"),
            ("telefono", "30012-4567"),
            ("numero_identificacion_representante", "123a456"),
            ("numero_identificacion_representante", "123-456"),
        ):
            with self.subTest(field=field, invalid=invalid):
                rejected, = self.ejecutar({"method": "POST", "body": {field: invalid}})
                self.assertEqual(rejected["status"], 400)
                _, rejected, fetched = self.ejecutar(
                    {"method": "POST"},
                    {"method": "PUT", "body": {field: invalid}},
                    {"method": "GET"},
                )
                self.assertEqual(rejected["status"], 400)
                self.assertNotEqual(fetched["body"][field], invalid)

    def test_creacion_rechaza_nombre_con_simbolos_y_acepta_nombre_legitimo(self):
        invalid, valid = self.ejecutar(
            {"method": "POST", "body": {"representante_legal": "Nombre123!"}},
            {"method": "POST", "body": {"representante_legal": "María O'Connor-Gómez"}},
        )
        self.assertEqual(invalid["status"], 400)
        self.assertIn("nombre del representante", invalid["error"])
        self.assertEqual(valid["status"], 201)

    def test_creacion_rechaza_fecha_fiscal_fuera_del_rango(self):
        for date in ("1899-12-31", "0001-01-01", "2999-01-01"):
            with self.subTest(date=date):
                result, = self.ejecutar(
                    {"method": "POST", "body": {"fecha_inicio_fiscal": date}},
                )
                self.assertEqual(result["status"], 400)
                self.assertIn("1900-01-01 y hoy", result["error"])

    def test_creacion_acepta_fecha_fiscal_en_el_limite_minimo(self):
        created, = self.ejecutar(
            {"method": "POST", "body": {"fecha_inicio_fiscal": "1900-01-01"}},
        )
        self.assertEqual(created["status"], 201)

    def test_edicion_rechaza_datos_invalidos_y_acepta_fecha_en_rango(self):
        _, bad_phone, bad_document, bad_name, bad_date, updated = self.ejecutar(
            {"method": "POST", "body": {"fecha_inicio_fiscal": "2000-01-01"}},
            {"method": "PUT", "body": {"telefono": "0000000000"}},
            {"method": "PUT", "body": {"documento_representante": "000000"}},
            {"method": "PUT", "body": {"representante_legal": "Nombre!"}},
            {"method": "PUT", "body": {"fecha_inicio_fiscal": "1899-12-31"}},
            {"method": "PUT", "body": {"fecha_inicio_fiscal": "2001-02-03"}},
        )
        for result in (bad_phone, bad_document, bad_name, bad_date):
            self.assertEqual(result["status"], 400)
        self.assertEqual(updated["status"], 200)

    def test_edicion_actualiza_codigo_dane_al_cambiar_ubicacion(self):
        _, updated = self.ejecutar(
            {"method": "POST", "body": {"codigo_actividad_economica": "6201"}},
            {"method": "PUT", "body": {"departamento": "Valle del Cauca", "ciudad": "Tuluá"}},
        )
        self.assertEqual(updated["body"]["codigo_dane"], "76834")

    def test_cliente_anterior_no_borra_codigos_adicionales(self):
        _, updated, changed = self.ejecutar(
            {"method": "POST", "body": {"codigos_actividad_economica": ["6201", "4711", "0113"]}},
            {"method": "PUT", "body": {"direccion": "Calle 2"}},
            {"method": "PUT", "body": {"codigo_actividad_economica": "4711"}},
        )
        self.assertEqual(updated["body"]["codigos_actividad_economica"], ["6201", "4711", "0113"])
        self.assertEqual(changed["body"]["codigos_actividad_economica"], ["4711", "0113"])

    def test_rango_ingresos_se_conserva_y_actualiza_por_empresa(self):
        created, fetched, unchanged, updated, fetched_again = self.ejecutar(
            {"method": "POST", "body": {"id_clasificacion": "4",
                "ingreso_minimo_mipyme": "100000", "ingreso_maximo_mipyme": "5000000"}},
            {"method": "GET"},
            {"method": "PUT", "body": {"direccion": "Calle 2"}},
            {"method": "PUT", "body": {"id_clasificacion": "4",
                "ingreso_minimo_mipyme": "200000", "ingreso_maximo_mipyme": "6000000"}},
            {"method": "GET"},
        )
        for result in (created, fetched, unchanged):
            self.assertEqual(result["body"]["ingreso_minimo_mipyme"], "100000")
            self.assertEqual(result["body"]["ingreso_maximo_mipyme"], "5000000")
        for result in (updated, fetched_again):
            self.assertEqual(result["body"]["ingreso_minimo_mipyme"], "200000")
            self.assertEqual(result["body"]["ingreso_maximo_mipyme"], "6000000")

    def test_rango_no_registrado_y_cambio_de_categoria_no_inventan_datos(self):
        created, updated = self.ejecutar(
            {"method": "POST", "body": {"id_clasificacion": "4"}},
            {"method": "PUT", "body": {"direccion": "Calle 2"}},
        )
        self.assertIsNone(created["body"]["ingreso_minimo_mipyme"])
        self.assertIsNone(updated["body"]["ingreso_minimo_mipyme"])
        _, changed = self.ejecutar(
            {"method": "POST", "body": {"id_clasificacion": "4",
                "ingreso_minimo_mipyme": "100000", "ingreso_maximo_mipyme": "5000000"}},
            {"method": "PUT", "body": {"id_clasificacion": "5"}},
        )
        self.assertIsNone(changed["body"]["ingreso_minimo_mipyme"])

    def test_rechaza_rango_inconsistente_y_acepta_grande_sin_maximo(self):
        for data in (
            {"id_clasificacion": "4", "ingreso_minimo_mipyme": "100000", "ingreso_maximo_mipyme": "2000000000"},
            {"id_clasificacion": "4", "ingreso_minimo_mipyme": "2", "ingreso_maximo_mipyme": "1"},
            {"id_clasificacion": "4", "ingreso_minimo_mipyme": "100", "ingreso_maximo_mipyme": None},
            {"id_clasificacion": "4", "ingreso_minimo_mipyme": "-1", "ingreso_maximo_mipyme": "10"},
            {"id_clasificacion": "4", "ingreso_minimo_mipyme": "100"},
            {"id_clasificacion": "4", "ingreso_minimo_mipyme": "100", "ingreso_maximo_mipyme": "9007199254740992"},
        ):
            with self.subTest(data=data):
                result, = self.ejecutar({"method": "POST", "body": data})
                self.assertEqual(result["status"], 400)
        created, fetched = self.ejecutar(
            {"method": "POST", "body": {"id_clasificacion": "11",
                "ingreso_minimo_mipyme": "7000000000", "ingreso_maximo_mipyme": None}},
            {"method": "GET"},
        )
        self.assertEqual(created["status"], 201)
        self.assertEqual(fetched["body"]["ingreso_minimo_mipyme"], "7000000000")
        self.assertIsNone(fetched["body"]["ingreso_maximo_mipyme"])

    def test_error_al_guardar_rango_revierte_actualizacion(self):
        created, failed, fetched = self.ejecutar(
            {"method": "POST", "body": {"id_clasificacion": "4",
                "ingreso_minimo_mipyme": "100000", "ingreso_maximo_mipyme": "5000000"}},
            {"method": "FAIL_RANGE_INSERT"},
            {"method": "PUT", "body": {"direccion": "Calle 2",
                "ingreso_minimo_mipyme": "200000", "ingreso_maximo_mipyme": "6000000"}},
            {"method": "GET"},
        )
        self.assertEqual(created["status"], 201)
        self.assertEqual(failed["status"], 500)
        self.assertEqual(fetched["body"]["direccion"], "Calle 1")
        self.assertEqual(fetched["body"]["ingreso_minimo_mipyme"], "100000")
        self.assertEqual(fetched["body"]["ingreso_maximo_mipyme"], "5000000")

    def test_rechaza_codigos_repetidos_invalidos_y_exceso(self):
        for codes in ([], ["6201", "6201"], ["6201", "9999"], ["6201"] * 5, ["6201", ""]):
            with self.subTest(codes=codes):
                result, = self.ejecutar({"method": "POST", "body": {"codigos_actividad_economica": codes}})
                self.assertEqual(result["status"], 400)

    def test_auxiliar_no_puede_modificar(self):
        _, denied, fetched = self.ejecutar(
            {"method": "POST", "body": {"codigo_actividad_economica": "6201"}},
            {"method": "PUT", "role": "AUXILIAR", "body": {"codigos_actividad_economica": ["4711"]}},
            {"method": "GET"},
        )
        self.assertEqual(denied["status"], 403)
        self.assertEqual(fetched["body"]["codigos_actividad_economica"], ["6201"])

    def test_error_al_guardar_adicionales_revierte_toda_la_actualizacion(self):
        created, failed, fetched = self.ejecutar(
            {"method": "POST", "body": {"codigos_actividad_economica": ["6201", "4711"]}},
            {"method": "FAIL_INSERT"},
            {"method": "PUT", "body": {"codigos_actividad_economica": ["0113", "5611"]}},
            {"method": "GET"},
        )
        self.assertEqual(created["status"], 201)
        self.assertEqual(failed["status"], 500)
        self.assertEqual(fetched["body"]["codigos_actividad_economica"], ["6201", "4711"])


if __name__ == "__main__":
    unittest.main()
