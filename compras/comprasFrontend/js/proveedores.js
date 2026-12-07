(function () {
    "use strict";

    const api = window.ComprasDatosAPI;
    if (!api) return;

    const listaEl = document.getElementById("lista_proveedores");
    const contadorEl = document.getElementById("contador_proveedores");
    const busquedaEl = document.getElementById("busqueda");
    const ciudadFiltroEl = document.getElementById("ciudad");
    const datalistCiudades = document.getElementById("lista-ciudades");
    const formulario = document.getElementById("formulario_nuevo_proveedor");

    let ciudadesCatalogo = [];
    let temporizador = null;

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

    function renderizarProveedores(proveedores) {
        if (!listaEl) return;
        listaEl.replaceChildren();
        if (contadorEl) contadorEl.textContent = String(proveedores.length);

        if (!proveedores.length) {
            mostrarMensajeLista("No se encontraron proveedores en la base de datos.");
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

            const btn = document.createElement("button");
            btn.type = "button";
            btn.className = "btn_detalle_proveedor";
            btn.textContent = "Ver detalle";
            btn.addEventListener("click", () => {
                window.alert(
                    `Proveedor: ${prov.nombre_empresa_proveedor}\n` +
                    `Razón social: ${prov.razon_social_socidades}\n` +
                    `Documento: ${prov.tipo_documento} ${prov.numero_documento}\n` +
                    `Régimen: ${prov.regimen_fiscal_tributario}\n` +
                    `Ubicación: ${prov.direccion} - ${prov.ciudad}, ${prov.departamento}\n` +
                    `Correo: ${prov.email}\n` +
                    `Teléfono: ${prov.telefono}\n` +
                    `Representante: ${prov.nombre_representante_legal} (${prov.telefono_rprtte_legal})\n` +
                    `Banco: ${prov.nombre_banco || "—"} (${prov.tipo_cuenta || "—"} ${prov.numero_cuenta || ""})\n` +
                    `Estado: ${prov.estado_proveedor}`
                );
            });

            valores.append(estado, btn);
            li.append(info, valores);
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

    async function cargarProveedores() {
        const nit = api.obtenerNitEmpresaActiva();
        const ciudadTexto = (ciudadFiltroEl?.value || "").split(",")[0].trim();
        try {
            const res = await api.peticion("/proveedores", {
                parametros: {
                    nit_empresa: nit,
                    busqueda: busquedaEl?.value || "",
                    ciudad: ciudadTexto,
                    limite: 100
                }
            });
            renderizarProveedores(Array.isArray(res.proveedores) ? res.proveedores : []);
        } catch (error) {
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

    formulario?.addEventListener("submit", async evento => {
        evento.preventDefault();
        if (!formulario.reportValidity()) return;

        const razonSocial = document.getElementById("razon_social")?.value.trim() || "";
        const nombreComercial = document.getElementById("nombre_comercial")?.value.trim() || razonSocial;
        const ubicacion = resolverCiudadDepartamento(document.getElementById("ciudad_proveedor")?.value);
        const nombreBanco = document.getElementById("banco_proveedor")?.value.trim() || null;

        const payload = {
            nit_empresa: api.obtenerNitEmpresaActiva() || undefined,
            tipo_documento: (document.getElementById("tipo_documento")?.value || "NIT").toUpperCase(),
            numero_documento: document.getElementById("documento_proveedor")?.value.trim(),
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

        try {
            await api.peticion("/proveedores", { metodo: "POST", datos: payload });
            formulario.reset();
            window.location.hash = "#historial_proveedores";
            await cargarProveedores();
        } catch (error) {
            window.alert(`No se pudo registrar el proveedor: ${error.message}`);
        }
    });

    function agendarRecarga() {
        clearTimeout(temporizador);
        temporizador = setTimeout(cargarProveedores, 220);
    }

    busquedaEl?.addEventListener("input", agendarRecarga);
    ciudadFiltroEl?.addEventListener("input", agendarRecarga);

    document.addEventListener("DOMContentLoaded", () => {
        cargarCiudades();
        cargarProveedores();
    });
})();
