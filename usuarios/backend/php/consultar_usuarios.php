<?php

header("Content-Type: application/json; charset=utf-8");
header("Cache-Control: no-store");

try {
    require_once __DIR__ . "/configuracion_bd.php";
    require_once __DIR__ . "/seguridad_agw.php";

    $acceso = verificarAccesoAgw(extraerTokenAgw(), "usuarios");
    if (($acceso["ok"] ?? false) !== true || strtoupper((string)($acceso["rol"] ?? "")) !== "CONTADOR") {
        $codigo = (int)($acceso["codigo"] ?? 403);
        http_response_code($codigo >= 400 && $codigo <= 599 ? $codigo : 403);
        echo json_encode([
            "error" => (string)($acceso["error"] ?? "No está autorizado para consultar usuarios.")
        ], JSON_UNESCAPED_UNICODE);
        exit;
    }

    $consulta = $conexion->prepare(
        "SELECT
            id_usuario,
            nombre,
            correo_electronico,
            identificacion,
            estado,
            marca_tiempo
         FROM usuarios
         ORDER BY
            (estado = 'ACTIVO') DESC,
            marca_tiempo DESC,
            id_usuario DESC"
    );

    $consulta->execute();
    echo json_encode($consulta->fetchAll(PDO::FETCH_ASSOC), JSON_UNESCAPED_UNICODE);
} catch (Throwable $error) {
    error_log($error->getMessage());
    http_response_code(500);
    echo json_encode(["error" => "No fue posible consultar los usuarios"], JSON_UNESCAPED_UNICODE);
}