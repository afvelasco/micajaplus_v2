(function () {
    "use strict";

    const api = window.ComprasDatosAPI;
    if (!api) return;

    const listaEl = document.getElementById("lista_proveedores");
    const contadorEl = document.getElementById("contador_proveedores");
    const busquedaEl = document.getElementById("busqueda");
    const tipoFiltroEl = document.getElementById("tipo_filtro");
    const ciudadFiltroEl = document.getElementById("ciudad");
    const datalistCiudades = document.getElementById("lista-ciudades");
    const formulario = document.getElementById("formulario_nuevo_proveedor");
    const tituloForm = document.querySelector("#registro_nuevo_proveedor h2");
    const btnGuardar = document.getElementById("btn_guardar_proveedor");
    const btnNuevoProveedor = document.querySelector('#portada_proveedores a[href="#nuevo_proveedor"]');

    let ciudadesCatalogo = [];
    let temporizador = null;
    let documentoEnEdicion = null;

    function mostrarMensajeLista(texto) {
        if (!listaEl) return;
        listaEl.replaceChildren();
        const li = document.createElement("li");
        li.className = "tarjeta_proveedor";
        const div = document.createElement("div");
        div.className = "informacion_tarjeta_proveedor";
        const p = document.createElement("p");
        p.textContent = texto;
        div.appendChild(p);
        li.appendChild(div);
        listaEl.appendChild(li);
    }

    function prepararModoCreacion() {
        documentoEnEdicion = null;
        formulario?.reset();
        const docInput = document.getElementById("documento_proveedor");
        const pucInput = document.getElementById("puc_proveedor");
        if (docInput) docInput.readOnly = false;
        if (pucInput) pucInput.required = true;
        if (tituloForm) tituloForm.textContent = "Nuevo proveedor";
        if (btnGuardar) btnGuardar.textContent = "Guardar proveedor";
    }

    function abrirModoEdicion(prov) {
        if (typeof api.esContador === "function" && !api.esContador()) {
            window.alert("Solo el rol CONTADOR está autorizado para editar proveedores.");
            return;
        }
        documentoEnEdicion = prov.numero_documento;
        if (tituloForm) tituloForm.textContent = `Editar proveedor (${prov.numero_documento})`;
        if (btnGuardar) btnGuardar.textContent = "Actualizar proveedor";

        const pucInput = document.getElementById("puc_proveedor");
        if (pucInput) {
            pucInput.required = false;
            if (!pucInput.value) pucInput.value = "05";
        }

        const setVal = (id, val) => {
            const el = document.getElementById(id);
            if (el) el.value = val ?? "";
        };

        setVal("razon_social", prov.razon_social_socidades);
        setVal("nombre_comercial", prov.nombre_empresa_proveedor);
        setVal("tipo_documento", (prov.tipo_documento || "NIT").toLowerCase());
        setVal("documento_proveedor", prov.numero_documento);
        const docInput = document.getElementById("documento_proveedor");
        if (docInput) docInput.readOnly = true;

        setVal("regimen_tributario", prov.regimen_fiscal_tributario || "ORDINARIO");
        setVal("correo_proveedor", prov.email);
        setVal("telefono_proveedor", prov.telefono);
        setVal("ciudad_proveedor", `${prov.ciudad}, ${prov.departamento}`);
        setVal("direccion_proveedor", prov.direccion);
        setVal("nombre_representante", prov.nombre_representante_legal);
        setVal("telefono_representante", prov.telefono_rprtte_legal);
        setVal("banco_proveedor", prov.nombre_banco || "");
        setVal("tipo_cuenta", (prov.tipo_cuenta || "").toLowerCase());
        setVal("numero_cuenta", prov.numero_cuenta || "");
        setVal("nombre_titular", prov.titular_cuenta || "");

        window.location.hash = "#nuevo_proveedor";
    }

    async function alternarEstadoProveedor(prov) {
        if (typeof api.esContador === "function" && !api.esContador()) {
            window.alert("Solo el rol CONTADOR está autorizado para activar o desactivar proveedores.");
            return;
        }
        const nuevoEstado = prov.estado_proveedor === "ACTIVO" ? "INACTIVO" : "ACTIVO";
        const accion = nuevoEstado === "INACTIVO" ? "desactivar" : "activar";
        if (!window.confirm(`¿Deseas ${accion} al proveedor ${prov.nombre_empresa_proveedor}?`)) return;

        try {
            await api.peticion(`/proveedores/${encodeURIComponent(prov.numero_documento)}/estado`, {
                metodo: "PATCH",
                datos: { estado_proveedor: nuevoEstado }
            });
            await cargarProveedores();
        } catch (error) {
            window.alert(`No se pudo cambiar el estado: ${error.message}`);
        }
    }

    function abrirDetalleProveedor(prov) {
        const setTexto = (id, valor) => {
            const el = document.getElementById(id);
            if (el) el.textContent = valor ?? "—";
        };

        setTexto("detalle_nombre_proveedor", prov.nombre_empresa_proveedor || prov.razon_social_socidades);
        setTexto("detalle_razon_social_proveedor", prov.razon_social_socidades);
        setTexto("detalle_documento_proveedor", `${prov.tipo_documento || "NIT"} ${prov.numero_documento}`);
        setTexto("detalle_regimen_proveedor", prov.regimen_fiscal_tributario);
        setTexto("detalle_estado_proveedor", prov.estado_proveedor);
        setTexto("detalle_direccion_proveedor", prov.direccion);
        setTexto("detalle_ciudad_proveedor", `${prov.ciudad || ""}${prov.departamento ? `, ${prov.departamento}` : ""}`);
        setTexto("detalle_correo_proveedor", prov.email);
        setTexto("detalle_telefono_proveedor", prov.telefono);
        setTexto("detalle_representante_proveedor", prov.nombre_representante_legal);
        setTexto("detalle_telefono_representante", prov.telefono_rprtte_legal);
        setTexto("detalle_banco_proveedor", prov.nombre_banco);
        setTexto("detalle_cuenta_proveedor", prov.numero_cuenta);

        const btnCorreo = document.getElementById("detalle_contactar_proveedor");
        if (btnCorreo) {
            btnCorreo.onclick = () => {
                if (!prov.email) {
                    window.alert("Este proveedor no tiene correo registrado.");
                    return;
                }
                window.location.href = `mailto:${prov.email}?subject=Contacto comercial - ${encodeURIComponent(prov.nombre_empresa_proveedor || prov.razon_social_socidades || "Proveedor")}`;
            };
        }

        const seccionLista = document.getElementById("historial_proveedores");
        const filtros = document.getElementById("panel_filtros");
        const encabezado = document.getElementById("portada_proveedores");
        const detalle = document.getElementById("detalle_proveedor");
        if (filtros) filtros.hidden = true;
        if (encabezado) encabezado.hidden = true;
        if (seccionLista) seccionLista.hidden = true;
        if (detalle) detalle.hidden = false;
        window.location.hash = "detalle_proveedor";
        window.scrollTo(0, 0);
    }

    function renderizarProveedores(proveedores) {
        if (!listaEl) return;
        listaEl.replaceChildren();
        if (contadorEl) contadorEl.textContent = String(proveedores.length);

        if (!proveedores.length) {
            mostrarMensajeLista("No se encontraron proveedores para los filtros seleccionados.");
            return;
        }

        proveedores.forEach(prov => {
            const li = document.createElement("li");
            li.className = "tarjeta_proveedor";

            const info = document.createElement("div");
            info.className = "informacion_tarjeta_proveedor";

            const h3 = document.createElement("h3");
            h3.className = "nombre_proveedor";
            h3.textContent = prov.nombre_empresa_proveedor || prov.razon_social_socidades;

            const pDoc = document.createElement("p");
            pDoc.innerHTML = `${prov.tipo_documento || "NIT"}: <span class="nit_proveedor"></span>`;
            pDoc.querySelector(".nit_proveedor").textContent = prov.numero_documento;

            const pCiudad = document.createElement("p");
            pCiudad.innerHTML = `Ciudad: <span class="ciudad_proveedor"></span>`;
            pCiudad.querySelector(".ciudad_proveedor").textContent = `${prov.ciudad}, ${prov.departamento}`;

            const pTel = document.createElement("p");
            pTel.innerHTML = `Teléfono: <span class="telefono_proveedor"></span>`;
            pTel.querySelector(".telefono_proveedor").textContent = prov.telefono || "—";

            info.append(h3, pDoc, pCiudad, pTel);

            const valores = document.createElement("div");
            valores.className = "valores_tarjeta_proveedor";

            const estado = document.createElement("p");
            estado.className = "tipo_proveedor";
            estado.textContent = prov.estado_proveedor || "ACTIVO";

            const acciones = document.createElement("div");
            acciones.className = "acciones_proveedor";

            const puedeAdministrar = typeof api.esContador === "function" ? api.esContador() : false;

            if (puedeAdministrar) {
                const btnEditar = document.createElement("button");
                btnEditar.type = "button";
                btnEditar.className = "btn_accion_secundaria";
                btnEditar.textContent = "Editar";
                btnEditar.addEventListener("click", evento => {
                    evento.stopPropagation();
                    abrirModoEdicion(prov);
                });

                const btnEstado = document.createElement("button");
                btnEstado.type = "button";
                btnEstado.className = "btn_accion_secundaria";
                btnEstado.textContent = prov.estado_proveedor === "ACTIVO" ? "Desactivar" : "Activar";
                btnEstado.addEventListener("click", evento => {
                    evento.stopPropagation();
                    alternarEstadoProveedor(prov);
                });

                acciones.append(btnEditar, btnEstado);
            }

            const btn = document.createElement("button");
            btn.type = "button";
            btn.className = "btn_detalle_proveedor";
            btn.textContent = "Ver detalle";
            btn.addEventListener("click", evento => {
                evento.stopPropagation();
                abrirDetalleProveedor(prov);
            });

            acciones.append(btn);
            valores.append(estado, acciones);
            li.append(info, valores);
            li.addEventListener("click", () => abrirDetalleProveedor(prov));
            li.addEventListener("keydown", evento => {
                if (evento.key === "Enter" || evento.key === " ") abrirDetalleProveedor(prov);
            });
            li.tabIndex = 0;
            li.setAttribute("role", "button");
            listaEl.appendChild(li);
        });
    }

    async function cargarCiudades() {
        if (!datalistCiudades) return;
        try {
            const res = await api.peticion("/proveedores/ciudades", { parametros: { limite: 1200 } });
            ciudadesCatalogo = Array.isArray(res.ciudades) ? res.ciudades : [];
            datalistCiudades.replaceChildren();
            ciudadesCatalogo.forEach(item => {
                const option = document.createElement("option");
                option.value = `${item.ciudad}, ${item.departamento}`;
                datalistCiudades.appendChild(option);
            });
        } catch (error) {
            console.warn("No se pudo cargar el catalogo DANE:", error.message);
        }
    }

    let ultimaConsulta = 0;
    async function cargarProveedores() {
        const consulta = ++ultimaConsulta;
        const nit = api.obtenerNitEmpresaActiva();
        const ciudadTexto = (ciudadFiltroEl?.value || "").split(",")[0].trim();
        const tipoVal = (tipoFiltroEl.querySelector("input:checked")?.value || "").toUpperCase();

        try {
            const res = await api.peticion("/proveedores", {
                parametros: {
                    nit_empresa: nit,
                    busqueda: busquedaEl?.value || "",
                    ciudad: ciudadTexto,
                    tipo: tipoVal && tipoVal !== "TODOS" ? tipoVal : "",
                    limite: 200
                }
            });
            if (consulta !== ultimaConsulta) return;
            renderizarProveedores(Array.isArray(res.proveedores) ? res.proveedores : []);
        } catch (error) {
            if (consulta !== ultimaConsulta) return;
            if (contadorEl) contadorEl.textContent = "0";
            mostrarMensajeLista(`No fue posible conectar con la base de datos (${error.message}). Verifique que router.php (:8001) y los microservicios Python estén activos.`);
        }
    }

    function resolverCiudadDepartamento(texto) {
        const limpio = String(texto || "").trim();
        if (limpio.includes(",")) {
            const [c, ...resto] = limpio.split(",");
            const ciudad = c.trim();
            const departamento = resto.join(",").trim();
            const coincidencia = ciudadesCatalogo.find(
                x => x.ciudad.toLowerCase() === ciudad.toLowerCase() &&
                     x.departamento.toLowerCase() === departamento.toLowerCase()
            );
            if (coincidencia) return coincidencia;
            return { ciudad, departamento, codigo_dane: null };
        }
        const coincidencia = ciudadesCatalogo.find(
            x => x.ciudad.toLowerCase() === limpio.toLowerCase()
        );
        if (coincidencia) return coincidencia;
        return { ciudad: limpio, departamento: "Valle del Cauca", codigo_dane: null };
    }

    btnNuevoProveedor?.addEventListener("click", () => {
        prepararModoCreacion();
    });

    formulario?.addEventListener("submit", async evento => {
        evento.preventDefault();
        if (!formulario.reportValidity()) return;

        const razonSocial = document.getElementById("razon_social")?.value.trim() || "";
        const nombreComercial = document.getElementById("nombre_comercial")?.value.trim() || razonSocial;
        const ubicacion = resolverCiudadDepartamento(document.getElementById("ciudad_proveedor")?.value);
        const nombreBanco = document.getElementById("banco_proveedor")?.value.trim() || null;

        const camposComunes = {
            tipo_documento: (document.getElementById("tipo_documento")?.value || "NIT").toUpperCase(),
            nombre_empresa_proveedor: nombreComercial,
            razon_social_socidades: razonSocial,
            regimen_fiscal_tributario: (document.getElementById("regimen_tributario")?.value || "ORDINARIO").toUpperCase(),
            pais: "Colombia",
            departamento: ubicacion.departamento,
            ciudad: ubicacion.ciudad,
            codigo_dane: ubicacion.codigo_dane,
            direccion: document.getElementById("direccion_proveedor")?.value.trim() || "Dirección registrada",
            telefono: document.getElementById("telefono_proveedor")?.value.trim(),
            email: document.getElementById("correo_proveedor")?.value.trim(),
            tipo_entidad_pago: nombreBanco ? "BANCO" : null,
            nombre_banco: nombreBanco,
            tipo_cuenta: (document.getElementById("tipo_cuenta")?.value || "").toUpperCase() || null,
            numero_cuenta: document.getElementById("numero_cuenta")?.value.trim() || null,
            titular_cuenta: document.getElementById("nombre_titular")?.value.trim() || null,
            nombre_representante_legal: document.getElementById("nombre_representante")?.value.trim() || razonSocial,
            telefono_rprtte_legal: document.getElementById("telefono_representante")?.value.trim()
        };

        if (btnGuardar?.disabled) return;
        const textoOriginal = btnGuardar?.textContent || "Guardar proveedor";
        if (btnGuardar) {
            btnGuardar.disabled = true;
            btnGuardar.textContent = "Guardando...";
        }
        try {
            if (documentoEnEdicion) {
                if (typeof api.esContador === "function" && !api.esContador()) {
                    throw new Error("Solo el rol CONTADOR está autorizado para editar proveedores.");
                }
                await api.peticion(`/proveedores/${encodeURIComponent(documentoEnEdicion)}`, {
                    metodo: "PATCH",
                    datos: camposComunes
                });
            } else {
                const alta = await api.peticion("/proveedores", {
                    metodo: "POST",
                    datos: {
                        ...camposComunes,
                        nit_empresa: api.obtenerNitEmpresaActiva() || undefined,
                        numero_documento: document.getElementById("documento_proveedor")?.value.trim()
                    }
                });
                if (window.frameElement?.id === "registro_compra") {
                    window.frameElement.dispatchEvent(new CustomEvent("registrado", {
                        detail: { ...camposComunes, numero_documento: alta.numero_documento }
                    }));
                    return;
                }
            }
            prepararModoCreacion();
            window.location.hash = "#historial_proveedores";
            await cargarProveedores();
        } catch (error) {
            window.alert(`No se pudo guardar el proveedor: ${error.message}`);
        } finally {
            if (btnGuardar) {
                btnGuardar.disabled = false;
                btnGuardar.textContent = textoOriginal;
            }
        }
    });

    function agendarRecarga() {
        clearTimeout(temporizador);
        temporizador = setTimeout(cargarProveedores, 220);
    }

    busquedaEl?.addEventListener("input", agendarRecarga);
    tipoFiltroEl?.addEventListener("change", cargarProveedores);
    ciudadFiltroEl?.addEventListener("input", agendarRecarga);

    document.getElementById("volver_historial_proveedor")?.addEventListener("click", () => {
        window.location.hash = "historial_proveedores";
        const filtros = document.getElementById("panel_filtros");
        const encabezado = document.getElementById("portada_proveedores");
        const seccionLista = document.getElementById("historial_proveedores");
        const detalle = document.getElementById("detalle_proveedor");
        if (filtros) filtros.hidden = false;
        if (encabezado) encabezado.hidden = false;
        if (seccionLista) seccionLista.hidden = false;
        if (detalle) detalle.hidden = true;
    });

    document.addEventListener("DOMContentLoaded", async () => {
        const sesionOk = await api.verificarSesion?.();
        if (sesionOk === false) return;
        cargarCiudades();
        cargarProveedores();
    });
})();
