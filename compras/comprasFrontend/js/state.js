export const ESTADO_COMPRAS = {
    sesion: {
        token: null,
        usuario: null,
        nit_empresa: null,
        nombre_empresa: null,
        rol_en_empresa: null
    },
    interfaz: {
        seccion_activa: "historial_compras",
        cargando: false,
        guardando: false,
        disponible: false
    },
    filtros: {
        busqueda: "",
        tipo: "",
        fecha_desde: "",
        fecha_hasta: ""
    },
    compras: [],
    proveedores: [],
    productos_servicios: [],
    cuentas_puc: [],
    proveedor_seleccionado: null,
    compra_seleccionada: null,
    nueva_compra: {
        id_compra: null,
        numero_factura: "",
        fecha_emision: "",
        fecha_vencimiento: "",
        forma_pago: null,
        metodo_pago: null,
        elementos: [],
        soporte: null
    },
    totales: {
        subtotal: 0,
        iva: 0,
        retencion_fuente: 0,
        rete_iva: 0,
        rete_ica: 0,
        total_retenciones: 0,
        total_pagar: 0
    },
    contabilidad: {
        movimientos: [],
        total_debe: 0,
        total_haber: 0,
        diferencia: 0,
        cuadrado: false
    },
    control: {
        temporizador_proveedores: null,
        temporizador_busqueda: null,
        peticion_proveedores: null,
        peticion_historial: null,
        peticion_catalogo: null,
        peticion_detalle: null
    }
};