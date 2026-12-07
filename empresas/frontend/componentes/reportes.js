(() => {
    "use strict";

    const ENTRADA_API = (window.MI_CAJA_API_BASES && window.MI_CAJA_API_BASES.entrada) || "/x";

    const FILTROS_POR_REPORTE = {
        "ventas": ["tercero", "producto", "estado", "numero_documento"],
        "compras": ["tercero", "producto", "estado", "numero_documento"],
        "ingresos-egresos": ["tipo_operacion", "numero_documento"],
        "cartera": ["tercero", "numero_documento"],
        "inventarios": ["producto"],
        "cuentas-por-pagar": ["tercero", "numero_documento"],
        "estado-situacion-financiera": [],
        "estado-resultados": []
    };

    const obtenerToken = () =>
        sessionStorage.getItem("token_agw") || sessionStorage.getItem("token") || "";

    function obtenerEmpresaActiva() {
        for (const clave of ["empresa_seleccionada", "empresa_activa", "empresa_agw"]) {
            const crudo = sessionStorage.getItem(clave);
            if (!crudo) continue;
            try {
                const emp = JSON.parse(crudo);
                if (emp?.nit) return emp;
            } catch { /* noop */ }
        }
        const nit = (window.MiCajaApi && window.MiCajaApi.getActiveNit())
            || sessionStorage.getItem("id_empresa_activa")
            || sessionStorage.getItem("empresa_activa_agw")
            || sessionStorage.getItem("nit_empresa")
            || "";
        return {
            nit,
            nombre_comercial: "Empresa seleccionada",
            razon_social: ""
        };
    }

    const crearElemento = (tag, clase = "", texto = "") => {
        const el = document.createElement(tag);
        if (clase) el.className = clase;
        el.textContent = texto ?? "";
        return el;
    };

    const formatearEtiqueta = (clave) =>
        clave.replace(/_/g, " ").replace(/\b\w/g, (l) => l.toUpperCase());

    const formatearValor = (valor) => {
        if (valor === null || valor === undefined || valor === "") return "—";
        if (typeof valor === "number") {
            return valor.toLocaleString("es-CO", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
        }
        return String(valor);
    };

    document.addEventListener("DOMContentLoaded", () => {
        const nombreEmpresaEl = document.getElementById("reporte-nombre-empresa");
        const nitEmpresaEl = document.getElementById("reporte-nit-empresa");
        const btnDescargarPdf = document.getElementById("btn-descargar-pdf");
        const formFiltros = document.getElementById("form-filtros-reporte");
        const selectReporte = document.getElementById("filtro-reporte");
        const btnLimpiar = document.getElementById("btn-limpiar-filtros");
        const btnConsultar = document.getElementById("btn-consultar-reporte");
        const mensajeEl = document.getElementById("mensaje-reporte");
        const resumenEl = document.getElementById("resumen-reporte");
        const tituloResultado = document.getElementById("titulo-resultado");
        const subtituloResultado = document.getElementById("subtitulo-resultado");
        const contadorEl = document.getElementById("contador-registros");
        const tablaCabecera = document.getElementById("tabla-cabecera");
        const tablaCuerpo = document.getElementById("tabla-cuerpo");

        const empresa = obtenerEmpresaActiva();
        let ultimoReporte = null;
        let ultimaQuery = "";

        if (nombreEmpresaEl) {
            nombreEmpresaEl.textContent = empresa.nombre_comercial || empresa.razon_social || "Empresa seleccionada";
        }
        if (nitEmpresaEl) {
            nitEmpresaEl.textContent = empresa.nit ? `NIT ${empresa.nit}` : "NIT pendiente de selección";
        }

        function mostrarMensaje(texto, esError = false) {
            mensajeEl.hidden = !texto;
            mensajeEl.className = `mensaje-formulario${esError ? " error" : ""}`;
            mensajeEl.textContent = texto;
        }

        function actualizarFiltrosVisibles() {
            const activos = new Set(FILTROS_POR_REPORTE[selectReporte.value] || []);
            document.querySelectorAll("[data-filtro]").forEach((campo) => {
                const visible = activos.has(campo.dataset.filtro);
                campo.hidden = !visible;
                if (!visible) {
                    const input = campo.querySelector("input, select");
                    if (input) input.value = "";
                }
            });
        }

        function construirQuery(incluirPdf = false) {
            const params = new URLSearchParams();
            const campos = new FormData(formFiltros);
            for (const [clave, valor] of campos.entries()) {
                if (clave === "reporte") continue;
                const limpio = String(valor || "").trim();
                if (limpio) params.set(clave, limpio);
            }
            if (incluirPdf) params.set("formato", "pdf");
            return params.toString();
        }

        function cabecerasPeticion() {
            const headers = {};
            const token = obtenerToken();
            if (token) headers.Authorization = `Bearer ${encodeURIComponent(token)}`;
            if (empresa.nit) headers["X-Company-NIT"] = empresa.nit;
            return headers;
        }

        function renderizarResumen(resumen) {
            resumenEl.replaceChildren();
            const entradas = Object.entries(resumen || {});
            if (entradas.length === 0) {
                resumenEl.hidden = true;
                return;
            }
            for (const [clave, valor] of entradas) {
                const tarjeta = crearElemento("article", "tarjeta-indicador");
                tarjeta.append(
                    crearElemento("span", "titulo-indicador", formatearEtiqueta(clave)),
                    crearElemento("strong", "valor-indicador", formatearValor(valor))
                );
                resumenEl.append(tarjeta);
            }
            resumenEl.hidden = false;
        }

        function renderizarTabla(registros) {
            tablaCabecera.replaceChildren();
            tablaCuerpo.replaceChildren();

            if (!Array.isArray(registros) || registros.length === 0) {
                const fila = crearElemento("tr");
                fila.append(crearElemento("td", "celda-vacia", "No se encontraron registros para los filtros aplicados."));
                tablaCuerpo.append(fila);
                return;
            }

            const columnas = Object.keys(registros[0]);
            const filaHead = crearElemento("tr");
            for (const col of columnas) {
                filaHead.append(crearElemento("th", "", formatearEtiqueta(col)));
            }
            tablaCabecera.append(filaHead);

            for (const reg of registros) {
                const fila = crearElemento("tr");
                for (const col of columnas) {
                    const val = reg[col];
                    const esNumero = typeof val === "number";
                    fila.append(crearElemento("td", esNumero ? "numero" : "", formatearValor(val)));
                }
                tablaCuerpo.append(fila);
            }
        }

        async function consultarReporte(evento) {
            evento.preventDefault();
            mostrarMensaje("");

            const slug = selectReporte.value;
            const query = construirQuery(false);
            const url = `${ENTRADA_API}/r0/${encodeURIComponent(slug)}${query ? `?${query}` : ""}`;

            btnConsultar.disabled = true;
            btnDescargarPdf.disabled = true;
            tablaCuerpo.replaceChildren();
            const filaCarga = crearElemento("tr");
            filaCarga.append(crearElemento("td", "celda-vacia", "Consultando información..."));
            tablaCuerpo.append(filaCarga);

            try {
                const respuesta = await fetch(url, {
                    method: "GET",
                    cache: "no-store",
                    headers: cabecerasPeticion()
                });
                const datos = await respuesta.json();
                if (!respuesta.ok || !datos.ok) {
                    throw new Error(datos.error || `Error HTTP ${respuesta.status}`);
                }

                if (datos.empresa) {
                    nombreEmpresaEl.textContent = datos.empresa.razon_social || datos.empresa.nombre_comercial;
                    nitEmpresaEl.textContent = `NIT ${datos.empresa.nit}-${datos.empresa.digito_verificacion}`;
                }

                tituloResultado.textContent = datos.titulo || "Resultados";
                subtituloResultado.textContent = `Período: ${datos.filtros?.fecha_inicio || "Inicio"} a ${datos.filtros?.fecha_fin || "Hoy"}`;

                const registros = datos.registros || [];
                contadorEl.textContent = `${registros.length} ${registros.length === 1 ? "registro" : "registros"}`;
                contadorEl.hidden = false;

                renderizarResumen(datos.resumen);
                renderizarTabla(registros);

                ultimoReporte = slug;
                ultimaQuery = construirQuery(true);
                btnDescargarPdf.disabled = false;
            } catch (error) {
                resumenEl.hidden = true;
                contadorEl.hidden = true;
                tablaCabecera.replaceChildren();
                tablaCuerpo.replaceChildren();
                mostrarMensaje(error.message || "No fue posible generar el reporte.", true);
            } finally {
                btnConsultar.disabled = false;
            }
        }

        async function descargarPdf() {
            if (!ultimoReporte) return;
            mostrarMensaje("");
            btnDescargarPdf.disabled = true;

            try {
                const url = `${ENTRADA_API}/r0/${encodeURIComponent(ultimoReporte)}?${ultimaQuery}`;
                const respuesta = await fetch(url, {
                    method: "GET",
                    cache: "no-store",
                    headers: cabecerasPeticion()
                });

                if (!respuesta.ok) {
                    const err = await respuesta.json().catch(() => ({}));
                    throw new Error(err.error || `No se pudo generar el PDF (HTTP ${respuesta.status}).`);
                }

                const blob = await respuesta.blob();
                const enlace = document.createElement("a");
                enlace.href = URL.createObjectURL(blob);
                enlace.download = `${ultimoReporte}_${empresa.nit || "empresa"}.pdf`;
                enlace.click();
                URL.revokeObjectURL(enlace.href);
            } catch (error) {
                mostrarMensaje(error.message || "Error al descargar el PDF.", true);
            } finally {
                btnDescargarPdf.disabled = false;
            }
        }

        selectReporte.addEventListener("change", actualizarFiltrosVisibles);
        formFiltros.addEventListener("submit", consultarReporte);
        btnDescargarPdf.addEventListener("click", descargarPdf);
        btnLimpiar.addEventListener("click", () => {
            const actual = selectReporte.value;
            formFiltros.reset();
            selectReporte.value = actual;
            actualizarFiltrosVisibles();
            mostrarMensaje("");
        });

        actualizarFiltrosVisibles();
    });
})();