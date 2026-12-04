-- Ejecutar una sola vez sobre una tabla vacía. No ejecutar si hay registros
-- existentes sin identificar primero a qué empresa pertenece cada uno.
ALTER TABLE venta_producto_servicio
    ADD COLUMN nit VARCHAR(11) NOT NULL FIRST,
    MODIFY COLUMN descuento DECIMAL(7, 4) DEFAULT NULL,
    ADD KEY idx_venta_producto_servicio_nit_estado_tipo (nit, estado, tipo),
    ADD CONSTRAINT fk_venta_producto_servicio_empresa
        FOREIGN KEY (nit) REFERENCES empresas (nit);
