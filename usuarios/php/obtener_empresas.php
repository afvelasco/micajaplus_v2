<?php

header("Content-Type: application/json; charset=utf-8");

try {

    require_once __DIR__ . "/configuracion_bd.php";
    require_once __DIR__ . "/seguridad_agw.php";

    $acceso = verificarAccesoAgw(extraerTokenAgw(), "empresas");
    if (($acceso["ok"] ?? false) !== true) {
        $codigo = (int)($acceso["codigo"] ?? 403);
        http_response_code($codigo >= 400 && $codigo <= 599 ? $codigo : 403);
        echo json_encode([
            "success" => false,
            "mensaje" => (string)($acceso["error"] ?? "No está autorizado para consultar empresas.")
        ], JSON_UNESCAPED_UNICODE);
        exit;
    }
    if (strtoupper((string)($acceso["rol"] ?? "")) !== "CONTADOR") {
        http_response_code(403);
        echo json_encode([
            "success" => false,
            "mensaje" => "Solo el contador puede administrar los auxiliares de sus empresas."
        ], JSON_UNESCAPED_UNICODE);
        exit;
    }

    $idUsuario = trim((string)($acceso["id_usuario"] ?? ""));
    if ($idUsuario === "") {
        http_response_code(401);
        echo json_encode([
            "success" => false,
            "mensaje" => "No fue posible identificar al usuario autenticado."
        ], JSON_UNESCAPED_UNICODE);
        exit;
    }

    $sql = "SELECT e.nit,
                   e.digito_verificacion,
                   e.nombre_comercial,
                   e.razon_social,
                   e.ciudad
            FROM empresas e
            INNER JOIN usuarios_empresas ue ON ue.nit = e.nit
            WHERE ue.id_usuario = ?
              AND ue.estado = 'ACTIVO'
              AND e.estado = 'ACTIVO'
            ORDER BY e.nombre_comercial ASC";

    $stmt = $conexion->prepare($sql);
    $stmt->execute([$idUsuario]);

    $empresas = $stmt->fetchAll();

    echo json_encode([
        "success" => true,
        "empresas" => $empresas
    ], JSON_UNESCAPED_UNICODE);

} catch (PDOException $e) {

    error_log($e->getMessage());
    http_response_code(500);

    echo json_encode([
        "success" => false,
        "mensaje" => "Error al consultar las empresas"
    ]);

}
