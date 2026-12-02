<?php
header("Content-Type: application/json; charset=utf-8");

require_once __DIR__ . "/auth_agw.php";
$sesion = exigirSesionAgw("usuarios");

require_once __DIR__ . "/configuracion_bd.php";

$datos = json_decode(file_get_contents("php://input"), true);
$id = is_array($datos) ? trim((string) ($datos["id_usuario"] ?? "")) : "";

if ($id === "" || strlen($id) > 9) {
    http_response_code(400);
    echo json_encode(["error" => "Identificador inválido"], JSON_UNESCAPED_UNICODE);
    exit;
}

if ($id === ($sesion["id_usuario"] ?? "")) {
    http_response_code(400);
    echo json_encode(["error" => "No puedes desactivar tu propia cuenta activa."], JSON_UNESCAPED_UNICODE);
    exit;
}

try {
    $consulta = $conexion->prepare(
        "UPDATE usuarios
         SET estado = CASE
             WHEN estado = 'ACTIVO' THEN 'INACTIVO'
             ELSE 'ACTIVO'
         END,
         autorizado_por = :autorizado_por
         WHERE id_usuario = :id"
    );
    $consulta->execute([
        ":id" => $id,
        ":autorizado_por" => $sesion["autorizado_por"] ?? "sistema",
    ]);

    if ($consulta->rowCount() === 0) {
        http_response_code(404);
        echo json_encode(["error" => "Usuario no encontrado"], JSON_UNESCAPED_UNICODE);
        exit;
    }

    echo json_encode(["correcto" => true], JSON_UNESCAPED_UNICODE);
} catch (PDOException $error) {
    http_response_code(500);
    echo json_encode(["error" => "No fue posible cambiar el estado"], JSON_UNESCAPED_UNICODE);
}