<?php
declare(strict_types=1);

final class PreparacionRangoMiPyME
{
    public static function asegurar(PDO $pdo): void
    {
        try {
            $pdo->query('SELECT nit, ingreso_minimo, ingreso_maximo FROM empresas_rango_ingresos_mipyme WHERE 1 = 0');
            return;
        } catch (PDOException $error) {
            if (($error->errorInfo[1] ?? null) !== 1146
                || !str_contains($error->getMessage(), 'empresas_rango_ingresos_mipyme')) {
                throw $error;
            }
        }

        $path = dirname(__DIR__) . DIRECTORY_SEPARATOR . 'migraciones'
            . DIRECTORY_SEPARATOR . 'rango_ingresos_mipyme_empresa.sql';
        if (!is_readable($path) || ($sql = file_get_contents($path)) === false || trim($sql) === '') {
            throw new ApiError('No se encontró la configuración del rango de ingresos MiPyME.', 503);
        }
        try {
            $pdo->exec($sql);
        } catch (PDOException $error) {
            error_log('[MiPyME] No se pudo preparar el rango de ingresos: ' . $error->getMessage());
            throw new ApiError(
                'No se pudo preparar el registro de ingresos MiPyME. Revisa los permisos de la base y el registro del servidor.',
                503
            );
        }
    }
}
