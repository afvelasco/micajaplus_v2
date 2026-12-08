<?php

header("Content-Type: application/json; charset=utf-8");
header("Cache-Control: no-store");

function responderCreacion(array $datos, int $codigo = 200): never
{
    http_response_code($codigo);
    echo json_encode($datos, JSON_UNESCAPED_UNICODE);
    exit;
}

if (($_SERVER["REQUEST_METHOD"] ?? "") !== "POST") {
    responderCreacion(["ok" => false, "error" => "Método no permitido"], 405);
}

$contentType = strtolower(trim(explode(";", $_SERVER["CONTENT_TYPE"] ?? "")[0]));
if ($contentType !== "application/json") {
    responderCreacion(["ok" => false, "error" => "Solo se aceptan peticiones application/json"], 415);
}

$rolesPermitidos = ["CONTADOR", "AUXILIAR", "TESORERO", "FACTURADOR", "ALMACEN", "VENDEDORES"];

try {
    require_once __DIR__ . "/configuracion_bd.php";
    require_once __DIR__ . "/seguridad_agw.php";

    $token = extraerTokenAgw();
    $acceso = verificarAccesoAgw($token, "usuarios");
    if (($acceso["ok"] ?? false) !== true || strtoupper((string)($acceso["rol"] ?? "")) !== "CONTADOR") {
        responderCreacion([
            "ok" => false,
            "error" => (string)($acceso["error"] ?? "No está autorizado para crear usuarios.")
        ], 403);
    }

    $tokenActivo = !empty($acceso["token"]) ? (string)$acceso["token"] : $token;

    $datos = json_decode((string)file_get_contents("php://input"), true);
    if (!is_array($datos)) {
        responderCreacion(["ok" => false, "error" => "Los datos del usuario no son válidos."], 400);
    }

    $idUsuario = trim((string)($datos["id_usuario"] ?? ""));
    $nombre = trim((string)($datos["nombre"] ?? ""));
    $identificacion = trim((string)($datos["identificacion"] ?? ""));
    $correo = trim((string)($datos["correo_electronico"] ?? ""));
    $contrasena = (string)($datos["contrasena"] ?? "");
    $rol = strtoupper(trim((string)($datos["rol"] ?? "")));

    if (($idUsuario !== "" && !preg_match('/^(?:USU|USR)[0-9]{6}$/', $idUsuario))
        || $nombre === ""
        || !preg_match('/^[0-9]{6,15}$/', $identificacion)
        || !filter_var($correo, FILTER_VALIDATE_EMAIL)
        || $contrasena === ""
        || !in_array($rol, $rolesPermitidos, true)) {
        responderCreacion(["ok" => false, "error" => "Los datos del usuario no son válidos."], 400);
    }

    if ($rol === "CONTADOR") {
        responderCreacion([
            "ok" => false,
            "error" => "Un contador no puede crear otro usuario con rol Contador."
        ], 403);
    }

    $carga = json_encode([
        "token" => $tokenActivo,
        "id_usuario" => $idUsuario,
        "nombre" => $nombre,
        "identificacion" => $identificacion,
        "correo_electronico" => $correo,
        "contrasena" => $contrasena,
        "rol" => $rol
    ], JSON_UNESCAPED_UNICODE);

    if ($carga === false) {
        responderCreacion(["ok" => false, "error" => "No fue posible preparar la solicitud."], 500);
    }

    $baseAgw = getenv("URL_BASE_AGW_USUARIOS") ?: ($variables["URL_BASE_AGW_USUARIOS"] ?? "http://127.0.0.1:8000");
    $baseAgw = rtrim((string)$baseAgw, "/");
    if (str_ends_with($baseAgw, "/agw/verificar-acceso")) {
        $baseAgw = substr($baseAgw, 0, -strlen("/agw/verificar-acceso"));
    }

    $curl = curl_init($baseAgw . "/usuarios/crear");
    if ($curl === false) {
        responderCreacion(["ok" => false, "error" => "No fue posible iniciar la conexión con el servicio de usuarios."], 502);
    }

    curl_setopt_array($curl, [
        CURLOPT_POST => true,
        CURLOPT_POSTFIELDS => $carga,
        CURLOPT_HTTPHEADER => ["Content-Type: application/json", "Accept: application/json"],
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_CONNECTTIMEOUT => 3,
        CURLOPT_TIMEOUT => 15
    ]);

    $respuesta = curl_exec($curl);
    $errorCurl = curl_error($curl);
    $estado = (int)curl_getinfo($curl, CURLINFO_HTTP_CODE);
    curl_close($curl);

    if ($respuesta === false) {
        error_log("No fue posible crear el usuario con el AGW: " . $errorCurl);
        responderCreacion(["ok" => false, "error" => "No fue posible comunicarse con el servicio de usuarios."], 502);
    }

    $json = json_decode((string)$respuesta, true);
    if (is_array($json)) {
        if (!empty($acceso["token"]) && empty($json["token"]) && ($json["ok"] ?? false) === true) {
            $json["token"] = $tokenActivo;
        }
        responderCreacion($json, $estado >= 100 && $estado <= 599 ? $estado : 502);
    }

    responderCreacion(
        ["ok" => false, "error" => "El servicio devolvió una respuesta inválida."],
        $estado >= 100 && $estado <= 599 ? $estado : 502
    );
} catch (Throwable $error) {
    error_log($error->getMessage());
    responderCreacion(["ok" => false, "error" => "No fue posible crear el usuario"], 500);
}