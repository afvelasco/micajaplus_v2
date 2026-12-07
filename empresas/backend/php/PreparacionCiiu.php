<?php
declare(strict_types=1);

final class PreparacionCiiu
{
    public static function asegurar(PDO $pdo): void
    {
        try {
            $pdo->query(
                'SELECT nit, codigo_actividad_economica, posicion FROM empresas_codigos_ciiu WHERE 1 = 0'
            );
            return;
        } catch (PDOException $error) {
            if (($error->errorInfo[1] ?? null) !== 1146
                || !str_contains($error->getMessage(), 'empresas_codigos_ciiu')) {
                throw $error;
            }
        }

        $path = dirname(__DIR__) . DIRECTORY_SEPARATOR . 'migraciones'
            . DIRECTORY_SEPARATOR . 'codigos_ciiu_empresa.sql';
        if (!is_readable($path)) {
            throw new ApiError('No se encontró la configuración inicial de códigos CIIU.', 503);
        }
        $sql = file_get_contents($path);
        if ($sql === false || trim($sql) === '') {
            throw new ApiError('No se encontró la configuración inicial de códigos CIIU.', 503);
        }
        try {
            $pdo->exec($sql);
        } catch (PDOException $error) {
            error_log('[CIIU] No se pudo preparar la base de datos: ' . $error->getMessage());
            throw new ApiError(
                'No se pudo preparar el registro de códigos CIIU. Revisa los permisos de la base y el registro del servidor.',
                503
            );
        }
    }
}
