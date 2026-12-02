<?php
header("Content-Type: application/json; charset=utf-8");
require_once __DIR__ . "/configuracion_bd.php";

$datos = json_decode(file_get_contents("php://input"), true);
$id = $datos["id_usuario"] ?? null;

if (!is_string($id) || !preg_match('/^USR[0-9]{6}$/', $id)) {
    http_response_code(400);
    echo json_encode(["error" => "Identificador inválido"]);
    exit;
}

try {
    $consulta = $conexion->prepare(
        "UPDATE usuarios
         SET estado = CASE
             WHEN estado = 'ACTIVO' THEN 'INACTIVO'
             ELSE 'ACTIVO'
         END
         WHERE id_usuario = :id"
    );
    $consulta->execute([":id" => $id]);

    if ($consulta->rowCount() === 0) {
        http_response_code(404);
        echo json_encode(["error" => "Usuario no encontrado"]);
        exit;
    }

    echo json_encode(["correcto" => true]);
} catch (PDOException $error) {
    http_response_code(500);
    echo json_encode(["error" => "No fue posible cambiar el estado"]);
}
