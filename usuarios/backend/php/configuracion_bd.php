<?php

/** Carga la configuración de base de datos desde el .env del módulo o el .env raíz. */
$rutaEnv = dirname(__DIR__) . "/.env";
if (!is_file($rutaEnv) || !is_readable($rutaEnv)) {
    $rutaEnv = dirname(__DIR__, 3) . "/.env";
}

if (!is_file($rutaEnv) || !is_readable($rutaEnv)) {
    throw new RuntimeException("No se encuentra el archivo de configuración de usuarios.");
}

$variables = [];
$lineas = file($rutaEnv, FILE_IGNORE_NEW_LINES | FILE_SKIP_EMPTY_LINES);
foreach ($lineas as $linea) {
    $linea = trim($linea);
    if ($linea === "" || str_starts_with($linea, "#")) {
        continue;
    }
    if (!preg_match('/^([A-Z][A-Z0-9_]*)\s*=\s*(.*)$/', $linea, $coincidencias)) {
        continue;
    }

    $valor = trim($coincidencias[2]);
    if (strlen($valor) >= 2 && (($valor[0] === '"' && str_ends_with($valor, '"')) || ($valor[0] === "'" && str_ends_with($valor, "'")))) {
        $valor = substr($valor, 1, -1);
    }
    $variables[$coincidencias[1]] = $valor;
}

$requeridas = ["DB_HOST", "DB_PORT", "DB_USER", "DB_PASSWORD", "DB_NAME"];
$faltantes = array_values(array_filter($requeridas, static fn($clave) => !array_key_exists($clave, $variables)));
if ($faltantes) {
    throw new RuntimeException("Faltan variables de base de datos en el .env del backend de usuarios.");
}

$dsn = sprintf(
    "mysql:host=%s;port=%d;dbname=%s;charset=utf8mb4",
    $variables["DB_HOST"],
    (int) $variables["DB_PORT"],
    $variables["DB_NAME"]
);

$conexion = new PDO($dsn, $variables["DB_USER"], $variables["DB_PASSWORD"], [
    PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
    PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
    PDO::ATTR_EMULATE_PREPARES => false,
]);
