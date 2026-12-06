ALTER TABLE `venta_producto_servicio`
  ADD COLUMN `id_iva` varchar(9) DEFAULT NULL AFTER `precio_venta`,
  ADD KEY `idx_vps_iva` (`id_iva`),
  ADD CONSTRAINT `fk_vps_iva` FOREIGN KEY (`id_iva`) REFERENCES `iva` (`id_iva`);
