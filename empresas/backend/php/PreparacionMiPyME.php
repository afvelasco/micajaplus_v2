<?php
declare(strict_types=1);

final class PreparacionMiPyME
{
    public static function asegurar(PDO $pdo): void
    {
        $database = $pdo->query('SELECT DATABASE()')->fetchColumn();
        if (!is_string($database) || $database === '') {
            throw new ApiError('No hay una base de datos seleccionada para configurar MiPyME.', 503);
        }

        $lockName = 'micaja_mipyme_' . hash('sha256', $database);
        $lockName = substr($lockName, 0, 64);
        $lock = $pdo->prepare('SELECT GET_LOCK(:nombre, 10)');
        $lock->execute(['nombre' => $lockName]);
        if ((int)$lock->fetchColumn() !== 1) {
            throw new ApiError('No se pudo obtener el bloqueo para preparar MiPyME. Inténtalo nuevamente.', 503);
        }

        try {
            $objects = $pdo->query(
                "SELECT TABLE_NAME FROM information_schema.TABLES
                 WHERE TABLE_SCHEMA = DATABASE()
                 AND TABLE_NAME IN ('mipyme_uvt_anual', 'mipyme_limites_uvt', 'clasificacion_mipyme_vigente')"
            )->fetchAll(PDO::FETCH_COLUMN);
            if (count($objects) === 3) {
                $view = $pdo->query(
                    "SELECT SECURITY_TYPE FROM information_schema.VIEWS
                     WHERE TABLE_SCHEMA = DATABASE()
                     AND TABLE_NAME = 'clasificacion_mipyme_vigente'"
                )->fetchColumn();
                if (!is_string($view) || strcasecmp(trim($view), 'INVOKER') !== 0) {
                    $pdo->exec(
                        'CREATE OR REPLACE SQL SECURITY INVOKER VIEW clasificacion_mipyme_vigente AS
                         SELECT c.id_clasificacion, c.actividad, c.tamano, c.tipo_mipyme,
                                l.ingreso_min_uvt * u.valor_uvt AS ingreso_min,
                                l.ingreso_max_uvt * u.valor_uvt AS ingreso_max,
                                c.fecha_inicializacion, c.autorizado_por
                         FROM clasificacion_mipyme c
                         JOIN mipyme_limites_uvt l ON l.id_clasificacion = c.id_clasificacion
                           AND ((l.ingreso_max_uvt > l.ingreso_min_uvt AND LOWER(c.tamano) <> \'grande\')
                             OR (l.ingreso_max_uvt IS NULL AND LOWER(c.tamano) = \'grande\'))
                         JOIN mipyme_uvt_anual u ON u.anio = YEAR(CURRENT_DATE()) AND u.valor_uvt > 0'
                    );
                }
                return;
            }
            if ($objects !== []) {
                throw new ApiError(
                    'La configuración MiPyME está incompleta. Un administrador debe revisarla antes de continuar.',
                    503
                );
            }

            $expected = [
                '1' => ['Manufactura', 'micro'],
                '2' => ['Manufactura', 'pequeña'],
                '3' => ['Manufactura', 'mediana'],
                '4' => ['Servicios', 'micro'],
                '5' => ['Servicios', 'pequeña'],
                '6' => ['Servicios', 'mediana'],
                '7' => ['Comercio', 'micro'],
                '8' => ['Comercio', 'pequeña'],
                '9' => ['Comercio', 'mediana'],
                '10' => ['Manufactura', 'grande'],
                '11' => ['Servicios', 'grande'],
                '12' => ['Comercio', 'grande'],
            ];
            $rows = $pdo->query(
                'SELECT id_clasificacion, actividad, tamano FROM clasificacion_mipyme'
            )->fetchAll(PDO::FETCH_ASSOC);
            $found = [];
            foreach ($rows as $row) {
                $id = (string)$row['id_clasificacion'];
                if (!isset($expected[$id])) {
                    throw new ApiError(
                        'El catálogo MiPyME contiene identificadores no compatibles. '
                        . 'Un administrador debe revisarlo antes de continuar.',
                        503
                    );
                }
                if (strcasecmp(trim((string)$row['actividad']), $expected[$id][0]) !== 0
                    || strcasecmp(trim((string)$row['tamano']), $expected[$id][1]) !== 0) {
                    throw new ApiError(
                        'El catálogo MiPyME no coincide con los identificadores esperados. '
                        . 'Un administrador debe revisarlo antes de continuar.',
                        503
                    );
                }
                $found[$id] = true;
            }
            for ($id = 1; $id <= 9; $id++) {
                if (!isset($found[(string)$id])) {
                    throw new ApiError(
                        'El catálogo MiPyME está incompleto. Un administrador debe revisarlo antes de continuar.',
                        503
                    );
                }
            }

            $path = dirname(__DIR__) . DIRECTORY_SEPARATOR . 'migraciones'
                . DIRECTORY_SEPARATOR . 'clasificacion_mipyme_uvt.sql';
            if (!is_readable($path)) {
                throw new ApiError('No se encontró la configuración inicial de MiPyME.', 503);
            }
            $sql = file_get_contents($path);
            if ($sql === false || trim($sql) === '') {
                throw new ApiError('No se encontró la configuración inicial de MiPyME.', 503);
            }
            $pdo->exec($sql);
        } catch (PDOException $error) {
            error_log('[MiPyME] No se pudo preparar la base de datos: ' . $error->getMessage());
            throw new ApiError(
                'No se pudo preparar MiPyME automáticamente. Revisa los permisos de la base y el registro del servidor.',
                503
            );
        } finally {
            $release = $pdo->prepare('SELECT RELEASE_LOCK(:nombre)');
            $release->execute(['nombre' => $lockName]);
        }
    }
}
