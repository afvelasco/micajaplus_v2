CREATE TABLE IF NOT EXISTS empresas_codigos_ciiu (
    nit VARCHAR(11) NOT NULL,
    codigo_actividad_economica VARCHAR(10) NOT NULL,
    posicion TINYINT UNSIGNED NOT NULL,
    PRIMARY KEY (nit, codigo_actividad_economica),
    UNIQUE KEY uq_empresa_ciiu_posicion (nit, posicion),
    CONSTRAINT fk_empresa_ciiu_empresa FOREIGN KEY (nit) REFERENCES empresas (nit),
    CONSTRAINT fk_empresa_ciiu_codigo FOREIGN KEY (codigo_actividad_economica)
        REFERENCES codigo_ciiu (codigo_actividad_economica)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
