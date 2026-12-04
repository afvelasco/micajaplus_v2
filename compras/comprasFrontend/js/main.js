
"use strict";

import { ESTADO_COMPRAS } from "./state.js";
import { DOM_COMPRAS, validarReferenciasDOM } from "./dom.js";
import { recuperarSesionCompras, verificarAccesoCompras, verificarServidorCompras } from "./api.js";
import {
    prepararInterfazInicial,
    establecerDisponibilidadModulo,
    establecerEstadoCarga,
    mostrarEmpresaActiva,
    inicializarFiltrosCompras,
    inicializarFormularioCompra,
    inicializarTotalesCompra,
    inicializarAsientoContable,
    manejarErrorInicializacion,
    mostrarNuevaCompra,
    mostrarHistorial,
    cancelarCompra,
    cerrarDetalleCompra
} from "./ui.js";

async function inicializarModuloCompras() {
    console.info("MiCaja+ | Inicializando modulo de compras.");

    if (ESTADO_COMPRAS.interfaz.cargando || ESTADO_COMPRAS.interfaz.disponible) {
        return false;
    }

    if (!validarReferenciasDOM()) {
        console.error("MiCaja+ | Error en la estructura del HTML.");
        if (DOM_COMPRAS.historial.estado) {
            DOM_COMPRAS.historial.estado.textContent = "Error en la estructura del modulo.";
        }
        if (DOM_COMPRAS.formulario.contenedor) {
            DOM_COMPRAS.formulario.contenedor.hidden = true;
        }
        if (DOM_COMPRAS.formulario.btn_registrar) {
            DOM_COMPRAS.formulario.btn_registrar.disabled = true;
        }
        DOM_COMPRAS.navegacion.btn_nueva_compra?.setAttribute("aria-disabled", "true");
        return false;
    }

    try {
        prepararInterfazInicial();
        establecerDisponibilidadModulo(false);
        establecerEstadoCarga(true, "Recuperando sesion del usuario...");
        recuperarSesionCompras();

        establecerEstadoCarga(true, "Verificando permisos de acceso...");
        await verificarAccesoCompras();

        establecerEstadoCarga(true, "Verificando servidor de compras...");
        await verificarServidorCompras();
        console.info("MiCaja+ | Servidor de compras disponible.");

        mostrarEmpresaActiva();
        inicializarFiltrosCompras();
        inicializarFormularioCompra();
        inicializarTotalesCompra();
        inicializarAsientoContable();

        establecerDisponibilidadModulo(true);
        establecerEstadoCarga(false, "Modulo preparado. Historial pendiente de cargar.");
        return true;
    } catch (error) {
        manejarErrorInicializacion(error);
        return false;
    }
}

function inicializarEventosNavegacion() {
    DOM_COMPRAS.navegacion.btn_nueva_compra?.addEventListener("click", evento => {
        evento.preventDefault();
        mostrarNuevaCompra();
    });

    DOM_COMPRAS.navegacion.btn_volver_historial?.addEventListener("click", evento => {
        evento.preventDefault();
        mostrarHistorial();
    });

    DOM_COMPRAS.navegacion.btn_cancelar_compra?.addEventListener("click", evento => {
        evento.preventDefault();
        cancelarCompra();
    });

    DOM_COMPRAS.detalle.btn_cerrar?.addEventListener("click", evento => {
        evento.preventDefault();
        cerrarDetalleCompra();
    });

    DOM_COMPRAS.formulario.formulario?.addEventListener("submit", evento => {
        evento.preventDefault();
    });
}

async function ejecutarModuloCompras() {
    const inicializado = await inicializarModuloCompras();
    if (inicializado) {
        inicializarEventosNavegacion();
    } else {
        DOM_COMPRAS.navegacion.btn_nueva_compra?.addEventListener("click", evento => evento.preventDefault());
        DOM_COMPRAS.formulario.formulario?.addEventListener("submit", evento => evento.preventDefault());
    }
}

if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", ejecutarModuloCompras, { once: true });
} else {
    ejecutarModuloCompras();
}