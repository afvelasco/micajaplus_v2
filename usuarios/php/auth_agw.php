<?php
declare(strict_types=1);

const URL_AGW_USUARIOS = "http://127.0.0.1:25569/agw/verificar-acceso";

function extraerTokenBearer(): string {
    $headers = function_exists("getallheaders") ? getallheaders() : [];
    $auth = $_SERVER["HTTP_AUTHORIZATION"]
        ?? $_SERVER["REDIRECT_HTTP_AUTHORIZATION"]
        ?? $headers["Authorization"]
        ?? $headers["authorization"]
        ?? "";

    if (preg_match('/^Bearer\s+(\S+)$/i', trim((string) $auth), $coincidencias)) {
        return rawurldecode(trim($coincidencias[1]));
    }

    if (!empty($_COOKIE["agw_sesion"])) {
        return rawurldecode((string) $_COOKIE["agw_sesion"]);
    }

    return "";
}

function consultarAgwUsuarios(string $token, string $modulo = "usuarios", string $nit = ""): array {
    $cuerpo = json_encode([
        "modulo" => $modulo,
        "nit"    => $nit,
        "token"  => $token,
    ], JSON_UNESCAPED_UNICODE);

    $ch = curl_init(URL_AGW_USUARIOS);
    curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
    curl_setopt($ch, CURLOPT_CUSTOMREQUEST, "POST");
    curl_setopt($ch, CURLOPT_POSTFIELDS, $cuerpo);
    curl_setopt($ch, CURLOPT_HTTPHEADER, [
        "Content-Type: application/json; charset=utf-8",
        "Authorization: Bearer " . rawurlencode($token),
    ]);
    curl_setopt($ch, CURLOPT_TIMEOUT, 5);

    $respuesta = curl_exec($ch);
    $httpCode = (int) curl_getinfo($ch, CURLINFO_HTTP_CODE);
    curl_close($ch);

    if ($respuesta === false) {
        return [
            "ok"          => false,
            "codigo"      => 503,
            "error"       => "El AGW de Usuarios (puerto 25569) no responde.",
            "redirigir_a" => "/index.html",
        ];
    }

    $decodificado = json_decode($respuesta, true);
    if (!is_array($decodificado)) {
        return [
            "ok"     => false,
            "codigo" => $httpCode ?: 500,
            "error"  => "Respuesta inválida del AGW de Usuarios.",
        ];
    }

    if (!isset($decodificado["codigo"])) {
        $decodificado["codigo"] = $httpCode ?: (($decodificado["ok"] ?? false) ? 200 : 401);
    }

    return $decodificado;
}

function exigirSesionAgw(string $modulo = "usuarios", string $nit = ""): array {
    $token = extraerTokenBearer();
    if ($token === "") {
        http_response_code(401);
        echo json_encode([
            "success"     => false,
            "ok"          => false,
            "error"       => "Acceso denegado: falta token de autenticación.",
            "mensaje"     => "Acceso denegado: falta token de autenticación.",
            "redirigir_a" => "/index.html",
        ], JSON_UNESCAPED_UNICODE);
        exit;
    }

    $autorizacion = consultarAgwUsuarios($token, $modulo, $nit);
    if (!($autorizacion["ok"] ?? false)) {
        $codigo = (int) ($autorizacion["codigo"] ?? 401);
        $msg = $autorizacion["error"] ?? "Acceso no autorizado.";
        http_response_code($codigo);
        echo json_encode([
            "success"     => false,
            "ok"          => false,
            "error"       => $msg,
            "mensaje"     => $msg,
            "redirigir_a" => $autorizacion["redirigir_a"] ?? "/index.html",
        ], JSON_UNESCAPED_UNICODE);
        exit;
    }

    return $autorizacion;
}