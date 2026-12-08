(function () {
    "use strict";

    const api = window.ComprasDatosAPI;
    if (!api) return;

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
        if (!fecha) return "—";
        const partes = String(fecha).substring(0, 10).split("-");
        if (partes.length !== 3) return fecha;
        return `${partes[2]}/${partes[1]}/${partes[0]}`;
    }

    async function obtenerProductoServicio(codigo) {
        if (!codigo) return null;
        if (productos_servicios.has(codigo)) {
            return productos_servicios.get(codigo);
        }
        try {
            const respuesta = await api.peticion(`/productos-servicios/${encodeURIComponent(codigo)}`);
            const producto = respuesta.item;
            productos_servicios.set(codigo, producto);
            return producto;
        } catch (e) {
            return null;
        }
    }

    async function obtenerDetalleCompra(id_compra) {
        const respuesta = await api.peticion(`/facturas/${encodeURIComponent(id_compra)}`);
        const compra = respuesta.compra;
        const nit_empresa = api.obtenerNitEmpresaActiva();

        if (nit_empresa && String(compra.nit_empresa) !== String(nit_empresa)) {
            throw new Error("La compra no pertenece a la empresa activa.");
        }

        const elementos = Array.isArray(compra.elementos) ? compra.elementos : [];
        for (const elemento of elementos) {
            if (!elemento.nombre_item || !elemento.tipo) {
                const producto = await obtenerProductoServicio(elemento.id_codigo_item);
                elemento.nombre_item = producto?.nombre_pro_ser || elemento.descripcion_compra || "Artículo sin nombre";
                elemento.tipo = normalizarTexto(producto?.tipo || elemento.tipo);
            } else {
                elemento.tipo = normalizarTexto(elemento.tipo);
            }
        }
        compra.elementos = elementos;
        return compra;
    }

    async function cargarComprasCatalogo() {
        const nit_empresa = api.obtenerNitEmpresaActiva();
        compras_catalogo = [];
        productos_servicios.clear();

        const limite = 50;
        let desplazamiento = 0;

        while (true) {
            const respuesta = await api.peticion("/facturas", {
                parametros: {
                    nit_empresa: nit_empresa,
                    limite: limite,
                    desplazamiento: desplazamiento
                }
            });

            const compras = respuesta.compras;
            if (!Array.isArray(compras)) {
                throw new Error("La respuesta de compras no es válida.");
            }

            for (const compra of compras) {
                if (nit_empresa && String(compra.nit_empresa) !== String(nit_empresa)) {
                    continue;
                }
                const detalle = await obtenerDetalleCompra(compra.id_compra);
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
        if (!plantilla_tarjeta) return document.createElement("div");
        const tarjeta = plantilla_tarjeta.content.cloneNode(true);

        const enlace = tarjeta.querySelector(".tarjeta_catalogo");
        const proveedor = tarjeta.querySelector(".nombre_proveedor");
        const factura = tarjeta.querySelector(".numero_factura");
        const fecha = tarjeta.querySelector(".fecha_compra");
        const primer_item = tarjeta.querySelector(".nombre_primer_item");
        const total = tarjeta.querySelector(".total_compra");

        if (proveedor) proveedor.textContent = compra.nombre_proveedor || "Sin proveedor";
        if (factura) factura.textContent = compra.id_compra;
        if (fecha) {
            fecha.textContent = formatearFecha(compra.fecha_emision);
            if (compra.fecha_emision) {
                fecha.dateTime = String(compra.fecha_emision).substring(0, 10);
            }
        }
        if (primer_item) {
            primer_item.textContent = compra.elementos[0]?.nombre_item || "Sin artículos";
        }
        if (total) {
            total.textContent = api.formatearCOP(compra.total_pagado);
        }

        if (enlace) {
            const parametros = new URLSearchParams({
                id_compra: compra.id_compra,
                origen: "catalogo"
            });
            enlace.href = `compras.html?${parametros}#detalle_compra`;
            enlace.dataset.id = compra.id_compra;
        }

        return tarjeta;
    }

    function mostrarComprasCatalogo(compras) {
        if (!lista_catalogo) return;
        lista_catalogo.replaceChildren();

        if (contador_catalogo) {
            contador_catalogo.textContent = compras.length;
        }

        if (compras.length === 0) {
            if (catalogo_vacio) {
                catalogo_vacio.hidden = false;
                catalogo_vacio.textContent = "No se encontraron compras.";
            }
            return;
        }

        if (catalogo_vacio) {
            catalogo_vacio.hidden = true;
        }

        const fragmento = document.createDocumentFragment();
        for (const compra of compras) {
            const tarjeta = crearTarjetaCatalogo(compra);
            fragmento.appendChild(tarjeta);
        }
        lista_catalogo.appendChild(fragmento);
    }

    function filtrarComprasCatalogo() {
        const busqueda = normalizarTexto(busqueda_catalogo ? busqueda_catalogo.value : "");

        const compras_filtradas = compras_catalogo.filter(compra => {
            if (busqueda === "" && tipo_seleccionado === "todos") {
                return true;
            }

            return compra.elementos.some(elemento => {
                const nombre = normalizarTexto(elemento.nombre_item);
                const descripcion = normalizarTexto(elemento.descripcion_compra);

                const coincide_busqueda =
                    busqueda === "" ||
                    nombre.includes(busqueda) ||
                    descripcion.includes(busqueda) ||
                    normalizarTexto(compra.nombre_proveedor).includes(busqueda) ||
                    normalizarTexto(compra.id_compra).includes(busqueda);

                const tipoElem = normalizarTexto(elemento.tipo);
                const coincide_tipo =
                    tipo_seleccionado === "todos" ||
                    tipoElem === tipo_seleccionado;

                return coincide_busqueda && coincide_tipo;
            });
        });

        mostrarComprasCatalogo(compras_filtradas);
    }

    function inicializarFiltrosCatalogo() {
        if (busqueda_catalogo) {
            busqueda_catalogo.addEventListener("input", () => {
                filtrarComprasCatalogo();
            });
        }

        filtros_catalogo.forEach(boton => {
            boton.addEventListener("click", () => {
                filtros_catalogo.forEach(filtro => {
                    filtro.classList.remove("activo");
                    filtro.setAttribute("aria-pressed", "false");
                });

                boton.classList.add("activo");
                boton.setAttribute("aria-pressed", "true");

                tipo_seleccionado = normalizarTexto(boton.dataset.tipo || "todos");
                filtrarComprasCatalogo();
            });
        });
    }

    function establecerEstadoFiltros(deshabilitado) {
        if (busqueda_catalogo) busqueda_catalogo.disabled = deshabilitado;
        filtros_catalogo.forEach(boton => {
            boton.disabled = deshabilitado;
        });
    }

    async function inicializarCatalogo() {
        try {
            establecerEstadoFiltros(true);

            if (catalogo_vacio) {
                catalogo_vacio.hidden = false;
                catalogo_vacio.textContent = "Verificando sesión...";
            }

            const sesionOk = await api.verificarSesion();
            if (!sesionOk) {
                throw new Error("No hay una sesión activa o el token ha expirado.");
            }

            const nit = api.obtenerNitEmpresaActiva();
            if (!nit) {
                throw new Error("No hay una empresa seleccionada.");
            }

            if (catalogo_vacio) {
                catalogo_vacio.textContent = "Cargando compras del catálogo...";
            }

            await cargarComprasCatalogo();

            inicializarFiltrosCatalogo();
            establecerEstadoFiltros(false);

        } catch (error) {
            console.error("Error al cargar el catálogo:", error);
            if (lista_catalogo) lista_catalogo.replaceChildren();
            if (contador_catalogo) contador_catalogo.textContent = "0";
            if (catalogo_vacio) {
                catalogo_vacio.hidden = false;
                catalogo_vacio.textContent = error.message || "No fue posible cargar las compras.";
            }
        }
    }

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", inicializarCatalogo, { once: true });
    } else {
        inicializarCatalogo();
    }
})();
