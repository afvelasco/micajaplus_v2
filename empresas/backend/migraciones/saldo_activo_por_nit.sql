SELECT nit, COUNT(*) AS cantidad
FROM saldos_iniciales
WHERE estado = 'ACTIVO'
GROUP BY nit
HAVING COUNT(*) > 1;

ALTER TABLE saldos_iniciales
    ADD COLUMN nit_activo VARCHAR(11)
        GENERATED ALWAYS AS (
            CASE WHEN estado = 'ACTIVO' THEN nit ELSE NULL END
        ) STORED,
    ADD UNIQUE KEY uq_saldos_iniciales_nit_activo (nit_activo);
