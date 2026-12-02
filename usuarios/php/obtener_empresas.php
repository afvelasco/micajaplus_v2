<?php

header("Content-Type: application/json; charset=utf-8");

require_once __DIR__ . "/auth_agw.php";
exigirSesionAgw("empresas");

try {

    require_once __DIR__ . "/configuracion_bd.php";

    $sql = "SELECT 
                nit,
                digito_verificacion,
                nombre_comercial,
                razon_social,
                ciudad
            FROM empresas
            WHERE estado = 'ACTIVO'
            ORDER BY nombre_comercial ASC";

    $stmt = $conexion->prepare($sql);
    $stmt->execute();

    $empresas = $stmt->fetchAll();

    echo json_encode([
        "success" => true,
        "empresas" => $empresas
    ], JSON_UNESCAPED_UNICODE);

} catch (PDOException $e) {

    http_response_code(500);

    echo json_encode([
        "success" => false,
        "mensaje" => "Error al consultar las empresas"
    ], JSON_UNESCAPED_UNICODE);

}