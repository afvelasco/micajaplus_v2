<?php

session_start();

header("Content-Type: application/json; charset=utf-8");

function responder($datos, $codigo = 200) {
    http_response_code($codigo);
    echo json_encode($datos, JSON_UNESCAPED_UNICODE);
    exit;
}

if (empty($_SESSION["csrf_equipo"])) {

    $_SESSION["csrf_equipo"] = bin2hex(random_bytes(32));

}

try {

    require_once __DIR__ . "/configuracion_bd.php";
    require_once __DIR__ . "/seguridad_agw.php";
    require_once __DIR__ . "/auditoria.php";
    $metodo = $_SERVER["REQUEST_METHOD"];

    if ($metodo === "GET") {

        $datos = $_GET;

    } elseif ($metodo === "POST") {

        $datos = json_decode(
            file_get_contents("php://input"),
            true
        );

        if (!is_array($datos)) {

            responder([
                "success" => false,
                "mensaje" => "Datos inválidos."
            ], 400);

        }

        if (!hash_equals(
            $_SESSION["csrf_equipo"],
            $_SERVER["HTTP_X_CSRF_TOKEN"] ?? ""
        )) {

            responder([
                "success" => false,
                "mensaje" => "Token de seguridad inválido."
            ], 403);

        }

    } else {

        responder([
            "success" => false,
            "mensaje" => "Método no permitido."
        ], 405);

    }

    $accion = $datos["accion"] ?? "";

    $nit = trim((string) ($datos["nit"] ?? ""));

    $id_usuario = trim(
        (string) ($datos["id_usuario"] ?? "")
    );

    if (!preg_match('/^[0-9]{6,11}$/', $nit)) {

        responder([
            "success" => false,
            "mensaje" => "Debe seleccionar una empresa válida."
        ], 400);

    }

    $acceso = exigirContadorEnEmpresa($nit);
    $actor = trim((string)($acceso["autorizado_por"] ?? $acceso["id_usuario"] ?? "sistema")) ?: "sistema";

    $stmt = $conexion->prepare(
        "SELECT nit
        FROM empresas
        WHERE nit = ?
        AND estado = 'ACTIVO'"
    );

    $stmt->execute([$nit]);

    if (!$stmt->fetch()) {

        responder([
            "success" => false,
            "mensaje" => "Empresa inexistente o inactiva."
        ], 404);

    }

    if ($accion === "listar" && $metodo === "GET") {

        $sql = "SELECT
                    ue.id_usuario_empresa,
                    ue.id_usuario,
                    ue.nit,
                    u.nombre,
                    u.correo_electronico,
                    ue.rol,
                    ue.estado,
                    u.estado AS estado_usuario,
                    DATE_FORMAT(
                        ue.fecha_de_asignacion,
                        '%d/%m/%Y'
                    ) AS fecha_de_asignacion

                FROM usuarios_empresas ue

                INNER JOIN usuarios u
                    ON ue.id_usuario = u.id_usuario

                WHERE ue.nit = ?
                AND u.rol <> 'CONTADOR'

                ORDER BY u.nombre ASC";

        $stmt = $conexion->prepare($sql);

        $stmt->execute([$nit]);

        $equipo = $stmt->fetchAll(PDO::FETCH_ASSOC);

        $sql = "SELECT
                    u.id_usuario,
                    u.nombre,
                    u.correo_electronico,
                    u.rol

                FROM usuarios u

                WHERE u.estado = 'ACTIVO'
                AND u.rol <> 'CONTADOR'

                AND NOT EXISTS (

                    SELECT 1

                    FROM usuarios_empresas ue

                    WHERE ue.id_usuario = u.id_usuario
                    AND ue.nit = ?

                )

                ORDER BY u.nombre ASC";

        $stmt = $conexion->prepare($sql);

        $stmt->execute([$nit]);

        $disponibles = $stmt->fetchAll(PDO::FETCH_ASSOC);

        responder([
            "success" => true,
            "equipo" => $equipo,
            "disponibles" => $disponibles,
            "csrf_token" => $_SESSION["csrf_equipo"]
        ]);

    }

    if (
        $metodo !== "POST" ||
        !preg_match('/^(?:USU|USR)[0-9]{6}$/', $id_usuario)
    ) {

        responder([
            "success" => false,
            "mensaje" => "Solicitud inválida."
        ], 400);

    }

    if ($accion === "vincular") {

        $sql = "SELECT id_usuario_empresa

                FROM usuarios_empresas

                WHERE id_usuario = ?
                AND nit = ?";

        $stmt = $conexion->prepare($sql);

        $stmt->execute([
            $id_usuario,
            $nit
        ]);

        if ($stmt->fetch()) {

            responder([
                "success" => false,
                "mensaje" => "El usuario ya está vinculado."
            ], 409);

        }

        do {

            $id_usuario_empresa =
                "UE" . random_int(1000000, 9999999);

            $stmt = $conexion->prepare(
                "SELECT id_usuario_empresa
                FROM usuarios_empresas
                WHERE id_usuario_empresa = ?"
            );

            $stmt->execute([$id_usuario_empresa]);

        } while ($stmt->fetch());

        $sql = "INSERT INTO usuarios_empresas (

                    id_usuario_empresa,
                    id_usuario,
                    nit,
                    rol,
                    fecha_de_asignacion,
                    estado

                )

                SELECT

                    ?,
                    id_usuario,
                    ?,
                    rol,
                    CURRENT_TIMESTAMP,
                    'ACTIVO'

                FROM usuarios

                WHERE id_usuario = ?
                AND rol <> 'CONTADOR'
                AND estado = 'ACTIVO'";

        $stmt = $conexion->prepare($sql);

        $stmt->execute([
            $id_usuario_empresa,
            $nit,
            $id_usuario
        ]);

        if ($stmt->rowCount() === 0) {

            responder([
                "success" => false,
                "mensaje" => "Usuario inexistente o inactivo."
            ], 400);

        }

        registrarAuditoriaPhp("VINCULAR_EQUIPO", $actor, "{$id_usuario}@{$nit}", "OK", "id_vinculo={$id_usuario_empresa}");

        responder([
            "success" => true,
            "mensaje" => "Usuario vinculado correctamente.",
            "id_usuario_empresa" => $id_usuario_empresa
        ]);

    }

    if ($accion === "cambiar_acceso") {

        $estado = $datos["estado"] ?? "";

        if (!in_array(
            $estado,
            ["ACTIVO", "SUSPENDIDO"],
            true
        )) {

            responder([
                "success" => false,
                "mensaje" => "Estado inválido."
            ], 400);

        }

        $sql = "UPDATE usuarios_empresas ue

                INNER JOIN usuarios u
                    ON ue.id_usuario = u.id_usuario

                SET ue.estado = ?

                WHERE ue.id_usuario = ?
                AND ue.nit = ?
                AND u.rol <> 'CONTADOR'

                AND (
                    ? = 'SUSPENDIDO'
                    OR u.estado = 'ACTIVO'
                )";

        $stmt = $conexion->prepare($sql);

        $stmt->execute([
            $estado,
            $id_usuario,
            $nit,
            $estado
        ]);

        if ($stmt->rowCount() === 0) {

            responder([
                "success" => false,
                "mensaje" => "No se pudo modificar el acceso."
            ], 409);

        }

        registrarAuditoriaPhp("CAMBIAR_ACCESO_EQUIPO", $actor, "{$id_usuario}@{$nit}", "OK", "estado={$estado}");

        responder([
            "success" => true,
            "mensaje" => "Estado actualizado correctamente."
        ]);

    }

    if ($accion === "desvincular") {

        $sql = "DELETE ue
                FROM usuarios_empresas ue
                INNER JOIN usuarios u ON ue.id_usuario = u.id_usuario

                WHERE ue.id_usuario = ?
                AND ue.nit = ?
                AND u.rol <> 'CONTADOR'";

        $stmt = $conexion->prepare($sql);

        $stmt->execute([
            $id_usuario,
            $nit
        ]);

        if ($stmt->rowCount() === 0) {

            responder([
                "success" => false,
                "mensaje" => "La vinculación no existe."
            ], 404);

        }

        registrarAuditoriaPhp("DESVINCULAR_EQUIPO", $actor, "{$id_usuario}@{$nit}", "OK");

        responder([
            "success" => true,
            "mensaje" => "Usuario desvinculado correctamente."
        ]);

    }

    responder([
        "success" => false,
        "mensaje" => "Acción no válida."
    ], 400);

} catch (PDOException $e) {

    error_log($e->getMessage());

    if ((int) ($e->errorInfo[1] ?? 0) === 1062) {

        responder([
            "success" => false,
            "mensaje" => "Registro duplicado. Intenta nuevamente."
        ], 409);

    }

    responder([
        "success" => false,
        "mensaje" => "Error al gestionar el equipo."
    ], 500);

}