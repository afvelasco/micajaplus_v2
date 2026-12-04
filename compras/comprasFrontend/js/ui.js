import { ESTADO_COMPRAS } from "./state.js";
import { DOM_COMPRAS } from "./dom.js";
import { obtenerFechaLocal, formatearMoneda } from "./utils.js";

export function mostrarEmpresaActiva() {
    const { nit_empresa, nombre_empresa } = ESTADO_COMPRAS.sesion;
    DOM_COMPRAS.barra_superior.nombre_empresa.textContent = nombre_empresa;
    DOM_COMPRAS.formulario.nit_empresa.value = nit_empresa;
}

export function inicializarFiltrosCompras() {
    ESTADO_COMPRAS.filtros = { busqueda: "", tipo: "", fecha_desde: "", fecha_hasta: "" };
    DOM_COMPRAS.filtros.busqueda.value = "";
    DOM_COMPRAS.filtros.tipo.value = "";
    DOM_COMPRAS.filtros.fecha_desde.value = "";
    DOM_COMPRAS.filtros.fecha_hasta.value = "";
}

export function inicializarFormularioCompra() {
    const fecha_actual = obtenerFechaLocal();
    const formulario = DOM_COMPRAS.formulario;
    formulario.formulario.reset();

    clearTimeout(ESTADO_COMPRAS.control.temporizador_proveedores);
    ESTADO_COMPRAS.control.peticion_proveedores?.abort();
    ESTADO_COMPRAS.control.peticion_catalogo?.abort();
    ESTADO_COMPRAS.control.temporizador_proveedores = null;
    ESTADO_COMPRAS.control.peticion_proveedores = null;
    ESTADO_COMPRAS.control.peticion_catalogo = null;

    ESTADO_COMPRAS.nueva_compra = {
        id_compra: null,
        numero_factura: "",
        fecha_emision: fecha_actual,
        fecha_vencimiento: fecha_actual,
        forma_pago: "CONTADO",
        metodo_pago: null,
        elementos: [],
        soporte: null
    };
    ESTADO_COMPRAS.proveedor_seleccionado = null;
    ESTADO_COMPRAS.proveedores = [];
    ESTADO_COMPRAS.productos_servicios = [];
    ESTADO_COMPRAS.cuentas_puc = [];

    formulario.nit_empresa.value = ESTADO_COMPRAS.sesion.nit_empresa || "";
    formulario.id_compra.value = "";
    formulario.numero_factura.value = "";
    formulario.fecha_emision.value = fecha_actual;
    formulario.fecha_vencimiento.value = fecha_actual;
    formulario.pago_contado.checked = true;
    formulario.pago_credito.checked = false;
    formulario.metodo_pago.value = "";
    formulario.soporte.value = "";

    DOM_COMPRAS.proveedores.buscador.value = "";
    DOM_COMPRAS.proveedores.buscador.setCustomValidity("");
    DOM_COMPRAS.proveedores.documento.value = "";
    DOM_COMPRAS.proveedores.lista.replaceChildren();
    DOM_COMPRAS.proveedores.lista.hidden = true;
    DOM_COMPRAS.proveedores.estado.textContent = "";

    DOM_COMPRAS.items.lista.replaceChildren();
    DOM_COMPRAS.items.estado_catalogo.textContent = "Selecciona un proveedor para cargar su catalogo.";

    DOM_COMPRAS.items.btn_agregar.disabled = true;
    formulario.btn_registrar.disabled = true;
    formulario.numero_factura.disabled = true;
    formulario.soporte.disabled = true;
    DOM_COMPRAS.retenciones.activar.checked = false;
    DOM_COMPRAS.retenciones.activar.disabled = true;
    DOM_COMPRAS.retenciones.aplicables.disabled = true;
    formulario.estado.textContent = "";
}

export function inicializarTotalesCompra() {
    ESTADO_COMPRAS.totales = {
        subtotal: 0,
        iva: 0,
        retencion_fuente: 0,
        rete_iva: 0,
        rete_ica: 0,
        total_retenciones: 0,
        total_pagar: 0
    };
    const valor_inicial = formatearMoneda(0);
    DOM_COMPRAS.resumen.subtotal.value = valor_inicial;
    DOM_COMPRAS.resumen.iva.value = valor_inicial;
    DOM_COMPRAS.resumen.retenciones.value = valor_inicial;
    DOM_COMPRAS.resumen.total_pagar.value = valor_inicial;

    const grupos = [
        DOM_COMPRAS.retenciones.fuente,
        DOM_COMPRAS.retenciones.iva,
        DOM_COMPRAS.retenciones.ica
    ];
    for (const retencion of grupos) {
        retencion.aplicar.checked = false;
        retencion.porcentaje.value = "0 %";
        retencion.valor.value = valor_inicial;
    }
}

export function inicializarAsientoContable() {
    ESTADO_COMPRAS.contabilidad = { movimientos: [], total_debe: 0, total_haber: 0, diferencia: 0, cuadrado: false };
    DOM_COMPRAS.contabilidad.lista.replaceChildren();
    DOM_COMPRAS.contabilidad.total_debe.value = formatearMoneda(0);
    DOM_COMPRAS.contabilidad.total_haber.value = formatearMoneda(0);
    DOM_COMPRAS.contabilidad.estado.textContent = "No existen movimientos contables.";
}

export function prepararInterfazInicial() {
    ESTADO_COMPRAS.interfaz.seccion_activa = "historial_compras";
    ESTADO_COMPRAS.interfaz.guardando = false;
    ESTADO_COMPRAS.compras = [];
    ESTADO_COMPRAS.compra_seleccionada = null;

    DOM_COMPRAS.historial.contenedor.hidden = false;
    DOM_COMPRAS.historial.encabezado.hidden = false;
    DOM_COMPRAS.filtros.contenedor.hidden = false;
    DOM_COMPRAS.formulario.contenedor.hidden = true;
    DOM_COMPRAS.detalle.contenedor.hidden = true;
    DOM_COMPRAS.historial.lista.hidden = false;
    DOM_COMPRAS.historial.lista.replaceChildren();
    DOM_COMPRAS.detalle.contenido.replaceChildren();
    DOM_COMPRAS.historial.contador.textContent = "Documentos encontrados: 0";
    DOM_COMPRAS.historial.estado.textContent = "Inicializando modulo de compras...";
}

export function establecerEstadoCarga(cargando, mensaje = "") {
    ESTADO_COMPRAS.interfaz.cargando = Boolean(cargando);
    DOM_COMPRAS.historial.estado.textContent = mensaje;
    DOM_COMPRAS.historial.contenedor.setAttribute("aria-busy", String(Boolean(cargando)));
    const deshabilitar = Boolean(cargando) || !ESTADO_COMPRAS.interfaz.disponible;
    DOM_COMPRAS.filtros.busqueda.disabled = deshabilitar;
    DOM_COMPRAS.filtros.tipo.disabled = deshabilitar;
    DOM_COMPRAS.filtros.fecha_desde.disabled = deshabilitar;
    DOM_COMPRAS.filtros.fecha_hasta.disabled = deshabilitar;
}

export function establecerDisponibilidadModulo(disponible) {
    ESTADO_COMPRAS.interfaz.disponible = Boolean(disponible);
    const boton = DOM_COMPRAS.navegacion.btn_nueva_compra;
    boton.setAttribute("aria-disabled", String(!disponible));
    boton.tabIndex = disponible ? 0 : -1;
    const deshabilitar = !disponible || ESTADO_COMPRAS.interfaz.cargando;
    DOM_COMPRAS.filtros.busqueda.disabled = deshabilitar;
    DOM_COMPRAS.filtros.tipo.disabled = deshabilitar;
    DOM_COMPRAS.filtros.fecha_desde.disabled = deshabilitar;
    DOM_COMPRAS.filtros.fecha_hasta.disabled = deshabilitar;
    if (!disponible) {
        DOM_COMPRAS.items.btn_agregar.disabled = true;
        DOM_COMPRAS.formulario.btn_registrar.disabled = true;
    }
}

export function manejarErrorInicializacion(error) {
    const mensaje = error.message || "No fue posible inicializar el modulo.";
    console.error("MiCaja+ | Error de inicializacion:", mensaje);
    establecerDisponibilidadModulo(false);
    establecerEstadoCarga(false, mensaje);
    if (error.codigo === 401 || error.codigo === 403) {
        ESTADO_COMPRAS.sesion = { token: null, usuario: null, nit_empresa: null, nombre_empresa: null, rol_en_empresa: null };
        DOM_COMPRAS.formulario.nit_empresa.value = "";
        DOM_COMPRAS.barra_superior.nombre_empresa.textContent = "MiCaja+";
    }
    DOM_COMPRAS.formulario.estado.textContent = mensaje;
}

export function cambiarSeccionCompras(seccion) {
    const secciones_validas = ["historial_compras", "nueva_compra", "detalle_compra"];
    if (!secciones_validas.includes(seccion) || ESTADO_COMPRAS.interfaz.guardando) return false;
    if (seccion !== "historial_compras" && !ESTADO_COMPRAS.interfaz.disponible) return false;

    const es_historial = seccion === "historial_compras";
    const es_nueva_compra = seccion === "nueva_compra";
    const es_detalle = seccion === "detalle_compra";

    DOM_COMPRAS.historial.contenedor.hidden = es_nueva_compra;
    DOM_COMPRAS.historial.encabezado.hidden = !es_historial;
    DOM_COMPRAS.filtros.contenedor.hidden = !es_historial;
    DOM_COMPRAS.historial.lista.hidden = es_detalle;
    DOM_COMPRAS.formulario.contenedor.hidden = !es_nueva_compra;
    DOM_COMPRAS.detalle.contenedor.hidden = !es_detalle;

    ESTADO_COMPRAS.interfaz.seccion_activa = seccion;
    window.scrollTo(0, 0);
    return true;
}

export function existeCompraSinGuardar() {
    const compra = ESTADO_COMPRAS.nueva_compra;
    const formulario = DOM_COMPRAS.formulario;
    return (
        ESTADO_COMPRAS.proveedor_seleccionado !== null ||
        DOM_COMPRAS.proveedores.buscador.value.trim() !== "" ||
        DOM_COMPRAS.proveedores.documento.value !== "" ||
        compra.elementos.length > 0 ||
        DOM_COMPRAS.items.lista.querySelector(".fila_item") !== null ||
        formulario.numero_factura.value.trim() !== "" ||
        formulario.fecha_emision.value !== compra.fecha_emision ||
        formulario.fecha_vencimiento.value !== compra.fecha_vencimiento ||
        formulario.pago_credito.checked ||
        formulario.metodo_pago.value !== "" ||
        formulario.soporte.files.length > 0 ||
        DOM_COMPRAS.retenciones.activar.checked
    );
}

export function mostrarNuevaCompra() {
    if (!ESTADO_COMPRAS.interfaz.disponible || ESTADO_COMPRAS.interfaz.cargando || ESTADO_COMPRAS.interfaz.guardando) return false;
    if (ESTADO_COMPRAS.interfaz.seccion_activa === "nueva_compra") return true;

    cerrarDetalleCompra(false);
    inicializarFormularioCompra();
    inicializarTotalesCompra();
    inicializarAsientoContable();

    if (cambiarSeccionCompras("nueva_compra")) {
        DOM_COMPRAS.proveedores.buscador.focus();
        return true;
    }
    return false;
}

export function mostrarHistorial() {
    if (ESTADO_COMPRAS.interfaz.guardando) return false;
    if (ESTADO_COMPRAS.interfaz.seccion_activa === "nueva_compra") return cancelarCompra();

    cerrarDetalleCompra(false);
    const resultado = cambiarSeccionCompras("historial_compras");
    if (resultado && ESTADO_COMPRAS.interfaz.disponible) {
        DOM_COMPRAS.navegacion.btn_nueva_compra.focus();
    }
    return resultado;
}

export function cancelarCompra() {
    if (ESTADO_COMPRAS.interfaz.guardando) {
        DOM_COMPRAS.formulario.estado.textContent = "Existe una operacion de registro en proceso.";
        return false;
    }
    if (ESTADO_COMPRAS.interfaz.seccion_activa !== "nueva_compra") return false;

    if (existeCompraSinGuardar()) {
        const confirmar = window.confirm("La compra contiene informacion sin guardar. ¿Deseas cancelar el registro?");
        if (!confirmar) return false;
    }

    inicializarFormularioCompra();
    inicializarTotalesCompra();
    inicializarAsientoContable();

    const resultado = cambiarSeccionCompras("historial_compras");
    if (resultado && ESTADO_COMPRAS.interfaz.disponible) {
        DOM_COMPRAS.navegacion.btn_nueva_compra.focus();
    }
    return resultado;
}

export function mostrarDetalleCompra() {
    if (!ESTADO_COMPRAS.interfaz.disponible || ESTADO_COMPRAS.interfaz.seccion_activa === "nueva_compra") return false;
    if (cambiarSeccionCompras("detalle_compra")) {
        DOM_COMPRAS.detalle.btn_cerrar.focus();
        return true;
    }
    return false;
}

export function cerrarDetalleCompra(volver_historial = true) {
    ESTADO_COMPRAS.control.peticion_detalle?.abort();
    ESTADO_COMPRAS.control.peticion_detalle = null;
    ESTADO_COMPRAS.compra_seleccionada = null;
    DOM_COMPRAS.detalle.contenido.replaceChildren();
    DOM_COMPRAS.detalle.contenedor.hidden = true;
    if (volver_historial) return mostrarHistorial();
    return true;
}