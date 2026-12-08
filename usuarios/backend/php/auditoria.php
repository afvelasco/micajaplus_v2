<?php
declare(strict_types=1);

function registrarAuditoriaPhp(
    string $evento,
    string $actor = "sistema",
    string $objetivo = "",
    string $resultado = "OK",
    string $detalle = ""
): void {
    $dirLogs = dirname(__DIR__) . DIRECTORY_SEPARATOR . "logs";
    if (!is_dir($dirLogs)) {
        @mkdir($dirLogs, 0775, true);
    }
    $archivo = $dirLogs . DIRECTORY_SEPARATOR . "auditoria.log";
    $ip = (string)($_SERVER["REMOTE_ADDR"] ?? "");
    $payload = json_encode([
        "evento" => $evento,
        "actor" => $actor ?: "sistema",
        "objetivo" => $objetivo,
        "resultado" => $resultado,
        "ip" => $ip,
        "detalle" => $detalle,
    ], JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);

    if ($payload !== false) {
        $linea = date("Y-m-d H:i:s") . " | " . $payload . PHP_EOL;
        @file_put_contents($archivo, $linea, FILE_APPEND | LOCK_EX);
    }
}