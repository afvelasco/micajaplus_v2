<?php

function extraerTokenAgw(): string
{
    $authorization = $_SERVER["HTTP_AUTHORIZATION"]
        ?? $_SERVER["REDIRECT_HTTP_AUTHORIZATION"]
        ?? "";

    if (!preg_match('/^Bearer\s+(\S+)$/i', $authorization, $coincidencias)) {
        return "";
    }

    return rawurldecode($coincidencias[1]);
}

function verificarAccesoAgw(string $token, string $modulo, string $nit = ""): array
{
    if ($token === "") {
        return [
            "ok" => false,
            "codigo" => 401,
            "error" => "No se recibió un token de autenticación."
        ];
    }

    global $variables;
    $baseAgw = getenv("URL_BASE_AGW_USUARIOS")
        ?: ($variables["URL_BASE_AGW_USUARIOS"] ?? "http://127.0.0.1:8000");
    $url = rtrim($baseAgw, "/");
    if (!str_ends_with($url, "/agw/verificar-acceso")) {
        $url .= "/agw/verificar-acceso";
    }

    $curl = curl_init($url);
    if ($curl === false) {
        return [
            "ok" => false,
            "codigo" => 502,
            "error" => "No fue posible iniciar la validación de sesión."
        ];
    }

    $payload = json_encode([
        "token" => $token,
        "modulo" => $modulo,
        "nit" => $nit
    ]);
    if ($payload === false) {
        curl_close($curl);
        return [
            "ok" => false,
            "codigo" => 400,
            "error" => "No fue posible preparar la validación de sesión."
        ];
    }

    curl_setopt_array($curl, [
        CURLOPT_POST => true,
        CURLOPT_POSTFIELDS => $payload,
        CURLOPT_HTTPHEADER => ["Content-Type: application/json", "Accept: application/json"],
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_CONNECTTIMEOUT => 3,
        CURLOPT_TIMEOUT => 5
    ]);

    $response = curl_exec($curl);
    $curlError = curl_error($curl);
    $status = (int)curl_getinfo($curl, CURLINFO_HTTP_CODE);
    curl_close($curl);

    if ($response === false) {
        error_log("No fue posible validar la sesión con AGW: " . $curlError);
        return [
            "ok" => false,
            "codigo" => 502,
            "error" => "No fue posible validar la sesión con el servicio de autenticación."
        ];
    }

    $resultado = json_decode($response, true);
    if (!is_array($resultado)) {
        error_log("AGW devolvió una respuesta inválida al validar la sesión.");
        return [
            "ok" => false,
            "codigo" => 502,
            "error" => "El servicio de autenticación devolvió una respuesta inválida."
        ];
    }

    if ($status < 200 || $status >= 300) {
        $resultado["ok"] = false;
        $resultado["codigo"] = $status;
    }

    return $resultado;
}

function exigirContadorEnEmpresa(string $nit): array
{
    $acceso = verificarAccesoAgw(extraerTokenAgw(), "empresas", $nit);
    if (($acceso["ok"] ?? false) !== true) {
        $codigo = (int)($acceso["codigo"] ?? 403);
        responder([
            "success" => false,
            "mensaje" => (string)($acceso["error"] ?? "No está autorizado para esta empresa.")
        ], $codigo >= 400 && $codigo <= 599 ? $codigo : 403);
    }

    if (strtoupper((string)($acceso["rol"] ?? "")) !== "CONTADOR") {
        responder([
            "success" => false,
            "mensaje" => "Solo el contador asignado puede administrar los auxiliares de esta empresa."
        ], 403);
    }

    return $acceso;
}
