CREATE TABLE IF NOT EXISTS empresas_rango_ingresos_mipyme (
    nit VARCHAR(11) NOT NULL PRIMARY KEY,
    ingreso_minimo BIGINT UNSIGNED NOT NULL,
    ingreso_maximo BIGINT UNSIGNED NULL,
    CONSTRAINT fk_empresa_rango_mipyme FOREIGN KEY (nit) REFERENCES empresas (nit)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
