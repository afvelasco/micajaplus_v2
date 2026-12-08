(function () {
    "use strict";

    const api = window.ComprasDatosAPI;
    if (!api) return;

    const seccionFiltros = document.getElementById("filtros_busqueda");
    const seccionEncabezado = document.getElementById("agg_compras");
    const seccionHistorial = document.getElementById("historial_compras");
    const seccionDetalle = document.getElementById("detalle_compra");
    const seccionNueva = document.getElementById("nueva_compra");

    const listaComprasEl = document.getElementById("lista_compras");
    const plantillaCompra = document.getElementById("plantilla_compra");
    const contadorTextoEl = document.querySelector("#agg_compras .info_historial p");
    const btnNuevaCompra = document.querySelector('#agg_compras a[href="#nueva_compra"]');
    const btnVolverDetalle = seccionDetalle?.querySelector("#volver_historial_compra");
    const btnVolverNueva = seccionNueva?.querySelector("#volver_historial_nueva, #volver_historial_compra");
    const btnVolverHeader = document.querySelector("#barra-superior .volver_historial, #barra_superior .volver_historial");

    const busquedaEl = document.getElementById("busqueda");
    const tipoFiltroEl = document.getElementById("tipo_filtro");
    const estadoFiltroEl = document.getElementById("estado_filtro");
    const ciudadFiltroEl = document.getElementById("ciudad");
    const datalistCiudades = document.getElementById("lista-ciudades");

    const formularioCompra = document.getElementById("formulario_nueva_compra");
    const buscadorProveedorEl = document.getElementById("buscar_proveedor");
    const fechaEmisionEl = document.getElementById("fecha_emision");
    const fechaVencimientoEl = document.getElementById("fecha_vencimiento");
    const numeroFacturaEl = document.getElementById("numero_factura");
    const btnEditarCodigo = document.getElementById("btn_editar_codigo_compra");
    const estadoCodigoEl = document.getElementById("estado_codigo_compra");
    const buscarProductoEl = document.getElementById("buscar_producto_codigo");
    const btnTraerProducto = document.getElementById("btn_traer_producto");
    const datalistCatalogo = document.getElementById("datalist_catalogo_compra");
    const datalistPucCompra = document.getElementById("datalist_puc_compra");
    const radioContado = document.getElementById("pago_contado");
    const radioCredito = document.getElementById("pago_credito");
    const listaItemsEl = document.getElementById("lista_items");
    const btnAgregarItem = document.getElementById("btn_agregar_item");
    const btnRegistrarCompra = document.getElementById("btn_registrar_compra");

    const chkActivarRetenciones = document.getElementById("activar_retenciones");
    const fieldsetRetenciones = document.getElementById("retenciones_aplicables");
    const chkRteFte = document.getElementById("aplicar_rte_fte");
    const selRteFte = document.getElementById("select_rte_fte");
    const outRteFte = document.getElementById("valor_retencion_fuente");
    const chkRteIva = document.getElementById("aplicar_rte_iva");
    const selRteIva = document.getElementById("select_rte_iva");
    const outRteIva = document.getElementById("valor_rte_iva");
    const chkRteIca = document.getElementById("aplicar_rte_ica");
    const inpRteIca = document.getElementById("porcentaje_rte_ica");
    const outRteIca = document.getElementById("valor_rte_ica");

    let comprasCargadas = [];
    let compraDetalleActual = null;
    let proveedoresActivos = [];
    let catalogoEmpresa = [];
    let catalogoItems = [];
    let ivasActivos = [];
    let subcuentasPuc = [];
    let temporizadorFiltros = null;
    let temporizadorCodigo = null;
    let modoCodigoAutomatico = true;
    let enviandoCompra = false;
    let ultimoCalculo = { subtotal: 0, ivaTotal: 0, totalRetenciones: 0, totalPagar: 0 };

    // Control de cambios sin guardar.
    let estadoInicialCompra = null;
    let codigoInicialCompra = "";
    let confirmacionSalidaActiva = false;
    let preparandoCompra = false;

    function obtenerFechaLocalISO() {
        const ahora = new Date();
        const anio = ahora.getFullYear();
        const mes = String(ahora.getMonth() + 1).padStart(2, "0");
        const dia = String(ahora.getDate()).padStart(2, "0");
        return `${anio}-${mes}-${dia}`;
    }

    function actualizarEstadoCodigo(texto, tipo = "") {
        if (!estadoCodigoEl) return;
        estadoCodigoEl.textContent = texto || "";
        estadoCodigoEl.className = "estado_codigo_compra" + (tipo ? ` estado_${tipo}` : "");
    }

    function mostrarSeccion(nombre) {
        const esHistorial = nombre === "historial";
        const esDetalle = nombre === "detalle";
        const esNueva = nombre === "nueva";

        if (seccionFiltros) seccionFiltros.hidden = !esHistorial;
        if (seccionEncabezado) seccionEncabezado.hidden = !esHistorial;
        if (seccionHistorial) seccionHistorial.hidden = !esHistorial;
        if (seccionDetalle) seccionDetalle.hidden = !esDetalle;
        if (seccionNueva) seccionNueva.hidden = !esNueva;
        if (btnVolverHeader) btnVolverHeader.style.display = esHistorial ? "none" : "flex";

        if (esHistorial && window.location.hash === "#nueva_compra") {
            window.history.replaceState(null, "", window.location.pathname + window.location.search);
        }

        window.scrollTo(0, 0);
    }

    // Obtener los valores actuales del formulario.
    function obtenerEstadoFormularioCompra() {
        const controles = Array.from(
            seccionNueva?.querySelectorAll("input, select, textarea") || []
        ).filter(el =>
            el !== numeroFacturaEl &&
            !el.readOnly &&
            !["button", "submit", "reset", "hidden"].includes(el.type) &&
            !["valor_subtotal", "valor_iva", "valor_total_retenciones", "valor_total_pagar"].includes(el.id) &&
            !el.classList.contains("item_subtotal")
        );

        return JSON.stringify({
            campos: controles.map(el => [
                el.id,
                el.name,
                el.type === "checkbox" || el.type === "radio" ? el.checked : el.value,
                el.validity?.badInput || false
            ]),
            filas: listaItemsEl?.querySelectorAll("tr.fila_item_real").length || 0
        });
    }

    function hayCambiosEnCompra() {
        if (estadoInicialCompra === null) return false;

        const codigoModificado = !modoCodigoAutomatico &&
            (numeroFacturaEl?.value || "") !== codigoInicialCompra;

        return estadoInicialCompra !== obtenerEstadoFormularioCompra() || codigoModificado;
    }

    // Ventana personalizada de confirmación de salida.
    function mostrarConfirmacionSalidaCompra() {
        return new Promise(resolve => {
            const modal = document.createElement("div");
            modal.id = "modal_confirmacion_salida_compra";
            modal.setAttribute("role", "dialog");
            modal.setAttribute("aria-modal", "true");
            modal.setAttribute("aria-labelledby", "titulo_confirmacion_compra");

            modal.style.cssText = `
                position: fixed;
                inset: 0;
                width: 100%;
                height: 100%;
                background: rgba(0, 0, 0, 0.45);
                display: flex;
                align-items: center;
                justify-content: center;
                z-index: 2147483647;
                padding: 20px;
                box-sizing: border-box;
            `;

            modal.innerHTML = `
                <div style="
                    background: #ffffff;
                    border-radius: 16px;
                    padding: 30px;
                    width: 400px;
                    max-width: 100%;
                    box-sizing: border-box;
                    font-family: Arial, sans-serif;
                    text-align: center;
                    color: #323544;
                    box-shadow: 0 10px 40px rgba(0,0,0,0.25);
                ">
                    <div style="font-size: 45px; color: #e5a12b;">&#9888;</div>
                    <h2 id="titulo_confirmacion_compra" style="margin: 15px 0; font-size: 22px; color: #323544;">
                        ¿Deseas salir de la compra?
                    </h2>
                    <p style="color: #646675; line-height: 1.5; font-size: 15px;">
                        Tienes datos sin guardar. Si vuelves a compras, perderás la información ingresada.
                    </p>
                    <div style="display: flex; gap: 12px; margin-top: 25px; justify-content: center;">
                        <button type="button" id="cancelar_salida_compra" style="
                            padding: 12px 20px;
                            border: 1px solid #504cb0;
                            border-radius: 8px;
                            background: #ffffff;
                            color: #504cb0;
                            cursor: pointer;
                            font-size: 14px;
                            flex: 1;
                        ">Cancelar</button>
                        <button type="button" id="confirmar_salida_compra" style="
                            padding: 12px 20px;
                            border: none;
                            border-radius: 8px;
                            background: #504cb0;
                            color: #ffffff;
                            cursor: pointer;
                            font-size: 14px;
                            flex: 1;
                        ">Sí, salir</button>
                    </div>
                </div>
            `;

            const elementoAnterior = document.activeElement;
            const overflowAnterior = document.body.style.overflow;
            const estadoInerte = seccionNueva?.inert || false;

            document.body.appendChild(modal);
            document.body.style.overflow = "hidden";
            if (seccionNueva) seccionNueva.inert = true;

            const btnCancelar = modal.querySelector("#cancelar_salida_compra");
            const btnConfirmar = modal.querySelector("#confirmar_salida_compra");

            function cerrarModal(confirmado) {
                document.removeEventListener("keydown", controlarTeclado);
                document.body.style.overflow = overflowAnterior;
                if (seccionNueva) seccionNueva.inert = estadoInerte;
                modal.remove();
                if (!confirmado) elementoAnterior?.focus();
                resolve(confirmado);
            }

            function controlarTeclado(evento) {
                if (evento.key === "Escape") {
                    evento.preventDefault();
                    cerrarModal(false);
                }

                if (evento.key === "Tab") {
                    evento.preventDefault();
                    if (document.activeElement === btnCancelar) {
                        btnConfirmar.focus();
                    } else {
                        btnCancelar.focus();
                    }
                }
            }

            btnCancelar.addEventListener("click", () => cerrarModal(false));
            btnConfirmar.addEventListener("click", () => cerrarModal(true));
            document.addEventListener("keydown", controlarTeclado);
            btnCancelar.focus();
        });
    }

    // Regresar al historial verificando si existen datos sin guardar.
    async function volverAlHistorialCompras() {
        if (seccionNueva && !seccionNueva.hidden) {
            if (enviandoCompra || confirmacionSalidaActiva) return;

            if (hayCambiosEnCompra()) {
                confirmacionSalidaActiva = true;
                let confirmarSalida = false;

                try {
                    confirmarSalida = await mostrarConfirmacionSalidaCompra();
                } finally {
                    confirmacionSalidaActiva = false;
                }

                if (!confirmarSalida) return;
            }

            estadoInicialCompra = null;
            codigoInicialCompra = "";
            clearTimeout(temporizadorCodigo);
        }

        mostrarSeccion("historial");
    }

    function actualizarRequisitoVencimiento() {
        if (!fechaVencimientoEl) return;
        const esCredito = Boolean(radioCredito?.checked);
        fechaVencimientoEl.required = esCredito;
        if (!esCredito && !fechaVencimientoEl.value) {
            fechaVencimientoEl.setCustomValidity("");
        }
    }

    function mostrarMensajeCompras(texto) {
        if (!listaComprasEl) return;
        listaComprasEl.replaceChildren();
        const li = document.createElement("li");
        li.className = "tarjeta_compra";
        const div = document.createElement("div");
        div.className = "informacion_tarjeta_compra";
        const p = document.createElement("p");
        p.textContent = texto;
        div.appendChild(p);
        li.appendChild(div);
        listaComprasEl.appendChild(li);
    }

    function renderizarCompras(lista) {
        if (!listaComprasEl || !(plantillaCompra instanceof HTMLTemplateElement)) return;
        listaComprasEl.replaceChildren();
        if (contadorTextoEl) {
            contadorTextoEl.textContent = `Documentos encontrados: ${lista.length}`;
        }

        if (!lista.length) {
            mostrarMensajeCompras("No se encontraron compras para los filtros seleccionados.");
            return;
        }

        lista.forEach(compra => {
            const frag = plantillaCompra.content.cloneNode(true);
            frag.querySelector(".nombre_proveedor").textContent = compra.nombre_proveedor || compra.proveedor_documento;
            frag.querySelector(".id_compra").textContent = `${compra.id_compra} (${compra.estado || "REGISTRADA"})`;
            frag.querySelector(".fecha_compra").textContent = compra.fecha_emision;
            frag.querySelector(".forma_pago").textContent = compra.forma_pago;
            frag.querySelector(".total_compra").textContent = api.formatearCOP(compra.total_pagado);
            const li = frag.querySelector(".tarjeta_compra");
            li.tabIndex = 0;
            li.setAttribute("role", "button");
            li.addEventListener("click", () => abrirDetalleCompra(compra.id_compra));
            li.addEventListener("keydown", evento => {
                if (evento.key === "Enter" || evento.key === " ") abrirDetalleCompra(compra.id_compra);
            });
            const botonDetalle = frag.querySelector(".btn_detalle_compra");
            botonDetalle.addEventListener("click", evento => {
                evento.stopPropagation();
                abrirDetalleCompra(compra.id_compra);
            });
            listaComprasEl.appendChild(frag);
        });
    }

    async function cargarCiudadesFiltro() {
        if (!datalistCiudades) return;
        try {
            const res = await api.peticion("/proveedores/ciudades", { parametros: { limite: 1200 } });
            datalistCiudades.replaceChildren();
            (res.ciudades || []).forEach(item => {
                const option = document.createElement("option");
                option.value = `${item.ciudad}, ${item.departamento}`;
                datalistCiudades.appendChild(option);
            });
        } catch (error) {
            console.warn("No se pudo cargar catalogo de ciudades:", error.message);
        }
    }

    async function cargarCompras() {
        const tipoVal = (tipoFiltroEl?.value || "").toUpperCase();
        const estadoVal = (estadoFiltroEl?.value || "").toUpperCase();
        const ciudadVal = (ciudadFiltroEl?.value || "").split(",")[0].trim();

        try {
            const res = await api.peticion("/facturas", {
                parametros: {
                    nit_empresa: api.obtenerNitEmpresaActiva(),
                    estado: estadoVal,
                    tipo: tipoVal && tipoVal !== "TODOS" ? tipoVal : "",
                    ciudad: ciudadVal,
                    limite: 200
                }
            });
            comprasCargadas = Array.isArray(res.compras) ? res.compras : [];
            aplicarFiltroLocal();
        } catch (error) {
            if (contadorTextoEl) contadorTextoEl.textContent = "Documentos encontrados: 0";
            mostrarMensajeCompras(`No fue posible conectar con la base de datos (${error.message}). Verifique que router.php (:8001) y los microservicios Python estén activos.`);
        }
    }

    function aplicarFiltroLocal() {
        const termino = (busquedaEl?.value || "").trim().toLowerCase();
        if (!termino) {
            renderizarCompras(comprasCargadas);
            return;
        }
        const filtradas = comprasCargadas.filter(c =>
            String(c.id_compra || "").toLowerCase().includes(termino) ||
            String(c.nombre_proveedor || "").toLowerCase().includes(termino) ||
            String(c.proveedor_documento || "").toLowerCase().includes(termino) ||
            String(c.ciudad_proveedor || "").toLowerCase().includes(termino) ||
            String(c.estado || "").toLowerCase().includes(termino)
        );
        renderizarCompras(filtradas);
    }

    async function abrirDetalleCompra(idCompra) {
        try {
            const res = await api.peticion(`/facturas/${encodeURIComponent(idCompra)}`);
            const c = res.compra;
            if (!c) return;
            compraDetalleActual = c;

            document.getElementById("detalle_nit_proveedor").textContent = c.proveedor_documento || "—";
            document.getElementById("detalle_nombre_proveedor").textContent = c.nombre_proveedor || "—";
            document.getElementById("detalle_correo_proveedor").textContent = c.correo_proveedor || "—";
            document.getElementById("detalle_direccion_proveedor").textContent = c.direccion_proveedor || "—";

            document.getElementById("detalle_numero_factura").textContent = c.id_compra;
            document.getElementById("detalle_forma_pago").textContent = c.forma_pago;
            document.getElementById("detalle_fecha_emision").textContent = c.fecha_emision;
            document.getElementById("detalle_fecha_vencimiento").textContent = c.fecha_vencimiento || "—";
            document.getElementById("detalle_estado_compra").textContent = c.estado || "REGISTRADA";

            const tbody = document.getElementById("lista_detalle_productos");
            const tplProd = document.getElementById("plantilla_detalle_producto");
            tbody.replaceChildren();

            let subtotal = 0;
            let totalIva = 0;
            (c.elementos || []).forEach(el => {
                const cant = Number(el.cantidad_item || 1);
                const unit = Number(el.valor_unitario || el.valor_bruto || 0);
                const bruto = Number(el.valor_bruto ?? (cant * unit));
                const neto = Number(el.valor_neto || bruto);
                subtotal += bruto;
                totalIva += Math.max(0, neto - bruto);

                const fila = tplProd.content.cloneNode(true);
                fila.querySelector(".detalle_codigo").textContent = el.id_codigo_item;
                fila.querySelector(".detalle_descripcion").textContent = el.nombre_item || el.descripcion_compra || el.id_codigo_item;
                fila.querySelector(".detalle_cantidad").textContent = String(cant);
                fila.querySelector(".detalle_precio_sin_iva").textContent = api.formatearCOP(unit);
                fila.querySelector(".detalle_precio_con_iva").textContent = api.formatearCOP(cant ? neto / cant : neto);
                fila.querySelector(".detalle_subtotal_item").textContent = api.formatearCOP(neto);
                tbody.appendChild(fila);
            });

            const totalPagado = Number(c.total_pagado || 0);
            const retencionesEstimadas = Math.max(0, (subtotal + totalIva) - totalPagado);
            document.getElementById("detalle_subtotal_compra").textContent = api.formatearCOP(subtotal);
            document.getElementById("detalle_iva_compra").textContent = api.formatearCOP(totalIva);
            document.getElementById("detalle_retenciones_compra").textContent = api.formatearCOP(retencionesEstimadas);
            document.getElementById("detalle_total_compra").textContent = api.formatearCOP(totalPagado);

            mostrarSeccion("detalle");
        } catch (error) {
            window.alert(`No se pudo cargar el detalle de la compra: ${error.message}`);
        }
    }

    function normalizarPorcentajeIva(raw) {
        const valor = Number(raw || 0);
        if (!Number.isFinite(valor)) return 0;
        return valor <= 1 && valor > 0 ? Number((valor * 100).toFixed(2)) : Number(valor.toFixed(2));
    }

    function poblarSelectItems(selItem, valorSeleccionado = "") {
        if (!selItem) return;
        const prov = obtenerProveedorSeleccionado();
        selItem.replaceChildren();
        const optBase = document.createElement("option");
        optBase.value = "";
        optBase.textContent = prov ? "Seleccionar ítem del proveedor" : "Seleccionar producto o servicio";
        selItem.appendChild(optBase);

        catalogoItems.forEach(it => {
            const opt = document.createElement("option");
            opt.value = it.id_codigo_item;
            opt.textContent = prov
                ? `${it.id_codigo_item} - ${it.nombre_pro_ser}`
                : `${it.id_codigo_item} - ${it.nombre_pro_ser} (${it.proveedor_documento})`;
            selItem.appendChild(opt);
        });

        if (valorSeleccionado && catalogoItems.some(x => x.id_codigo_item === valorSeleccionado)) {
            selItem.value = valorSeleccionado;
        } else {
            selItem.value = "";
        }
    }

    function sincronizarOpcionesFilas() {
        listaItemsEl?.querySelectorAll("tr.fila_item_real").forEach(tr => {
            const selItem = tr.querySelector(".item_codigo");
            const prev = selItem?.value || "";
            poblarSelectItems(selItem, prev);
            if (prev && !selItem.value) {
                const inpUnit = tr.querySelector(".item_unitario");
                const inpPuc = tr.querySelector(".item_puc");
                if (inpUnit) inpUnit.value = "0";
                if (inpPuc) inpPuc.value = "";
            }
        });
        recalcularTotalesFormulario();
    }

    function buscarItemEnLista(termino) {
        const limpio = String(termino || "").trim();
        if (!limpio) return null;
        const lower = limpio.toLowerCase();
        const codigoParte = limpio.split(" - ")[0].trim().toUpperCase();

        return (
            catalogoEmpresa.find(x => String(x.id_codigo_item || "").toUpperCase() === codigoParte) ||
            catalogoEmpresa.find(x => String(x.id_codigo_item || "").toUpperCase() === limpio.toUpperCase()) ||
            catalogoEmpresa.find(x => `${x.id_codigo_item} - ${x.nombre_pro_ser}`.toLowerCase() === lower) ||
            catalogoEmpresa.find(x => String(x.nombre_pro_ser || "").toLowerCase() === lower) ||
            catalogoEmpresa.find(x =>
                String(x.id_codigo_item || "").toLowerCase().includes(lower) ||
                String(x.nombre_pro_ser || "").toLowerCase().includes(lower)
            ) ||
            null
        );
    }

    async function asignarProveedorPorDocumento(documento) {
        const doc = String(documento || "").trim();
        if (!doc) return null;

        let prov = proveedoresActivos.find(p => p.numero_documento === doc) || null;
        if (!prov) {
            try {
                const res = await api.peticion(`/proveedores/${encodeURIComponent(doc)}`);
                if (res.proveedor) {
                    prov = res.proveedor;
                    proveedoresActivos.push(prov);
                    actualizarDatalistProveedores();
                }
            } catch (error) {
                console.warn("No se pudo consultar proveedor del producto:", error.message);
            }
        }
        if (prov && buscadorProveedorEl) {
            buscadorProveedorEl.value = `${prov.numero_documento} - ${prov.nombre_empresa_proveedor}`;
        }
        await filtrarCatalogoPorProveedor(doc, { preservarFilas: true });
        return prov;
    }

    function aplicarDatosItemEnFila(tr, encontrado) {
        if (!tr || !encontrado) return;
        const selItem = tr.querySelector(".item_codigo");
        const inpPuc = tr.querySelector(".item_puc");
        const inpUnit = tr.querySelector(".item_unitario");
        const selIva = tr.querySelector(".item_iva");

        if (selItem) selItem.value = encontrado.id_codigo_item;
        if (inpUnit) inpUnit.value = Number(encontrado.precio_compra || 0);
        if (inpPuc && encontrado.subcuenta) inpPuc.value = encontrado.subcuenta;
        if (selIva) {
            const pct = normalizarPorcentajeIva(encontrado.monto_iva);
            const opcionExacta = Array.from(selIva.options).find(o => Number(o.value) === pct);
            if (opcionExacta) selIva.value = opcionExacta.value;
        }
    }

    function obtenerPrimerCodigoItemSeleccionado() {
        const filas = Array.from(listaItemsEl?.querySelectorAll("tr.fila_item_real") || []);
        for (const tr of filas) {
            const val = tr.querySelector(".item_codigo")?.value;
            if (val) return val;
        }
        return "";
    }

    async function verificarCodigoEnServidor({ verificarManual = false } = {}) {
        const prov = obtenerProveedorSeleccionado();
        const idCodigoItem = obtenerPrimerCodigoItemSeleccionado();
        const codigoActual = (numeroFacturaEl?.value || "").trim().toUpperCase();

        const parametros = {
            nit_empresa: prov?.nit_empresa || api.obtenerNitEmpresaActiva(),
            proveedor_documento: prov?.numero_documento || "",
            id_codigo_item: idCodigoItem || ""
        };
        if (!modoCodigoAutomatico || verificarManual) {
            if (!codigoActual) return null;
            parametros.verificar = codigoActual;
        }

        try {
            const res = await api.peticion("/facturas/siguiente-codigo", { parametros });

            if (modoCodigoAutomatico && !verificarManual) {
                if (numeroFacturaEl) {
                    numeroFacturaEl.value = res.siguiente_codigo;
                    numeroFacturaEl.setCustomValidity("");
                }
                if (Number(res.compras_previas || 0) > 0) {
                    const detallePrev = res.ultima_compra ? ` (última: ${res.ultima_compra})` : "";
                    actualizarEstadoCodigo(
                        `Siguiente código automático: ${res.siguiente_codigo} · ${res.compras_previas} compra(s) previa(s)${detallePrev}.`,
                        "alerta"
                    );
                } else {
                    actualizarEstadoCodigo(
                        `Código automático verificado: ${res.siguiente_codigo} (disponible).`,
                        "ok"
                    );
                }
            } else {
                if (!res.disponible) {
                    numeroFacturaEl?.setCustomValidity(`La compra '${res.codigo_verificado}' ya existe.`);
                    actualizarEstadoCodigo(
                        `El código '${res.codigo_verificado}' ya existe. Siguiente disponible: ${res.siguiente_codigo}.`,
                        "error"
                    );
                } else {
                    numeroFacturaEl?.setCustomValidity("");
                    actualizarEstadoCodigo(`Código '${res.codigo_verificado}' disponible.`, "ok");
                }
            }
            return res;
        } catch (error) {
            console.warn("No se pudo verificar el siguiente codigo de compra:", error.message);
            return null;
        }
    }

    function crearFilaItemInteractiva() {
        const tr = document.createElement("tr");
        tr.className = "fila_item_real";
        const opcionesIva = (ivasActivos.length ? ivasActivos : [
            { id_iva: "IVA000001", porcentaje: 19 },
            { id_iva: "IVA000002", porcentaje: 5 },
            { id_iva: "IVA000003", porcentaje: 0 }
        ]).map(iv => {
            const pct = normalizarPorcentajeIva(iv.porcentaje);
            return `<option value="${pct}" data-id-iva="${iv.id_iva}">${pct} %</option>`;
        }).join("");

        tr.innerHTML = `
            <td>
                <select class="item_codigo" required></select>
            </td>
            <td><input type="text" class="item_puc" list="datalist_puc_compra" placeholder="110505" maxlength="6"></td>
            <td><input type="number" class="item_cantidad" min="1" step="1" value="1" required></td>
            <td><input type="number" class="item_unitario" min="0" step="0.01" value="0" required></td>
            <td><select class="item_iva">${opcionesIva}</select></td>
            <td><input type="text" class="item_subtotal" readonly value="$ 0,00"></td>
            <td>
                <details class="acciones_item">
                    <summary class="btn_acciones" aria-label="Más acciones">
                        <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 640">
                            <path d="M96 320C96 289.1 121.1 264 152 264C182.9 264 208 289.1 208 320C208 350.9 182.9 376 152 376C121.1 376 96 350.9 96 320zM264 320C264 289.1 289.1 264 320 264C350.9 264 376 289.1 376 320C376 350.9 350.9 376 320 376C289.1 376 264 350.9 264 320zM488 264C518.9 264 544 289.1 544 320C544 350.9 518.9 376 488 376C457.1 376 432 350.9 432 320C432 289.1 457.1 264 488 264z"/>
                        </svg>
                    </summary>
                    <div class="lista_acciones">
                        <button type="button" class="accion_eliminar">
                            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                                <path d="M14.7223 12.7585C14.7426 12.3448 14.4237 11.9929 14.01 11.9726C13.5963 11.9522 13.2444 12.2711 13.2241 12.6848L12.9999 17.2451C12.9796 17.6588 13.2985 18.0107 13.7122 18.031C14.1259 18.0514 14.4778 17.7325 14.4981 17.3188L14.7223 12.7585Z" fill="#323544"/>
                                <path d="M9.98802 11.9726C9.5743 11.9929 9.25542 12.3448 9.27577 12.7585L9.49993 17.3188C9.52028 17.7325 9.87216 18.0514 10.2859 18.031C10.6996 18.0107 11.0185 17.6588 10.9981 17.2451L10.774 12.6848C10.7536 12.2711 10.4017 11.9522 9.98802 11.9726Z" fill="#323544"/>
                                <path fill-rule="evenodd" clip-rule="evenodd" d="M10.249 2C9.00638 2 7.99902 3.00736 7.99902 4.25V5H5.5C4.25736 5 3.25 6.00736 3.25 7.25C3.25 8.28958 3.95503 9.16449 4.91303 9.42267L5.54076 19.8848C5.61205 21.0729 6.59642 22 7.78672 22H16.2113C17.4016 22 18.386 21.0729 18.4573 19.8848L19.085 9.42267C20.043 9.16449 20.748 8.28958 20.748 7.25C20.748 6.00736 19.7407 5 18.498 5H15.999V4.25C15.999 3.00736 14.9917 2 13.749 2H10.249ZM14.499 5V4.25C14.499 3.83579 14.1632 3.5 13.749 3.5H10.249C9.83481 3.5 9.49902 3.83579 9.49902 4.25V5H14.499ZM5.5 6.5C5.08579 6.5 4.75 6.83579 4.75 7.25C4.75 7.66421 5.08579 8 5.5 8H18.498C18.9123 8 19.248 7.66421 19.248 7.25C19.248 6.83579 18.9123 6.5 18.498 6.5H5.5ZM6.42037 9.5H17.5777L16.96 19.7949C16.9362 20.1909 16.6081 20.5 16.2113 20.5H7.78672C7.38995 20.5 7.06183 20.1909 7.03807 19.7949L6.42037 9.5Z" fill="#323544"/>
                            </svg>
                            <span>Eliminar</span>
                        </button>
                    </div>
                </details>
            </td>
        `;

        const selItem = tr.querySelector(".item_codigo");
        const inpPuc = tr.querySelector(".item_puc");
        const inpCant = tr.querySelector(".item_cantidad");
        const inpUnit = tr.querySelector(".item_unitario");
        const selIva = tr.querySelector(".item_iva");

        poblarSelectItems(selItem);

        selItem.addEventListener("change", async () => {
            const encontrado =
                catalogoItems.find(x => x.id_codigo_item === selItem.value) ||
                catalogoEmpresa.find(x => x.id_codigo_item === selItem.value);
            if (encontrado) {
                const provActual = obtenerProveedorSeleccionado();
                if (!provActual || provActual.numero_documento !== encontrado.proveedor_documento) {
                    await asignarProveedorPorDocumento(encontrado.proveedor_documento);
                }
                aplicarDatosItemEnFila(tr, encontrado);
            }
            recalcularTotalesFormulario();
            verificarCodigoEnServidor();
        });

        [inpCant, inpUnit, selIva].forEach(el => el.addEventListener("input", recalcularTotalesFormulario));
        tr.querySelector(".accion_eliminar").addEventListener("click", () => {
            tr.remove();
            recalcularTotalesFormulario();
            verificarCodigoEnServidor();
        });
        return tr;
    }

    function recalcularTotalesFormulario() {
        let subtotal = 0;
        let ivaTotal = 0;

        listaItemsEl?.querySelectorAll("tr.fila_item_real").forEach(tr => {
            const cant = Number(tr.querySelector(".item_cantidad")?.value || 0);
            const unit = Number(tr.querySelector(".item_unitario")?.value || 0);
            const pctIva = Number(tr.querySelector(".item_iva")?.value || 0);
            const bruto = cant * unit;
            const iva = bruto * (pctIva / 100);
            subtotal += bruto;
            ivaTotal += iva;
            const out = tr.querySelector(".item_subtotal");
            if (out) out.value = api.formatearCOP(bruto + iva);
        });

        const retActivas = Boolean(chkActivarRetenciones?.checked);
        if (fieldsetRetenciones) fieldsetRetenciones.disabled = !retActivas;

        let valRteFte = 0;
        let valRteIva = 0;
        let valRteIca = 0;

        if (retActivas) {
            if (chkRteFte?.checked) {
                const pctFte = Number(selRteFte?.value || 0);
                valRteFte = subtotal * (pctFte / 100);
            }
            if (chkRteIva?.checked) {
                const pctRiva = Number(selRteIva?.value || 0);
                valRteIva = ivaTotal * (pctRiva / 100);
            }
            if (chkRteIca?.checked) {
                const pctIca = Number(inpRteIca?.value || 0);
                valRteIca = subtotal * (pctIca / 100);
            }
        }

        if (outRteFte) outRteFte.textContent = api.formatearCOP(valRteFte);
        if (outRteIva) outRteIva.textContent = api.formatearCOP(valRteIva);
        if (outRteIca) outRteIca.textContent = api.formatearCOP(valRteIca);

        const totalRetenciones = valRteFte + valRteIva + valRteIca;
        const totalPagar = Math.max(0, subtotal + ivaTotal - totalRetenciones);
        ultimoCalculo = { subtotal, ivaTotal, totalRetenciones, totalPagar };

        const elSub = document.getElementById("valor_subtotal");
        const elIva = document.getElementById("valor_iva");
        const elRet = document.getElementById("valor_total_retenciones");
        const elTot = document.getElementById("valor_total_pagar");
        if (elSub) elSub.value = api.formatearCOP(subtotal);
        if (elIva) elIva.value = api.formatearCOP(ivaTotal);
        if (elRet) elRet.value = api.formatearCOP(totalRetenciones);
        if (elTot) elTot.value = api.formatearCOP(totalPagar);
    }

    function obtenerProveedorSeleccionado() {
        const valor = (buscadorProveedorEl?.value || "").trim();
        if (!valor) return null;
        const lower = valor.toLowerCase();
        const docParte = valor.split(" - ")[0].trim();
        return proveedoresActivos.find(
            p => p.numero_documento === valor ||
                 p.numero_documento === docParte ||
                 `${p.numero_documento} - ${p.nombre_empresa_proveedor}`.toLowerCase() === lower ||
                 String(p.nombre_empresa_proveedor || "").toLowerCase() === lower
        ) || null;
    }

    function actualizarDatalistProveedores() {
        let dl = document.getElementById("datalist_proveedores_activos");
        if (!dl) {
            dl = document.createElement("datalist");
            dl.id = "datalist_proveedores_activos";
            document.body.appendChild(dl);
            buscadorProveedorEl?.setAttribute("list", dl.id);
        }
        dl.replaceChildren();
        proveedoresActivos.forEach(p => {
            const opt = document.createElement("option");
            opt.value = `${p.numero_documento} - ${p.nombre_empresa_proveedor}`;
            dl.appendChild(opt);
        });
    }

    function actualizarDatalistCatalogo() {
        if (!datalistCatalogo) return;
        datalistCatalogo.replaceChildren();
        const lista = catalogoItems.length ? catalogoItems : catalogoEmpresa;
        lista.forEach(it => {
            const opt = document.createElement("option");
            opt.value = `${it.id_codigo_item} - ${it.nombre_pro_ser}`;
            datalistCatalogo.appendChild(opt);
        });
    }

    async function filtrarCatalogoPorProveedor(documentoProveedor, { preservarFilas = false } = {}) {
        if (!documentoProveedor) {
            catalogoItems = [...catalogoEmpresa];
            sincronizarOpcionesFilas();
            return;
        }

        const locales = catalogoEmpresa.filter(x => x.proveedor_documento === documentoProveedor);
        if (locales.length || catalogoEmpresa.length < 200) {
            catalogoItems = locales;
        } else {
            try {
                const res = await api.peticion("/productos-servicios", {
                    parametros: { proveedor_documento: documentoProveedor, limite: 200 }
                });
                catalogoItems = Array.isArray(res.items) ? res.items : [];
            } catch (error) {
                console.warn("No se pudo cargar catalogo del proveedor:", error.message);
                catalogoItems = locales;
            }
        }

        if (!preservacionNecesaria(preservarFilas)) {
            sincronizarOpcionesFilas();
        } else {
            sincronizarOpcionesFilas();
        }
    }

    function preservacionNecesaria(flag) {
        return Boolean(flag);
    }

    async function cargarCatalogoPorProveedor() {
        const prov = obtenerProveedorSeleccionado();
        if (!prov) {
            catalogoItems = [...catalogoEmpresa];
            sincronizarOpcionesFilas();
            verificarCodigoEnServidor();
            return;
        }
        await filtrarCatalogoPorProveedor(prov.numero_documento, { preservarFilas: true });
        const filas = Array.from(listaItemsEl?.querySelectorAll("tr.fila_item_real") || []);
        if (filas.length === 1 && !filas[0].querySelector(".item_codigo")?.value && catalogoItems.length === 1) {
            aplicarDatosItemEnFila(filas[0], catalogoItems[0]);
            recalcularTotalesFormulario();
        }
        verificarCodigoEnServidor();
    }

    async function traerProductoPorCodigoONombre() {
        const termino = (buscarProductoEl?.value || "").trim();
        if (!termino) return;

        let encontrado = buscarItemEnLista(termino);
        if (!encontrado) {
            try {
                const res = await api.peticion("/productos-servicios", {
                    parametros: {
                        nit_empresa: api.obtenerNitEmpresaActiva(),
                        busqueda: termino,
                        limite: 20
                    }
                });
                const lista = Array.isArray(res.items) ? res.items : [];
                if (lista.length) {
                    encontrado =
                        lista.find(x => String(x.id_codigo_item || "").toUpperCase() === termino.toUpperCase()) ||
                        lista[0];
                    if (!catalogoEmpresa.some(x => x.id_codigo_item === encontrado.id_codigo_item)) {
                        catalogoEmpresa.push(encontrado);
                    }
                }
            } catch (error) {
                console.warn("No se pudo buscar producto:", error.message);
            }
        }

        if (!encontrado) {
            window.alert(`No se encontró ningún producto o servicio con '${termino}'.`);
            return;
        }

        await asignarProveedorPorDocumento(encontrado.proveedor_documento);

        let filaDestino = Array.from(listaItemsEl?.querySelectorAll("tr.fila_item_real") || [])
            .find(tr => !tr.querySelector(".item_codigo")?.value);
        if (!filaDestino && listaItemsEl) {
            filaDestino = crearFilaItemInteractiva();
            listaItemsEl.appendChild(filaDestino);
        }
        if (filaDestino) {
            aplicarDatosItemEnFila(filaDestino, encontrado);
            recalcularTotalesFormulario();
            filaDestino.querySelector(".item_cantidad")?.focus();
        }
        if (buscarProductoEl) buscarProductoEl.value = "";
        verificarCodigoEnServidor();
    }

    async function prepararNuevaCompra() {
        if (preparandoCompra || enviandoCompra) return;
        preparandoCompra = true;

        // Limpiar los datos de la compra anterior.
        estadoInicialCompra = null;
        codigoInicialCompra = "";
        confirmacionSalidaActiva = false;
        clearTimeout(temporizadorCodigo);
        formularioCompra?.reset();

        const hoy = obtenerFechaLocalISO();
        if (fechaEmisionEl) fechaEmisionEl.value = hoy;
        if (fechaVencimientoEl) {
            fechaVencimientoEl.value = "";
            fechaVencimientoEl.min = hoy;
            fechaVencimientoEl.setCustomValidity("");
        }
        if (buscadorProveedorEl) buscadorProveedorEl.value = "";
        if (buscarProductoEl) buscarProductoEl.value = "";
        if (radioContado) radioContado.checked = true;
        actualizarRequisitoVencimiento();

        if (chkActivarRetenciones) chkActivarRetenciones.checked = false;
        if (chkRteFte) chkRteFte.checked = false;
        if (chkRteIva) chkRteIva.checked = false;
        if (chkRteIca) chkRteIca.checked = false;
        if (fieldsetRetenciones) fieldsetRetenciones.disabled = true;

        modoCodigoAutomatico = true;
        if (btnEditarCodigo) btnEditarCodigo.textContent = "Editar";
        if (numeroFacturaEl) {
            numeroFacturaEl.readOnly = true;
            numeroFacturaEl.setCustomValidity("");
            numeroFacturaEl.value = "";
        }
        actualizarEstadoCodigo("Consultando siguiente código disponible...", "alerta");

        const nitActivo = api.obtenerNitEmpresaActiva();
        try {
            const peticiones = [
                api.peticion("/facturas/siguiente-codigo", { parametros: { nit_empresa: nitActivo } }),
                api.peticion("/proveedores", {
                    parametros: { nit_empresa: nitActivo, estado: "ACTIVO", limite: 200 }
                }),
                api.peticion("/productos-servicios", {
                    parametros: { nit_empresa: nitActivo, limite: 200 }
                }),
                ivasActivos.length ? Promise.resolve({ ivas: ivasActivos }) : api.peticion("/productos-servicios/ivas"),
                subcuentasPuc.length
                    ? Promise.resolve({ subcuentas: subcuentasPuc })
                    : api.peticion("/productos-servicios/puc", { parametros: { limite: 200 } })
            ];
            const [resCod, resProv, resCat, resIvas, resPuc] = await Promise.all(peticiones);

            proveedoresActivos = Array.isArray(resProv.proveedores) ? resProv.proveedores : [];
            catalogoEmpresa = Array.isArray(resCat.items) ? resCat.items : [];
            catalogoItems = [...catalogoEmpresa];
            ivasActivos = Array.isArray(resIvas.ivas) ? resIvas.ivas : [];
            subcuentasPuc = Array.isArray(resPuc.subcuentas) ? resPuc.subcuentas : [];

            actualizarDatalistProveedores();
            actualizarDatalistCatalogo();
            if (datalistPucCompra && !datalistPucCompra.children.length) {
                subcuentasPuc.forEach(sc => {
                    const opt = document.createElement("option");
                    opt.value = sc.cod_subcuenta;
                    opt.label = `${sc.cod_cuenta} - ${sc.descripcion_subcuenta || ""}`;
                    datalistPucCompra.appendChild(opt);
                });
            }

            if (numeroFacturaEl && resCod?.siguiente_codigo) {
                numeroFacturaEl.value = resCod.siguiente_codigo;
                actualizarEstadoCodigo(`Código automático verificado: ${resCod.siguiente_codigo} (disponible).`, "ok");
            }
        } catch (error) {
            console.warn("Error preparando formulario de nueva compra:", error.message);
            actualizarEstadoCodigo("No fue posible verificar el código en el servidor.", "error");
        }

        try {
            if (listaItemsEl) {
                listaItemsEl.replaceChildren(crearFilaItemInteractiva());
            }
            recalcularTotalesFormulario();

            // Guardar el estado inicial después de cargar los valores automáticos.
            estadoInicialCompra = obtenerEstadoFormularioCompra();
            codigoInicialCompra = numeroFacturaEl?.value || "";

            mostrarSeccion("nueva");
        } finally {
            preparandoCompra = false;
        }
    }

    buscadorProveedorEl?.addEventListener("change", cargarCatalogoPorProveedor);
    btnTraerProducto?.addEventListener("click", traerProductoPorCodigoONombre);
    buscarProductoEl?.addEventListener("change", () => {
        if (buscarItemEnLista(buscarProductoEl.value)) {
            traerProductoPorCodigoONombre();
        }
    });
    buscarProductoEl?.addEventListener("keydown", evento => {
        if (evento.key === "Enter") {
            evento.preventDefault();
            traerProductoPorCodigoONombre();
        }
    });

    btnEditarCodigo?.addEventListener("click", () => {
        if (!numeroFacturaEl) return;
        modoCodigoAutomatico = !modoCodigoAutomatico;
        if (modoCodigoAutomatico) {
            numeroFacturaEl.readOnly = true;
            numeroFacturaEl.setCustomValidity("");
            btnEditarCodigo.textContent = "Editar";
            verificarCodigoEnServidor();
        } else {
            numeroFacturaEl.readOnly = false;
            btnEditarCodigo.textContent = "Automático";
            actualizarEstadoCodigo("Modo manual: ingresa el código y verificaremos disponibilidad.", "alerta");
            numeroFacturaEl.focus();
            numeroFacturaEl.select();
        }
    });

    numeroFacturaEl?.addEventListener("input", () => {
        if (modoCodigoAutomatico) return;
        numeroFacturaEl.value = numeroFacturaEl.value.toUpperCase().replace(/\s+/g, "").slice(0, 9);
        numeroFacturaEl.setCustomValidity("");
        clearTimeout(temporizadorCodigo);
        temporizadorCodigo = setTimeout(() => {
            verificarCodigoEnServidor({ verificarManual: true });
        }, 250);
    });

    numeroFacturaEl?.addEventListener("blur", () => {
        if (!modoCodigoAutomatico && numeroFacturaEl.value.trim()) {
            verificarCodigoEnServidor({ verificarManual: true });
        }
    });

    fechaEmisionEl?.addEventListener("change", () => {
        if (fechaVencimientoEl && fechaEmisionEl.value) {
            fechaVencimientoEl.min = fechaEmisionEl.value;
        }
    });

    btnAgregarItem?.addEventListener("click", () => {
        listaItemsEl?.appendChild(crearFilaItemInteractiva());
    });
    radioContado?.addEventListener("change", actualizarRequisitoVencimiento);
    radioCredito?.addEventListener("change", actualizarRequisitoVencimiento);

    [chkActivarRetenciones, chkRteFte, selRteFte, chkRteIva, selRteIva, chkRteIca, inpRteIca].forEach(ctrl => {
        ctrl?.addEventListener("change", recalcularTotalesFormulario);
        ctrl?.addEventListener("input", recalcularTotalesFormulario);
    });

    formularioCompra?.addEventListener("submit", async evento => {
        evento.preventDefault();
        if (enviandoCompra || confirmacionSalidaActiva) return;

        actualizarRequisitoVencimiento();
        if (!formularioCompra.reportValidity()) return;

        const prov = obtenerProveedorSeleccionado();
        if (!prov) {
            window.alert("Seleccione un proveedor válido de la lista.");
            return;
        }

        const formaPago = radioCredito?.checked ? "CREDITO" : "CONTADO";
        if (formaPago === "CREDITO" && !fechaVencimientoEl?.value) {
            window.alert("La fecha de vencimiento es obligatoria para compras a crédito.");
            return;
        }
        if (fechaVencimientoEl?.value && fechaEmisionEl?.value && fechaVencimientoEl.value < fechaEmisionEl.value) {
            window.alert("La fecha de vencimiento no puede ser anterior a la fecha de emisión.");
            return;
        }

        const idCompra = (numeroFacturaEl?.value || "").trim().toUpperCase().slice(0, 9);
        if (!idCompra && !modoCodigoAutomatico) {
            window.alert("Ingrese un código de compra válido.");
            return;
        }
        const filas = Array.from(listaItemsEl?.querySelectorAll("tr.fila_item_real") || []);
        if (!filas.length) {
            window.alert("Agregue al menos un ítem a la compra.");
            return;
        }

        const elementos = [];
        for (let i = 0; i < filas.length; i += 1) {
            const tr = filas[i];
            const codigoItem = tr.querySelector(".item_codigo")?.value;
            if (!codigoItem) {
                window.alert(`Seleccione el ítem en la línea #${i + 1}.`);
                return;
            }
            const cant = Number(tr.querySelector(".item_cantidad")?.value || 1);
            const unit = Number(tr.querySelector(".item_unitario")?.value || 0);
            const selIva = tr.querySelector(".item_iva");
            const pctIva = Number(selIva?.value || 0);
            const idIva = selIva?.selectedOptions[0]?.dataset.idIva || undefined;
            const subcuenta = tr.querySelector(".item_puc")?.value.trim() || null;
            const bruto = Number((cant * unit).toFixed(2));
            const neto = Number((bruto * (1 + pctIva / 100)).toFixed(2));

            elementos.push({
                id_elemento_factura: "AUTO",
                id_codigo_item: codigoItem,
                id_iva: idIva,
                porcentaje_iva_aplicado: Number((pctIva / 100).toFixed(4)),
                subcuenta,
                codigo_cuenta: subcuenta && subcuenta.length >= 4 ? subcuenta.slice(0, 4) : undefined,
                cantidad_item: cant,
                valor_unitario: unit.toFixed(2),
                valor_bruto: bruto.toFixed(2),
                valor_neto: neto.toFixed(2)
            });
        }

        recalcularTotalesFormulario();
        const totalPagado = Number(ultimoCalculo.totalPagar.toFixed(2));
        const tasaRet = ultimoCalculo.subtotal > 0
            ? Math.min(99.9999, ultimoCalculo.totalRetenciones / ultimoCalculo.subtotal)
            : 0;
        const tasaIva = ultimoCalculo.subtotal > 0
            ? Math.min(99.9999, ultimoCalculo.ivaTotal / ultimoCalculo.subtotal)
            : 0;

        const payload = {
            id_compra: modoCodigoAutomatico && !idCompra ? "AUTO" : idCompra,
            nit_empresa: prov.nit_empresa || api.obtenerNitEmpresaActiva() || "900100001",
            proveedor_documento: prov.numero_documento,
            subcuenta: elementos[0].subcuenta || "110505",
            fecha_emision: fechaEmisionEl?.value,
            fecha_vencimiento: fechaVencimientoEl?.value || null,
            forma_pago: formaPago,
            monto_prod_iva: tasaIva.toFixed(4),
            monto_prod_retencion: tasaRet.toFixed(4),
            total_pagado: totalPagado.toFixed(2),
            metodo_pago: "TRANSFERENCIA",
            saldo_credito_pagado: formaPago === "CONTADO" ? totalPagado.toFixed(2) : "0.00",
            elementos
        };

        enviandoCompra = true;
        const textoOriginal = btnRegistrarCompra?.textContent || "Registrar compra";
        if (btnRegistrarCompra) {
            btnRegistrarCompra.disabled = true;
            btnRegistrarCompra.textContent = "Registrando...";
        }

        try {
            try {
                await api.peticion("/facturas", { metodo: "POST", datos: payload });
            } catch (error) {
                if (error.codigo === 409 && modoCodigoAutomatico) {
                    const siguiente = error.datos?.siguiente_codigo;
                    const codigoNuevo = siguiente || (await verificarCodigoEnServidor())?.siguiente_codigo;
                    if (codigoNuevo && codigoNuevo !== payload.id_compra) {
                        payload.id_compra = codigoNuevo;
                        if (numeroFacturaEl) numeroFacturaEl.value = codigoNuevo;
                        await api.peticion("/facturas", { metodo: "POST", datos: payload });
                    } else {
                        throw error;
                    }
                } else {
                    throw error;
                }
            }

            // La compra se guardó correctamente.
            estadoInicialCompra = null;
            codigoInicialCompra = "";
            clearTimeout(temporizadorCodigo);

            await cargarCompras();
            mostrarSeccion("historial");
        } catch (error) {
            if (error.codigo === 409) {
                const sug = error.datos?.siguiente_codigo;
                if (sug) {
                    actualizarEstadoCodigo(
                        `El código '${payload.id_compra}' ya existe. Siguiente disponible: ${sug}.`,
                        "error"
                    );
                    window.alert(`No se pudo registrar la compra: ${error.message}\nSiguiente código disponible: ${sug}`);
                    return;
                }
            }
            window.alert(`No se pudo registrar la compra: ${error.message}`);
        } finally {
            enviandoCompra = false;
            if (btnRegistrarCompra) {
                btnRegistrarCompra.disabled = false;
                btnRegistrarCompra.textContent = textoOriginal;
            }
        }
    });

    function agendarRecargaServidor() {
        clearTimeout(temporizadorFiltros);
        temporizadorFiltros = setTimeout(cargarCompras, 220);
    }

    btnNuevaCompra?.addEventListener("click", evento => {
        evento.preventDefault();
        prepararNuevaCompra();
    });

    // Los botones de regreso utilizan la misma función de navegación.
    function gestionarRegresoCompras(evento) {
        evento.preventDefault();
        evento.stopImmediatePropagation();
        volverAlHistorialCompras();
    }

    btnVolverDetalle?.addEventListener("click", gestionarRegresoCompras, true);
    btnVolverNueva?.addEventListener("click", gestionarRegresoCompras, true);
    btnVolverHeader?.addEventListener("click", gestionarRegresoCompras, true);

    busquedaEl?.addEventListener("input", aplicarFiltroLocal);
    tipoFiltroEl?.addEventListener("change", cargarCompras);
    estadoFiltroEl?.addEventListener("change", cargarCompras);
    ciudadFiltroEl?.addEventListener("input", agendarRecargaServidor);

    function construirContenidoFactura() {
        if (!compraDetalleActual) return "";
        const c = compraDetalleActual;
        const elementos = (c.elementos || []).map(el => {
            const cant = Number(el.cantidad_item || 1);
            const bruto = Number(el.valor_bruto || 0);
            const neto = Number(el.valor_neto || bruto);
            return `<tr><td>${el.id_codigo_item || ""}</td><td>${el.nombre_item || el.descripcion_compra || ""}</td><td>${cant}</td><td>${api.formatearCOP(bruto / cant)}</td><td>${api.formatearCOP(neto)}</td></tr>`;
        }).join("");

        return `<!doctype html><html lang="es"><head><meta charset="utf-8"><title>Factura ${c.id_compra}</title><style>body{font-family:Arial,sans-serif;color:#0C2333;margin:30px}h1{color:#504cb0}.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}table{width:100%;border-collapse:collapse;margin-top:20px}th,td{border:1px solid #D7E0EB;padding:8px;text-align:left}th{background:#E6ECEF}.total{text-align:right;font-size:18px;margin-top:18px}@media print{button{display:none}}</style></head><body><h1>Factura de compra ${c.id_compra}</h1><div class="grid"><section><strong>Proveedor</strong><p>${c.nombre_proveedor || "—"}<br>${c.proveedor_documento || "—"}<br>${c.direccion_proveedor || "—"}</p></section><section><strong>Documento</strong><p>Fecha: ${c.fecha_emision || "—"}<br>Vencimiento: ${c.fecha_vencimiento || "—"}<br>Forma de pago: ${c.forma_pago || "—"}<br>Estado: ${c.estado || "REGISTRADA"}</p></section></div><table><thead><tr><th>Código</th><th>Artículo</th><th>Cantidad</th><th>Valor unitario</th><th>Total</th></tr></thead><tbody>${elementos}</tbody></table><p class="total"><strong>Total: ${api.formatearCOP(c.total_pagado || 0)}</strong></p><button onclick="window.print()">Imprimir / guardar PDF</button></body></html>`;
    }

    document.getElementById("btn_ver_factura_completa")?.addEventListener("click", () => {
        const contenido = construirContenidoFactura();
        if (!contenido) return;
        const factura = window.open("", "_blank", "width=900,height=700");
        if (!factura) {
            window.alert("Permite ventanas emergentes para ver la factura completa.");
            return;
        }
        factura.document.open();
        factura.document.write(contenido);
        factura.document.close();
    });

    document.getElementById("btn_descargar_factura")?.addEventListener("click", () => {
        const contenido = construirContenidoFactura();
        if (!contenido) return;
        const blob = new Blob([contenido], { type: "text/html;charset=utf-8" });
        const url = URL.createObjectURL(blob);
        const enlace = document.createElement("a");
        enlace.href = url;
        enlace.download = `factura-${compraDetalleActual.id_compra || "compra"}.html`;
        document.body.appendChild(enlace);
        enlace.click();
        enlace.remove();
        URL.revokeObjectURL(url);
    });

    document.addEventListener("DOMContentLoaded", async () => {
        const sesionOk = await api.verificarSesion?.();
        if (sesionOk === false) return;
        cargarCiudadesFiltro();
        await cargarCompras();
        if (window.location.hash === "#nueva_compra") {
            prepararNuevaCompra();
        } else {
            mostrarSeccion("historial");
        }
    });
})();