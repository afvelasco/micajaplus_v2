-- Guarda los totales y el soporte opcional de imagen del balance histórico.
ALTER TABLE saldos_iniciales
    ADD COLUMN imagen_balance_general MEDIUMBLOB NULL,
    ADD COLUMN imagen_mime_type VARCHAR(32) NULL,
    ADD COLUMN imagen_nombre VARCHAR(255) NULL;
