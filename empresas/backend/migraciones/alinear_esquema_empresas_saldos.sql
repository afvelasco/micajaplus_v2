-- El volcado de MariaDB 10.4 no contiene estas columnas, pero el codigo del
-- modulo las utiliza. Aplicar sobre la base mi_caja_plus_adso09.
-- Esta migracion asume que detalles_saldos_iniciales aun no tiene registros
-- que necesiten una subcuenta asignada manualmente.

ALTER TABLE empresas
    ADD COLUMN apertura_bloqueada TINYINT(1) NOT NULL DEFAULT 0;

ALTER TABLE detalles_saldos_iniciales
    ADD COLUMN subcuenta VARCHAR(6) NOT NULL AFTER id_saldo_inicial,
    ADD KEY idx_detalles_saldos_subcuenta (subcuenta),
    ADD CONSTRAINT fk_detalles_saldos_subcuenta
        FOREIGN KEY (subcuenta) REFERENCES puc (subcuenta);
