<?php
declare(strict_types=1);

$metodo = strtoupper((string)($_SERVER["REQUEST_METHOD"] ?? "GET"));

if ($metodo === "OPTIONS") {
    http_response_code(204);
    exit;
}

$ruta = parse_url((string)($_SERVER["REQUEST_URI"] ?? "/"), PHP_URL_PATH);
$ruta = is_string($ruta) ? $ruta : "/";
$ruta = trim($ruta, "/");
$ruta = preg_replace('#^php/#', '', $ruta);

if ($metodo === "GET" && $ruta === "salud") {
    http_response_code(200);
    header("Content-Type: application/json; charset=utf-8");
    echo json_encode([
        "ok" => true,
        "modulo" => "usuarios",
        "estado" => "ACTIVO"
    ], JSON_UNESCAPED_UNICODE);
    exit;
}

$permitidos = [
    "consultar_usuarios.php",
    "cambiar_estado.php",
    "obtener_empresas.php",
    "gestionar_equipo.php",
    "crear_usuario.php"
];

if (!in_array($ruta, $permitidos, true)) {
    http_response_code(404);
    header("Content-Type: application/json; charset=utf-8");
    echo json_encode(["error" => "Recurso no encontrado."], JSON_UNESCAPED_UNICODE);
    exit;
}

require __DIR__ . DIRECTORY_SEPARATOR . $ruta;
