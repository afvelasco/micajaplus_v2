<?php

header("Content-Type: application/json; charset=utf-8");

require_once __DIR__ . "/auth_agw.php";
exigirSesionAgw("usuarios");

require_once __DIR__ . "/configuracion_bd.php";

try {
    $consulta = $conexion->prepare(
        "SELECT
            id_usuario,
            nombre,
            correo_electronico,
            identificacion,
            estado
         FROM usuarios
         ORDER BY nombre ASC"
    );

    $consulta->execute();

    echo json_encode($consulta->fetchAll(PDO::FETCH_ASSOC), JSON_UNESCAPED_UNICODE);

} catch (PDOException $error) {
    http_response_code(500);

    echo json_encode([
        "error" => "No fue posible consultar los usuarios"
    ], JSON_UNESCAPED_UNICODE);
}