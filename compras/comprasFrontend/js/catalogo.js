"use strict";

import { API_COMPRAS } from "./config.js";
import { ESTADO_COMPRAS } from "./state.js";
import {
    solicitarAPI,
    recuperarSesionCompras,
    verificarAccesoCompras,
    verificarServidorCompras
} from "./api.js";
import { formatearMoneda } from "./utils.js";

const nombre_empresa = document.getElementById("nombre_empresa");
const busqueda_catalogo = document.getElementById("busqueda_catalogo");
const filtros_catalogo = document.querySelectorAll(".filtro_catalogo");
const lista_catalogo = document.getElementById("lista_catalogo");
const contador_catalogo = document.getElementById("contador_catalogo");
const catalogo_vacio = document.getElementById("catalogo_vacio");
const plantilla_tarjeta = document.getElementById("plantilla_tarjeta_catalogo");

let compras_catalogo = [];
let tipo_seleccionado = "todos";
let productos_servicios = new Map();

function normalizarTexto(texto) {
    return String(texto || "")
        .normalize("NFD")
        .replace(/[\u0300-\u036f]/g, "")
        .toLowerCase()
        .trim();
}

function formatearFecha(fecha) {
    if (!fecha) {
        return "—";
    }

    const partes = String(fecha).substring(0, 10).split("-");

    if (partes.length !== 3) {
        return fecha;
    }

    return `${partes[2]}/${partes[1]}/${partes[0]}`;
}

async function obtenerProductoServicio(codigo) {
    if (!codigo) {
        return null;
    }

    if (productos_servicios.has(codigo)) {
        return productos_servicios.get(codigo);
    }

    const respuesta = await solicitarAPI(
        `${API_COMPRAS.RUTAS.PRODUCTOS_SERVICIOS}/${encodeURIComponent(codigo)}`
    );

    const producto = respuesta.item;

    productos_servicios.set(codigo, producto);

    return producto;
}

async function obtenerDetalleCompra(id_compra) {
    const respuesta = await solicitarAPI(
        `${API_COMPRAS.RUTAS.FACTURAS}/${encodeURIComponent(id_compra)}`
    );

    const compra = respuesta.compra;

    if (
        String(compra.nit_empresa) !==
        String(ESTADO_COMPRAS.sesion.nit_empresa)
    ) {
        throw new Error("La compra no pertenece a la empresa activa.");
    }

    const elementos = Array.isArray(compra.elementos)
        ? compra.elementos
        : [];

    for (const elemento of elementos) {
        const producto = await obtenerProductoServicio(
            elemento.id_codigo_item
        );

        elemento.nombre_item = producto?.nombre_pro_ser
            || elemento.descripcion_compra
            || "Artículo sin nombre";

        elemento.tipo = normalizarTexto(producto?.tipo);
    }

    compra.elementos = elementos;

    return compra;
}

async function cargarComprasCatalogo() {
    const nit_empresa = ESTADO_COMPRAS.sesion.nit_empresa;

    compras_catalogo = [];
    productos_servicios.clear();

    const limite = 50;
    let desplazamiento = 0;

    while (true) {
        const respuesta = await solicitarAPI(
            API_COMPRAS.RUTAS.FACTURAS,
            {
                parametros: {
                    nit_empresa: nit_empresa,
                    limite: limite,
                    desplazamiento: desplazamiento
                }
            }
        );

        const compras = respuesta.compras;

        if (!Array.isArray(compras)) {
            throw new Error("La respuesta de compras no es válida.");
        }

        for (const compra of compras) {
            if (
                String(compra.nit_empresa) !== String(nit_empresa)
            ) {
                continue;
            }

            const detalle = await obtenerDetalleCompra(
                compra.id_compra
            );

            compras_catalogo.push(detalle);
        }

        if (compras.length < limite) {
            break;
        }

        desplazamiento += compras.length;
    }

    filtrarComprasCatalogo();
}

function crearTarjetaCatalogo(compra) {
    const tarjeta = plantilla_tarjeta.content.cloneNode(true);

    const enlace = tarjeta.querySelector(".tarjeta_catalogo");
    const proveedor = tarjeta.querySelector(".nombre_proveedor");
    const factura = tarjeta.querySelector(".numero_factura");
    const fecha = tarjeta.querySelector(".fecha_compra");
    const primer_item = tarjeta.querySelector(".nombre_primer_item");
    const total = tarjeta.querySelector(".total_compra");

    proveedor.textContent = compra.nombre_proveedor || "Sin proveedor";

    factura.textContent = compra.id_compra;

    fecha.textContent = formatearFecha(compra.fecha_emision);

    if (compra.fecha_emision) {
        fecha.dateTime = String(compra.fecha_emision).substring(0, 10);
    }

    primer_item.textContent =
        compra.elementos[0]?.nombre_item || "Sin artículos";

    total.textContent = formatearMoneda(compra.total_pagado);

    const parametros = new URLSearchParams({
        id_compra: compra.id_compra,
        origen: "catalogo"
    });

    enlace.href = `compras.html?${parametros}#detalle_compra`;

    enlace.dataset.id = compra.id_compra;

    return tarjeta;
}

function mostrarComprasCatalogo(compras) {
    lista_catalogo.replaceChildren();

    contador_catalogo.textContent = compras.length;

    if (compras.length === 0) {
        catalogo_vacio.hidden = false;
        catalogo_vacio.textContent = "No se encontraron compras.";
        return;
    }

    catalogo_vacio.hidden = true;

    const fragmento = document.createDocumentFragment();

    for (const compra of compras) {
        const tarjeta = crearTarjetaCatalogo(compra);

        fragmento.appendChild(tarjeta);
    }

    lista_catalogo.appendChild(fragmento);
}

function filtrarComprasCatalogo() {
    const busqueda = normalizarTexto(busqueda_catalogo.value);

    const compras_filtradas = compras_catalogo.filter(compra => {

        if (busqueda === "" && tipo_seleccionado === "todos") {
            return true;
        }

        return compra.elementos.some(elemento => {
            const nombre = normalizarTexto(elemento.nombre_item);

            const descripcion = normalizarTexto(
                elemento.descripcion_compra
            );

            const coincide_busqueda =
                nombre.includes(busqueda)
                || descripcion.includes(busqueda);

            const coincide_tipo =
                tipo_seleccionado === "todos"
                || elemento.tipo === tipo_seleccionado;

            return coincide_busqueda && coincide_tipo;
        });
    });

    mostrarComprasCatalogo(compras_filtradas);
}

function inicializarFiltrosCatalogo() {
    busqueda_catalogo.addEventListener("input", () => {
        filtrarComprasCatalogo();
    });

    filtros_catalogo.forEach(boton => {

        boton.addEventListener("click", () => {

            filtros_catalogo.forEach(filtro => {
                filtro.classList.remove("activo");
                filtro.setAttribute("aria-pressed", "false");
            });

            boton.classList.add("activo");

            boton.setAttribute("aria-pressed", "true");

            tipo_seleccionado = boton.dataset.tipo;

            filtrarComprasCatalogo();
        });
    });
}

function establecerEstadoFiltros(deshabilitado) {
    busqueda_catalogo.disabled = deshabilitado;

    filtros_catalogo.forEach(boton => {
        boton.disabled = deshabilitado;
    });
}

async function inicializarCatalogo() {
    try {
        establecerEstadoFiltros(true);

        catalogo_vacio.hidden = false;

        catalogo_vacio.textContent = "Recuperando sesión...";

        recuperarSesionCompras();

        catalogo_vacio.textContent = "Verificando acceso...";

        await verificarAccesoCompras();

        await verificarServidorCompras();

        nombre_empresa.textContent =
            ESTADO_COMPRAS.sesion.nombre_empresa;

        catalogo_vacio.textContent = "Cargando compras...";

        await cargarComprasCatalogo();

        inicializarFiltrosCatalogo();

        establecerEstadoFiltros(false);

    } catch (error) {
        console.error("Error al cargar el catálogo:", error);

        lista_catalogo.replaceChildren();

        contador_catalogo.textContent = "0";

        catalogo_vacio.hidden = false;

        catalogo_vacio.textContent =
            error.message || "No fue posible cargar las compras.";
    }
}

if (document.readyState === "loading") {
    document.addEventListener(
        "DOMContentLoaded",
        inicializarCatalogo,
        { once: true }
    );
} else {
    inicializarCatalogo();
}