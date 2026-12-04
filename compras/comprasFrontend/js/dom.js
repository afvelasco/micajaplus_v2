
export const DOM_COMPRAS = {
    barra_superior: {
        contenedor: document.getElementById("barra_superior"),
        nombre_empresa: document.getElementById("nombre_empresa")
    },
    navegacion: {
        btn_nueva_compra: document.getElementById("btn_nueva_compra"),
        btn_volver_historial: document.getElementById("btn_volver_historial"),
        btn_cancelar_compra: document.getElementById("btn_cancelar_compra")
    },
    filtros: {
        contenedor: document.getElementById("filtros_busqueda"),
        busqueda: document.getElementById("busqueda"),
        tipo: document.getElementById("filtro_tipo"),
        fecha_desde: document.getElementById("fecha_desde"),
        fecha_hasta: document.getElementById("fecha_hasta")
    },
    historial: {
        contenedor: document.getElementById("historial_compras"),
        encabezado: document.getElementById("agg_compras"),
        contador: document.getElementById("contador_compras"),
        estado: document.getElementById("estado_historial"),
        lista: document.getElementById("lista_compras"),
        plantilla: document.getElementById("plantilla_compra")
    },
    detalle: {
        contenedor: document.getElementById("detalle_compra"),
        contenido: document.getElementById("contenido_detalle_compra"),
        btn_cerrar: document.getElementById("btn_cerrar_detalle")
    },
    formulario: {
        contenedor: document.getElementById("nueva_compra"),
        formulario: document.getElementById("formulario_nueva_compra"),
        estado: document.getElementById("estado_formulario"),
        nit_empresa: document.getElementById("nit_empresa"),
        id_compra: document.getElementById("id_compra"),
        numero_factura: document.getElementById("numero_factura"),
        fecha_emision: document.getElementById("fecha_emision"),
        fecha_vencimiento: document.getElementById("fecha_vencimiento"),
        pago_contado: document.getElementById("pago_contado"),
        pago_credito: document.getElementById("pago_credito"),
        metodo_pago: document.getElementById("metodo_pago"),
        soporte: document.getElementById("soporte_compra"),
        btn_registrar: document.getElementById("btn_registrar_compra")
    },
    proveedores: {
        contenedor: document.getElementById("seleccion_proveedor"),
        buscador: document.getElementById("buscar_proveedor"),
        documento: document.getElementById("proveedor_documento"),
        lista: document.getElementById("lista_proveedores"),
        estado: document.getElementById("estado_proveedor")
    },
    items: {
        contenedor: document.getElementById("informacion_compra"),
        tabla: document.getElementById("tabla_items"),
        lista: document.getElementById("lista_items"),
        plantilla: document.getElementById("items"),
        estado_catalogo: document.getElementById("estado_catalogo"),
        btn_agregar: document.getElementById("btn_agregar_item")
    },
    retenciones: {
        contenedor: document.getElementById("seccion_retenciones"),
        activar: document.getElementById("activar_retenciones"),
        aplicables: document.getElementById("retenciones_aplicables"),
        aviso: document.getElementById("aviso_retenciones"),
        fuente: {
            aplicar: document.getElementById("aplicar_rte_fte"),
            informacion: document.getElementById("informacion_retencion_fuente"),
            porcentaje: document.getElementById("porcentaje_retencion_fuente"),
            valor: document.getElementById("valor_retencion_fuente")
        },
        iva: {
            aplicar: document.getElementById("aplicar_rte_iva"),
            informacion: document.getElementById("informacion_rte_iva"),
            porcentaje: document.getElementById("porcentaje_rte_iva"),
            valor: document.getElementById("valor_rte_iva")
        },
        ica: {
            aplicar: document.getElementById("aplicar_rte_ica"),
            informacion: document.getElementById("informacion_rte_ica"),
            porcentaje: document.getElementById("porcentaje_rte_ica"),
            valor: document.getElementById("valor_rte_ica")
        }
    },
    resumen: {
        contenedor: document.getElementById("resumen_compra"),
        subtotal: document.getElementById("valor_subtotal"),
        iva: document.getElementById("valor_iva"),
        retenciones: document.getElementById("valor_total_retenciones"),
        total_pagar: document.getElementById("valor_total_pagar")
    },
    contabilidad: {
        contenedor: document.getElementById("asiento_contable"),
        tabla: document.getElementById("tabla_asiento_contable"),
        lista: document.getElementById("lista_movimientos_contables"),
        plantilla: document.getElementById("plantilla_movimiento_contable"),
        total_debe: document.getElementById("total_debe"),
        total_haber: document.getElementById("total_haber"),
        estado: document.getElementById("estado_asiento")
    }
};

export const SELECTORES_COMPRAS = Object.freeze({
    historial: Object.freeze({
        tarjeta: ".tarjeta_compra",
        proveedor: ".nombre_proveedor",
        id_compra: ".id_compra",
        fecha: ".fecha_compra",
        forma_pago: ".forma_pago",
        total: ".total_compra",
        btn_detalle: ".btn_detalle_compra"
    }),
    items: Object.freeze({
        fila: ".fila_item",
        id_elemento: ".id_elemento_factura",
        producto: ".selector_producto",
        descripcion: ".descripcion_compra",
        puc: ".puc",
        btn_buscar_puc: ".btn_buscar_puc",
        sugerencias_puc: ".lista_sugerencias_puc",
        cantidad: ".cantidad",
        unitario: ".unitario",
        iva: ".selector_iva",
        subtotal: ".valor_subtotal",
        btn_acciones: ".btn_acciones",
        lista_acciones: ".lista_acciones",
        btn_editar: ".accion_editar",
        btn_eliminar: ".accion_eliminar"
    }),
    contabilidad: Object.freeze({
        fila: ".fila_movimiento",
        codigo_cuenta: ".codigo_cuenta",
        nombre_cuenta: ".nombre_cuenta",
        nombre_tercero: ".nombre_tercero",
        debe: ".valor_debe",
        haber: ".valor_haber"
    })
});

export function validarReferenciasDOM() {
    const faltantes = [];

    function recorrerReferencias(objeto, ruta = "DOM_COMPRAS") {
        for (const [clave, valor] of Object.entries(objeto)) {
            const referencia = `${ruta}.${clave}`;
            if (valor instanceof Element) continue;
            if (valor === null || valor === undefined) {
                faltantes.push({ tipo: "Elemento HTML", referencia });
            } else if (typeof valor === "object") {
                recorrerReferencias(valor, referencia);
            } else {
                faltantes.push({ tipo: "Referencia invalida", referencia });
            }
        }
    }

    recorrerReferencias(DOM_COMPRAS);

    const plantillas = [
        { nombre: "historial", id: "plantilla_compra", elemento: DOM_COMPRAS.historial.plantilla, selectores: SELECTORES_COMPRAS.historial },
        { nombre: "items", id: "items", elemento: DOM_COMPRAS.items.plantilla, selectores: SELECTORES_COMPRAS.items },
        { nombre: "contabilidad", id: "plantilla_movimiento_contable", elemento: DOM_COMPRAS.contabilidad.plantilla, selectores: SELECTORES_COMPRAS.contabilidad }
    ];

    for (const plantilla of plantillas) {
        if (!(plantilla.elemento instanceof HTMLTemplateElement)) {
            faltantes.push({ tipo: "Plantilla HTML", referencia: `#${plantilla.id}` });
            continue;
        }
        for (const [clave, selector] of Object.entries(plantilla.selectores)) {
            if (!plantilla.elemento.content.querySelector(selector)) {
                faltantes.push({
                    tipo: "Selector dinamico",
                    referencia: `SELECTORES_COMPRAS.${plantilla.nombre}.${clave}`,
                    selector,
                    plantilla: plantilla.id
                });
            }
        }
    }

    if (faltantes.length > 0) {
        console.error(`MiCaja+ | ${faltantes.length} referencias invalidas.`);
        console.table(faltantes);
        return false;
    }

    console.info("MiCaja+ | Referencias al DOM verificadas correctamente.");
    return true;
}