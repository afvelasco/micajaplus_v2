/* La UVT de cada año debe registrarse explícitamente antes de usar esa vigencia. */
CREATE TABLE IF NOT EXISTS mipyme_uvt_anual (
    anio SMALLINT UNSIGNED NOT NULL PRIMARY KEY,
    valor_uvt INT UNSIGNED NOT NULL
);

CREATE TABLE IF NOT EXISTS mipyme_limites_uvt (
    id_clasificacion VARCHAR(10) NOT NULL PRIMARY KEY,
    ingreso_min_uvt INT UNSIGNED NOT NULL,
    ingreso_max_uvt INT UNSIGNED NULL,
    CONSTRAINT fk_mipyme_limites_clasificacion FOREIGN KEY (id_clasificacion)
        REFERENCES clasificacion_mipyme (id_clasificacion)
);

ALTER TABLE mipyme_limites_uvt MODIFY ingreso_max_uvt INT UNSIGNED NULL;

INSERT INTO clasificacion_mipyme
    (id_clasificacion, actividad, tamano, tipo_mipyme, ingreso_min, ingreso_max, autorizado_por)
VALUES
    ('10', 'Manufactura', 'grande', 'Manufactura grande', 0, NULL, 'sistema'),
    ('11', 'Servicios', 'grande', 'Servicios grande', 0, NULL, 'sistema'),
    ('12', 'Comercio', 'grande', 'Comercio grande', 0, NULL, 'sistema')
ON DUPLICATE KEY UPDATE id_clasificacion = VALUES(id_clasificacion);

INSERT INTO mipyme_uvt_anual (anio, valor_uvt) VALUES (2026, 52374)
    ON DUPLICATE KEY UPDATE anio = VALUES(anio);

INSERT INTO mipyme_limites_uvt (id_clasificacion, ingreso_min_uvt, ingreso_max_uvt) VALUES
    ('1', 0, 23563), ('2', 23563, 204995), ('3', 204995, 1736565),
    ('4', 0, 32988), ('5', 32988, 131951), ('6', 131951, 483034),
    ('7', 0, 44769), ('8', 44769, 431196), ('9', 431196, 2160692),
    ('10', 1736565, NULL), ('11', 483034, NULL), ('12', 2160692, NULL)
    ON DUPLICATE KEY UPDATE
        ingreso_min_uvt = VALUES(ingreso_min_uvt), ingreso_max_uvt = VALUES(ingreso_max_uvt);

CREATE OR REPLACE SQL SECURITY INVOKER VIEW clasificacion_mipyme_vigente AS
SELECT c.id_clasificacion, c.actividad, c.tamano, c.tipo_mipyme,
       l.ingreso_min_uvt * u.valor_uvt AS ingreso_min,
       l.ingreso_max_uvt * u.valor_uvt AS ingreso_max,
        c.fecha_inicializacion, c.autorizado_por
FROM clasificacion_mipyme c
JOIN mipyme_limites_uvt l ON l.id_clasificacion = c.id_clasificacion
    AND ((l.ingreso_max_uvt > l.ingreso_min_uvt AND LOWER(c.tamano) <> 'grande')
        OR (l.ingreso_max_uvt IS NULL AND LOWER(c.tamano) = 'grande'))
JOIN mipyme_uvt_anual u ON u.anio = YEAR(CURRENT_DATE()) AND u.valor_uvt > 0;
