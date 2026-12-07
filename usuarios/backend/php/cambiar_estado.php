<?php

header("Content-Type: application/json; charset=utf-8");
header("Cache-Control: no-store");

if (($_SERVER["REQUEST_METHOD"] ?? "") !== "POST") {
    http_response_code(405);
    echo json_encode(["error" => "Método no permitido"], JSON_UNESCAPED_UNICODE);
    exit;
}

$contentType = strtolower(trim(explode(";", $_SERVER["CONTENT_TYPE"] ?? "")[0]));
if ($contentType !== "application/json") {
    http_response_code(415);
    echo json_encode(["error" => "Solo se aceptan peticiones application/json"], JSON_UNESCAPED_UNICODE);
    exit;
}

try {
    require_once __DIR__ . "/configuracion_bd.php";
    require_once __DIR__ . "/seguridad_agw.php";

    $acceso = verificarAccesoAgw(extraerTokenAgw(), "usuarios");
    if (($acceso["ok"] ?? false) !== true || strtoupper((string)($acceso["rol"] ?? "")) !== "CONTADOR") {
        $codigo = (int)($acceso["codigo"] ?? 403);
        http_response_code($codigo >= 400 && $codigo <= 599 ? $codigo : 403);
        echo json_encode([
            "error" => (string)($acceso["error"] ?? "No está autorizado para modificar usuarios.")
        ], JSON_UNESCAPED_UNICODE);
        exit;
    }

    $datos = json_decode(file_get_contents("php://input"), true);
    $id = is_array($datos) ? ($datos["id_usuario"] ?? null) : null;

    if (!is_string($id) || !preg_match('/^(?:USU|USR)[0-9]{6}$/', $id)) {
        http_response_code(400);
        echo json_encode(["error" => "Identificador inválido"], JSON_UNESCAPED_UNICODE);
        exit;
    }

    $idAutenticado = trim((string)($acceso["id_usuario"] ?? ""));
    if ($idAutenticado !== "" && $id === $idAutenticado) {
        http_response_code(400);
        echo json_encode(["error" => "No puede desactivar su propia cuenta activa"], JSON_UNESCAPED_UNICODE);
        exit;
    }

    $autor = trim((string)($acceso["autorizado_por"] ?? $idAutenticado)) ?: "sistema";

    $consulta = $conexion->prepare(
        "UPDATE usuarios
         SET estado = CASE
             WHEN estado = 'ACTIVO' THEN 'INACTIVO'
             ELSE 'ACTIVO'
         END,
         autorizado_por = :autor
         WHERE id_usuario = :id"
    );
    $consulta->execute([":id" => $id, ":autor" => $autor]);

    if ($consulta->rowCount() === 0) {
        http_response_code(404);
        echo json_encode(["error" => "Usuario no encontrado"], JSON_UNESCAPED_UNICODE);
        exit;
    }

    echo json_encode(["correcto" => true], JSON_UNESCAPED_UNICODE);
} catch (Throwable $error) {
    error_log($error->getMessage());
    http_response_code(500);
    echo json_encode(["error" => "No fue posible cambiar el estado"], JSON_UNESCAPED_UNICODE);
}