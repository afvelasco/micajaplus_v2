(() => {
    "use strict";

    function resolverBaseApiIva() {
        const params = new URLSearchParams(window.location.search);
        const overrideQuery = (params.get("api_iva") || "").trim();
        const configurada = overrideQuery
            || (window.MI_CAJA_API_BASES && typeof window.MI_CAJA_API_BASES.iva === "string"
                ? window.MI_CAJA_API_BASES.iva.trim()
                : "");

        if (configurada) {
            const limpia = configurada.replace(/\/+$/, "");
            if (limpia.endsWith("/api/v1/iva")) return limpia.slice(0, -4);
            if (limpia.endsWith("/api/v1") || limpia.endsWith("/servicios/iva")) return limpia;
            return `${limpia}/api/v1`;
        }

        // Si se sirve por la entrada web de Empresas (puerto 8080 o mismo origen con /x)
        if (window.location.port === "8080") {
            return "/servicios/iva";
        }

        // Entorno local directo contra MS-07 (puerto 8007)
        const host = window.location.hostname || "127.0.0.1";
        return `http://${host}:8007/api/v1`;
    }

    const BASE_API_IVA = resolverBaseApiIva();

    const obtenerToken = () =>
        sessionStorage.getItem("token_agw") || sessionStorage.getItem("token") || "";

    const cabecerasAuth = () => {
        const token = obtenerToken();
        return token ? { Authorization: `Bearer ${encodeURIComponent(token)}` } : {};
    };

    const crearElemento = (etiqueta, clase, texto = "") => {
        const el = document.createElement(etiqueta);
        if (clase) el.className = clase;
        el.textContent = texto ?? "";
        return el;
    };

    const fechaHoyIso = () => {
        const ahora = new Date();
        const anio = ahora.getFullYear();
        const mes = String(ahora.getMonth() + 1).padStart(2, "0");
        const dia = String(ahora.getDate()).padStart(2, "0");
        return `${anio}-${mes}-${dia}`;
    };

    const formatearPorcentaje = (valor) => {
        const num = Number(valor);
        if (!Number.isFinite(num)) return "0%";
        return `${Number(num.toFixed(4))}%`;
    };

    const calcularFactorTexto = (valor) => {
        const num = Number(String(valor ?? "").replace(",", "."));
        if (!Number.isFinite(num) || num < 0 || num > 99.9999) {
            return "—";
        }
        return `× ${(num / 100).toFixed(4).replace(/0+$/, "").replace(/\.$/, "") || "0"}`;
    };

    function cargarContextoEmpresa() {
        const contextoEl = document.getElementById("iva-contexto-empresa");
        if (!contextoEl) return;

        const nitActivo = (
            sessionStorage.getItem("id_empresa_activa")
            || sessionStorage.getItem("empresa_activa_agw")
            || ""
        ).trim();

        // 1. Buscar coincidencia en el arreglo empresas_agw (guardado por el login de Usuarios)
        const empresasRaw = sessionStorage.getItem("empresas_agw");
        if (nitActivo && empresasRaw) {
            try {
                const lista = JSON.parse(empresasRaw);
                if (Array.isArray(lista)) {
                    const encontrada = lista.find((e) => String(e?.nit || "").trim() === nitActivo);
                    if (encontrada) {
                        const nombre = encontrada.nombre_comercial || encontrada.razon_social || "";
                        if (nombre) {
                            contextoEl.textContent = `Aplica a todas las empresas · Sesión en ${nombre} (NIT ${nitActivo})`;
                            return;
                        }
                    }
                }
            } catch { /* noop */ }
        }

        // 2. Respaldo por objeto directo si otro módulo lo guardó
        for (const clave of ["empresa_seleccionada", "empresa_activa", "empresa_agw"]) {
            const crudo = sessionStorage.getItem(clave);
            if (!crudo) continue;
            try {
                const emp = JSON.parse(crudo);
                const nombre = emp?.nombre_comercial || emp?.razon_social;
                if (nombre) {
                    const sufijoNit = emp?.nit ? ` (NIT ${emp.nit})` : "";
                    contextoEl.textContent = `Aplica a todas las empresas · Sesión en ${nombre}${sufijoNit}`;
                    return;
                }
            } catch { /* noop */ }
        }

        if (nitActivo) {
            contextoEl.textContent = `Aplica a todas las empresas · Empresa activa NIT ${nitActivo}`;
        }
    }

    document.addEventListener("DOMContentLoaded", () => {
        const listaIva = document.getElementById("lista-iva");
        const mensajeIva = document.getElementById("mensaje-iva");
        const descripcionPermisos = document.getElementById("descripcion-permisos-iva");
        const botonAbrir = document.getElementById("boton-abrir-crear-iva");
        const buscadorIva = document.getElementById("buscador-iva");
        const contenedorFiltros = document.getElementById("filtros-estado-iva");

        const resumenTotal = document.getElementById("resumen-total-iva");
        const resumenActivas = document.getElementById("resumen-activas-iva");
        const resumenVigentes = document.getElementById("resumen-vigentes-iva");
        const resumenInactivas = document.getElementById("resumen-inactivas-iva");

        const modalCrear = document.getElementById("modal-crear-iva");
        const formularioCrear = document.getElementById("formulario-crear-iva");
        const botonCancelarCrear = document.getElementById("boton-cancelar-iva");
        const botonGuardar = document.getElementById("boton-guardar-iva");
        const errorCrear = document.getElementById("error-crear-iva");

        const campoNombre = document.getElementById("iva-nombre");
        const campoPorcentaje = document.getElementById("iva-porcentaje");
        const valorFactor = document.getElementById("valor-factor-iva");
        const campoInicio = document.getElementById("iva-inicio");
        const campoFin = document.getElementById("iva-fin");
        const selectorAnterior = document.getElementById("iva-anterior");
        const contenedorCerrarAnterior = document.getElementById("contenedor-cerrar-anterior");
        const checkCerrarAnterior = document.getElementById("iva-cerrar-anterior");

        const modalEstado = document.getElementById("modal-estado-iva");
        const formularioEstado = document.getElementById("formulario-estado-iva");
        const textoConfirmarEstado = document.getElementById("texto-confirmar-estado");
        const contenedorCerrarVigenciaEstado = document.getElementById("contenedor-cerrar-vigencia-estado");
        const checkCerrarVigenciaHoy = document.getElementById("iva-cerrar-vigencia-hoy");
        const botonCancelarEstado = document.getElementById("boton-cancelar-estado");
        const botonConfirmarEstado = document.getElementById("boton-confirmar-estado");

        const modoVistaPrevia = new URLSearchParams(window.location.search).get("preview") === "1";

        let puedeAdministrar = false;
        let enviando = false;
        let filtroEstado = "TODOS";
        let terminoBusqueda = "";
        let catalogoCompleto = [];
        let cambioPendiente = null;

        let ivasVistaPrevia = [
            {
                id_iva: "IVA000001",
                nombre: "IVA General 19%",
                porcentaje: "19.0000",
                porcentaje_numerico: 19,
                factor_decimal: "0.190000",
                fecha_inicio_vigencia: "2026-01-01",
                fecha_fin_vigencia: null,
                estado: "ACTIVO",
                vigente_hoy: true,
                marca_tiempo: "2026-12-03 17:20:06",
                autorizado_por: "USR001 (CONTADOR)"
            },
            {
                id_iva: "IVA000002",
                nombre: "IVA Reducido 5%",
                porcentaje: "5.0000",
                porcentaje_numerico: 5,
                factor_decimal: "0.050000",
                fecha_inicio_vigencia: "2026-01-01",
                fecha_fin_vigencia: null,
                estado: "ACTIVO",
                vigente_hoy: true,
                marca_tiempo: "2026-12-03 17:20:06",
                autorizado_por: "USR001 (CONTADOR)"
            },
            {
                id_iva: "IVA000003",
                nombre: "IVA Exento 0%",
                porcentaje: "0.0000",
                porcentaje_numerico: 0,
                factor_decimal: "0.000000",
                fecha_inicio_vigencia: "2026-01-01",
                fecha_fin_vigencia: null,
                estado: "ACTIVO",
                vigente_hoy: true,
                marca_tiempo: "2026-12-03 17:20:06",
                autorizado_por: "USR001 (CONTADOR)"
            }
        ];

        cargarContextoEmpresa();
        if (campoInicio && !campoInicio.value) {
            campoInicio.value = fechaHoyIso();
        }

        function mostrarMensaje(texto, esError = false) {
            if (!mensajeIva) return;
            mensajeIva.hidden = !texto;
            mensajeIva.className = `mensaje-formulario${esError ? " error" : ""}`;
            mensajeIva.textContent = texto;
        }

        function actualizarVistaFactor() {
            if (!valorFactor || !campoPorcentaje) return;
            valorFactor.textContent = campoPorcentaje.value === ""
                ? "× 0"
                : calcularFactorTexto(campoPorcentaje.value);
        }

        function actualizarResumen(ivas) {
            const total = ivas.length;
            const activas = ivas.filter((i) => i.estado === "ACTIVO").length;
            const vigentes = ivas.filter((i) => Boolean(i.vigente_hoy)).length;
            const inactivas = total - activas;

            if (resumenTotal) resumenTotal.textContent = String(total);
            if (resumenActivas) resumenActivas.textContent = String(activas);
            if (resumenVigentes) resumenVigentes.textContent = String(vigentes);
            if (resumenInactivas) resumenInactivas.textContent = String(inactivas);
        }

        function poblarSelectorAnterior(ivas) {
            if (!selectorAnterior) return;
            selectorAnterior.replaceChildren();
            selectorAnterior.appendChild(
                crearElemento("option", "", "Ninguna — conservar todas las actuales activas")
            );
            selectorAnterior.firstChild.value = "";

            for (const item of ivas) {
                if (item.estado !== "ACTIVO") continue;
                const opcion = document.createElement("option");
                opcion.value = item.id_iva;
                opcion.textContent = `${item.id_iva} — ${item.nombre} (${formatearPorcentaje(item.porcentaje_numerico ?? item.porcentaje)})`;
                selectorAnterior.appendChild(opcion);
            }
            if (contenedorCerrarAnterior) contenedorCerrarAnterior.hidden = true;
            if (checkCerrarAnterior) checkCerrarAnterior.checked = false;
        }

        async function consultarIva(rutaRelativa, opciones = {}) {
            if (modoVistaPrevia) {
                if (opciones.method === "POST") {
                    const cuerpo = JSON.parse(opciones.body || "{}");
                    const num = Number(cuerpo.porcentaje);
                    const nuevoId = `IVA${String(ivasVistaPrevia.length + 1).padStart(6, "0")}`;
                    if (cuerpo.desactivar_anterior_id) {
                        ivasVistaPrevia = ivasVistaPrevia.map((it) =>
                            it.id_iva === cuerpo.desactivar_anterior_id
                                ? {
                                    ...it,
                                    estado: "INACTIVO",
                                    vigente_hoy: false,
                                    fecha_fin_vigencia: cuerpo.cerrar_vigencia_anterior && !it.fecha_fin_vigencia
                                        ? fechaHoyIso()
                                        : it.fecha_fin_vigencia
                                }
                                : it
                        );
                    }
                    ivasVistaPrevia = [{
                        id_iva: nuevoId,
                        nombre: cuerpo.nombre,
                        porcentaje: num.toFixed(4),
                        porcentaje_numerico: num,
                        factor_decimal: (num / 100).toFixed(6),
                        fecha_inicio_vigencia: cuerpo.fecha_inicio_vigencia,
                        fecha_fin_vigencia: cuerpo.fecha_fin_vigencia || null,
                        estado: "ACTIVO",
                        vigente_hoy: cuerpo.fecha_inicio_vigencia <= fechaHoyIso(),
                        marca_tiempo: `${fechaHoyIso()} 12:00:00`,
                        autorizado_por: "PREVIEW (CONTADOR)"
                    }, ...ivasVistaPrevia];
                    return { ok: true, puede_administrar: true, ivas: ivasVistaPrevia };
                }
                if (opciones.method === "PATCH") {
                    const idIva = rutaRelativa.match(/\/iva\/([^/]+)\/estado/)?.[1];
                    const cuerpo = JSON.parse(opciones.body || "{}");
                    ivasVistaPrevia = ivasVistaPrevia.map((item) => {
                        if (item.id_iva !== idIva) return item;
                        const fin = cuerpo.estado === "INACTIVO" && cuerpo.cerrar_vigencia_hoy && !item.fecha_fin_vigencia
                            ? fechaHoyIso()
                            : item.fecha_fin_vigencia;
                        return {
                            ...item,
                            estado: cuerpo.estado,
                            fecha_fin_vigencia: fin,
                            vigente_hoy: cuerpo.estado === "ACTIVO" && item.fecha_inicio_vigencia <= fechaHoyIso()
                        };
                    });
                    return { ok: true, puede_administrar: true, ivas: ivasVistaPrevia };
                }
                return { ok: true, puede_administrar: true, ivas: ivasVistaPrevia };
            }

            const metodo = (opciones.method || "GET").toUpperCase();
            const cabeceras = {
                ...cabecerasAuth(),
                ...(opciones.headers || {})
            };
            if (metodo !== "GET" && metodo !== "HEAD") {
                cabeceras["Content-Type"] = "application/json";
            }

            const respuesta = await fetch(`${BASE_API_IVA}${rutaRelativa}`, {
                cache: "no-store",
                credentials: "include",
                ...opciones,
                method: metodo,
                headers: cabeceras
            });

            let datos = null;
            try {
                datos = await respuesta.json();
            } catch {
                throw new Error(`El servidor de IVA devolvió una respuesta inválida (HTTP ${respuesta.status}).`);
            }

            if (respuesta.status === 401) {
                sessionStorage.removeItem("token");
                sessionStorage.removeItem("token_agw");
                throw new Error(datos?.error || "Tu sesión expiró. Inicia sesión nuevamente.");
            }

            if (!respuesta.ok || !datos?.ok) {
                throw new Error(datos?.error || `Error HTTP ${respuesta.status}`);
            }
            return datos;
        }

        function aplicarFiltrosYRenderizar() {
            const texto = terminoBusqueda.trim().toLowerCase();
            const filtradas = catalogoCompleto.filter((item) => {
                if (filtroEstado !== "TODOS" && item.estado !== filtroEstado) {
                    return false;
                }
                if (!texto) return true;
                return (
                    String(item.nombre || "").toLowerCase().includes(texto)
                    || String(item.id_iva || "").toLowerCase().includes(texto)
                    || String(item.porcentaje_numerico ?? item.porcentaje ?? "").includes(texto)
                );
            });

            renderizarLista(filtradas);
        }

        function renderizarLista(ivas) {
            listaIva.replaceChildren();

            if (ivas.length === 0) {
                const msg = catalogoCompleto.length === 0
                    ? "No hay tarifas de IVA registradas."
                    : "Ninguna tarifa coincide con los filtros seleccionados.";
                listaIva.appendChild(crearElemento("li", "fila-detalle", msg));
                return;
            }

            for (const item of ivas) {
                const activo = item.estado === "ACTIVO";
                const porcentajeTexto = formatearPorcentaje(item.porcentaje_numerico ?? item.porcentaje);
                const factorTexto = calcularFactorTexto(item.porcentaje_numerico ?? item.porcentaje);

                const fila = crearElemento("li", "fila-iva");

                const cabeceraFila = crearElemento("div", "encabezado-fila-iva");
                cabeceraFila.append(
                    crearElemento("strong", "", item.nombre),
                    crearElemento("span", "etiqueta-porcentaje", `${porcentajeTexto} (${factorTexto})`)
                );
                if (item.vigente_hoy) {
                    cabeceraFila.append(crearElemento("span", "etiqueta-vigente", "Vigente hoy"));
                }

                const textoVigencia = item.fecha_fin_vigencia
                    ? `${item.id_iva} · Vigente del ${item.fecha_inicio_vigencia} al ${item.fecha_fin_vigencia}`
                    : `${item.id_iva} · Vigente desde ${item.fecha_inicio_vigencia} (sin fecha fin)`;
                const detalleVigencia = crearElemento("small", "detalle-vigencia", textoVigencia);

                const textoAuditoria = `Registrado por ${item.autorizado_por || "sistema"}`
                    + (item.marca_tiempo ? ` · ${item.marca_tiempo}` : "");
                const detalleAuditoria = crearElemento("small", "detalle-auditoria", textoAuditoria);

                const insigniaEstado = crearElemento(
                    "span",
                    `estado-iva ${activo ? "activo" : "inactivo"}`,
                    activo ? "ACTIVO" : "INACTIVO"
                );

                const interruptor = crearElemento("button", `interruptor-iva ${activo ? "activo" : "inactivo"}`);
                interruptor.type = "button";
                interruptor.setAttribute("role", "switch");
                interruptor.setAttribute("aria-checked", String(activo));
                interruptor.setAttribute("aria-label", `${activo ? "Desactivar" : "Activar"} ${item.nombre}`);
                interruptor.disabled = !puedeAdministrar;
                if (!puedeAdministrar) {
                    interruptor.title = "Solo el rol CONTADOR puede cambiar el estado de las tarifas";
                }
                interruptor.append(crearElemento("span"));

                interruptor.addEventListener("click", () => {
                    solicitarCambioEstado(item, activo ? "INACTIVO" : "ACTIVO");
                });

                fila.append(cabeceraFila, detalleVigencia, detalleAuditoria, insigniaEstado, interruptor);
                listaIva.append(fila);
            }
        }

        function solicitarCambioEstado(item, nuevoEstado) {
            if (!puedeAdministrar) return;
            cambioPendiente = { item, nuevoEstado };

            const accion = nuevoEstado === "INACTIVO" ? "desactivar" : "reactivar";
            if (textoConfirmarEstado) {
                textoConfirmarEstado.textContent =
                    `¿Deseas ${accion} la tarifa "${item.nombre}" (${item.id_iva})? `
                    + "El porcentaje y el historial contable permanecerán intactos.";
            }

            const puedeCerrarVigencia = nuevoEstado === "INACTIVO" && !item.fecha_fin_vigencia;
            if (contenedorCerrarVigenciaEstado) {
                contenedorCerrarVigenciaEstado.hidden = !puedeCerrarVigencia;
            }
            if (checkCerrarVigenciaHoy) {
                checkCerrarVigenciaHoy.checked = false;
            }

            modalEstado?.showModal();
        }

        async function cargarIvas(conservarMensaje = false) {
            if (!conservarMensaje) mostrarMensaje("");
            listaIva.replaceChildren(crearElemento("li", "fila-detalle", "Cargando tarifas de IVA..."));

            try {
                const datos = await consultarIva("/iva", { method: "GET" });
                puedeAdministrar = Boolean(datos.puede_administrar);
                catalogoCompleto = Array.isArray(datos.ivas) ? datos.ivas : [];

                if (botonAbrir) botonAbrir.hidden = !puedeAdministrar;
                if (descripcionPermisos) {
                    descripcionPermisos.textContent = puedeAdministrar
                        ? "Historial inmutable · Puedes crear nuevas tarifas y cambiar su estado"
                        : "Modo solo lectura · Únicamente el rol CONTADOR puede administrar tarifas de IVA";
                }

                actualizarResumen(catalogoCompleto);
                poblarSelectorAnterior(catalogoCompleto);
                aplicarFiltrosYRenderizar();
            } catch (error) {
                console.error("Error al cargar IVA:", error);
                catalogoCompleto = [];
                actualizarResumen([]);
                listaIva.replaceChildren(
                    crearElemento("li", "fila-detalle", "No se pudieron obtener las tarifas desde el servidor.")
                );
                mostrarMensaje(error.message || "No fue posible cargar las tarifas de IVA.", true);
            }
        }

        function validarFormularioCrear() {
            const nombre = (campoNombre?.value || "").trim();
            const porcentajeRaw = (campoPorcentaje?.value || "").trim().replace(",", ".");
            const inicio = (campoInicio?.value || "").trim();
            const fin = (campoFin?.value || "").trim();

            if (nombre.length < 2 || nombre.length > 50) {
                return "El nombre debe tener entre 2 y 50 caracteres.";
            }

            const porcentajeNum = Number(porcentajeRaw);
            if (porcentajeRaw === "" || !Number.isFinite(porcentajeNum) || porcentajeNum < 0 || porcentajeNum > 99.9999) {
                return "El porcentaje debe ser un número entre 0 y 99.9999.";
            }

            if (!/^\d{4}-\d{2}-\d{2}$/.test(inicio)) {
                return "Debes ingresar una fecha de inicio de vigencia válida.";
            }

            if (fin && !/^\d{4}-\d{2}-\d{2}$/.test(fin)) {
                return "La fecha de fin de vigencia no es válida.";
            }

            if (fin && fin < inicio) {
                return "La fecha de fin de vigencia no puede ser anterior a la fecha de inicio.";
            }

            return "";
        }

        contenedorFiltros?.addEventListener("click", (evento) => {
            const boton = evento.target.closest(".boton-filtro");
            if (!boton) return;
            filtroEstado = boton.dataset.estado || "TODOS";

            contenedorFiltros.querySelectorAll(".boton-filtro").forEach((b) => {
                const activo = b === boton;
                b.classList.toggle("activo", activo);
                b.setAttribute("aria-pressed", String(activo));
            });

            aplicarFiltrosYRenderizar();
        });

        buscadorIva?.addEventListener("input", () => {
            terminoBusqueda = buscadorIva.value || "";
            aplicarFiltrosYRenderizar();
        });

        campoPorcentaje?.addEventListener("input", actualizarVistaFactor);

        selectorAnterior?.addEventListener("change", () => {
            const hayAnterior = Boolean(selectorAnterior.value);
            if (contenedorCerrarAnterior) contenedorCerrarAnterior.hidden = !hayAnterior;
            if (!hayAnterior && checkCerrarAnterior) checkCerrarAnterior.checked = false;
        });

        botonAbrir?.addEventListener("click", () => {
            if (errorCrear) errorCrear.hidden = true;
            if (campoInicio && !campoInicio.value) campoInicio.value = fechaHoyIso();
            actualizarVistaFactor();
            modalCrear?.showModal();
            campoNombre?.focus();
        });

        botonCancelarCrear?.addEventListener("click", () => modalCrear?.close());
        botonCancelarEstado?.addEventListener("click", () => {
            cambioPendiente = null;
            modalEstado?.close();
        });

        formularioCrear?.addEventListener("submit", async (evento) => {
            evento.preventDefault();
            if (enviando || !puedeAdministrar) return;

            const errorValidacion = validarFormularioCrear();
            if (errorValidacion) {
                if (errorCrear) {
                    errorCrear.textContent = errorValidacion;
                    errorCrear.hidden = false;
                }
                return;
            }

            if (errorCrear) errorCrear.hidden = true;
            enviando = true;
            if (botonGuardar) botonGuardar.disabled = true;

            try {
                const cuerpo = {
                    nombre: (campoNombre?.value || "").trim(),
                    porcentaje: (campoPorcentaje?.value || "").trim().replace(",", "."),
                    fecha_inicio_vigencia: (campoInicio?.value || "").trim(),
                    fecha_fin_vigencia: (campoFin?.value || "").trim() || null,
                    estado: "ACTIVO"
                };

                const anteriorId = (selectorAnterior?.value || "").trim();
                if (anteriorId) {
                    cuerpo.desactivar_anterior_id = anteriorId;
                    cuerpo.cerrar_vigencia_anterior = Boolean(checkCerrarAnterior?.checked);
                }

                await consultarIva("/iva", {
                    method: "POST",
                    body: JSON.stringify(cuerpo)
                });

                formularioCrear.reset();
                if (campoInicio) campoInicio.value = fechaHoyIso();
                actualizarVistaFactor();
                modalCrear?.close();
                mostrarMensaje("Tarifa de IVA creada correctamente en el catálogo global.");
                await cargarIvas(true);
            } catch (error) {
                console.error("Error al crear IVA:", error);
                if (errorCrear) {
                    errorCrear.textContent = error.message || "No fue posible crear la tarifa de IVA.";
                    errorCrear.hidden = false;
                }
            } finally {
                enviando = false;
                if (botonGuardar) botonGuardar.disabled = false;
            }
        });

        formularioEstado?.addEventListener("submit", async (evento) => {
            evento.preventDefault();
            if (!cambioPendiente || !puedeAdministrar || enviando) return;

            const { item, nuevoEstado } = cambioPendiente;
            const cerrarVigenciaHoy = Boolean(
                nuevoEstado === "INACTIVO"
                && !item.fecha_fin_vigencia
                && checkCerrarVigenciaHoy?.checked
            );

            enviando = true;
            if (botonConfirmarEstado) botonConfirmarEstado.disabled = true;

            try {
                await consultarIva(`/iva/${encodeURIComponent(item.id_iva)}/estado`, {
                    method: "PATCH",
                    body: JSON.stringify({
                        estado: nuevoEstado,
                        cerrar_vigencia_hoy: cerrarVigenciaHoy
                    })
                });
                modalEstado?.close();
                cambioPendiente = null;
                mostrarMensaje(`Tarifa ${item.id_iva} actualizada a ${nuevoEstado}.`);
                await cargarIvas(true);
            } catch (error) {
                console.error("Error al cambiar estado de IVA:", error);
                modalEstado?.close();
                mostrarMensaje(error.message || "No fue posible actualizar el estado de la tarifa.", true);
            } finally {
                enviando = false;
                if (botonConfirmarEstado) botonConfirmarEstado.disabled = false;
            }
        });

        cargarIvas();
    });
})();
