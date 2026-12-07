(function () {
    "use strict";

    const api = window.ComprasDatosAPI;
    if (!api) return;

    const listaEl = document.getElementById("lista_catalogo");
    const contadorEl = document.getElementById("contador_catalogo");
    const busquedaEl = document.getElementById("busqueda");
    const tipoEl = document.getElementById("tipo_filtro");
    const formulario = document.getElementById("formulario_nuevo_item");
    const selectProveedor = document.getElementById("proveedor_item");
    const datalistPuc = document.getElementById("lista_puc_catalogo");

    let temporizador = null;

    function mostrarMensaje(texto) {
        if (!listaEl) return;
        listaEl.replaceChildren();
        const li = document.createElement("li");
        li.className = "tarjeta_proveedor";
        const info = document.createElement("div");
        info.className = "informacion_tarjeta_proveedor";
        const p = document.createElement("p");
        p.textContent = texto;
        info.appendChild(p);
        li.appendChild(info);
        listaEl.appendChild(li);
    }

    function formatearTasaIva(montoIva) {
        if (montoIva === null || montoIva === undefined || montoIva === "") return "0%";
        const num = Number(montoIva);
        if (!Number.isFinite(num)) return "0%";
        const pct = num <= 1 && num > 0 ? num * 100 : num;
        return `${Number(pct.toFixed(2))}%`;
    }

    function renderizarItems(items) {
        if (!listaEl) return;
        listaEl.replaceChildren();
        if (contadorEl) contadorEl.textContent = String(items.length);

        if (!items.length) {
            mostrarMensaje("No se encontraron productos ni servicios en la base de datos.");
            return;
        }

        items.forEach(item => {
            const li = document.createElement("li");
            li.className = "tarjeta_proveedor";

            const info = document.createElement("div");
            info.className = "informacion_tarjeta_proveedor";

            const h3 = document.createElement("h3");
            h3.className = "nombre_proveedor";
            h3.textContent = item.nombre_pro_ser;

            const pCod = document.createElement("p");
            pCod.textContent = `Código: ${item.id_codigo_item} · Proveedor: ${item.nombre_empresa_proveedor || item.proveedor_documento}`;

            const pPuc = document.createElement("p");
            const textoPuc = item.subcuenta
                ? `${item.codigo_cuenta || item.subcuenta.slice(0, 4)} / ${item.subcuenta}${item.descripcion_subcuenta ? " - " + item.descripcion_subcuenta : ""}`
                : "Sin subcuenta";
            pPuc.textContent = `PUC: ${textoPuc} · IVA: ${formatearTasaIva(item.monto_iva)}`;

            const pPrecio = document.createElement("p");
            pPrecio.textContent = `Precio de compra: ${api.formatearCOP(item.precio_compra)}`;

            info.append(h3, pCod, pPuc, pPrecio);

            const valores = document.createElement("div");
            valores.className = "valores_tarjeta_proveedor";

            const tipo = document.createElement("p");
            tipo.className = "tipo_proveedor";
            tipo.textContent = item.tipo;

            const btn = document.createElement("button");
            btn.type = "button";
            btn.className = "btn_detalle_proveedor";
            btn.textContent = "Ver detalle";
            btn.addEventListener("click", () => {
                window.alert(
                    `Código: ${item.id_codigo_item}\n` +
                    `Nombre: ${item.nombre_pro_ser}\n` +
                    `Tipo: ${item.tipo}\n` +
                    `Descripción: ${item.descripcion_pro_ser || "—"}\n` +
                    `Proveedor: ${item.nombre_empresa_proveedor || ""} (${item.proveedor_documento})\n` +
                    `Cuenta / Subcuenta PUC: ${item.codigo_cuenta || "—"} / ${item.subcuenta || "—"}\n` +
                    `Precio compra: ${api.formatearCOP(item.precio_compra)}\n` +
                    `IVA: ${formatearTasaIva(item.monto_iva)}`
                );
            });

            valores.append(tipo, btn);
            li.append(info, valores);
            listaEl.appendChild(li);
        });
    }

    async function cargarCatalogo() {
        try {
            const res = await api.peticion("/productos-servicios", {
                parametros: {
                    nit_empresa: api.obtenerNitEmpresaActiva(),
                    tipo: tipoEl?.value || "",
                    busqueda: busquedaEl?.value || "",
                    limite: 100
                }
            });
            renderizarItems(Array.isArray(res.items) ? res.items : []);
        } catch (error) {
            if (contadorEl) contadorEl.textContent = "0";
            mostrarMensaje(`No fue posible conectar con la base de datos (${error.message}). Verifique que router.php (:8001) y los microservicios Python estén activos.`);
        }
    }

    async function cargarAuxiliaresFormulario() {
        if (selectProveedor) {
            try {
                const resProv = await api.peticion("/proveedores", {
                    parametros: {
                        nit_empresa: api.obtenerNitEmpresaActiva(),
                        estado: "ACTIVO",
                        limite: 100
                    }
                });
                const lista = Array.isArray(resProv.proveedores) ? resProv.proveedores : [];
                selectProveedor.replaceChildren();
                const optBase = document.createElement("option");
                optBase.value = "";
                optBase.textContent = "Seleccionar proveedor activo";
                selectProveedor.appendChild(optBase);
                lista.forEach(p => {
                    const opt = document.createElement("option");
                    opt.value = p.numero_documento;
                    opt.textContent = `${p.nombre_empresa_proveedor} (${p.numero_documento})`;
                    selectProveedor.appendChild(opt);
                });
            } catch (error) {
                console.warn("No se pudieron cargar proveedores:", error.message);
            }
        }
        if (datalistPuc) {
            try {
                const resPuc = await api.peticion("/productos-servicios/puc", { parametros: { limite: 200 } });
                datalistPuc.replaceChildren();
                (resPuc.subcuentas || []).forEach(sc => {
                    const opt = document.createElement("option");
                    opt.value = sc.cod_subcuenta;
                    opt.label = `${sc.cod_cuenta} - ${sc.descripcion_subcuenta || ""}`;
                    datalistPuc.appendChild(opt);
                });
            } catch (error) {
                console.warn("No se pudieron cargar subcuentas PUC:", error.message);
            }
        }
    }

    formulario?.addEventListener("submit", async evento => {
        evento.preventDefault();
        if (!formulario.reportValidity()) return;

        const subcuenta = document.getElementById("subcuenta_item")?.value.trim() || null;
        const payload = {
            nit_empresa: api.obtenerNitEmpresaActiva() || undefined,
            id_codigo_item: document.getElementById("codigo_item")?.value.trim(),
            nombre_pro_ser: document.getElementById("nombre_item")?.value.trim(),
            tipo: document.getElementById("tipo_item")?.value || "PRODUCTO",
            descripcion_pro_ser: document.getElementById("descripcion_item")?.value.trim() || null,
            proveedor_documento: selectProveedor?.value || "",
            subcuenta,
            codigo_cuenta: subcuenta && subcuenta.length >= 4 ? subcuenta.slice(0, 4) : undefined,
            precio_compra: document.getElementById("precio_item")?.value || "0",
            monto_iva: document.getElementById("iva_item")?.value || "0"
        };

        try {
            await api.peticion("/productos-servicios", { metodo: "POST", datos: payload });
            formulario.reset();
            window.location.hash = "#historial_proveedores";
            await cargarCatalogo();
        } catch (error) {
            window.alert(`No se pudo guardar el ítem: ${error.message}`);
        }
    });

    function agendarRecarga() {
        clearTimeout(temporizador);
        temporizador = setTimeout(cargarCatalogo, 220);
    }

    busquedaEl?.addEventListener("input", agendarRecarga);
    tipoEl?.addEventListener("change", cargarCatalogo);

    document.addEventListener("DOMContentLoaded", async () => {
        await api.verificarSesion?.();
        cargarCatalogo();
        cargarAuxiliaresFormulario();
    });
})();
