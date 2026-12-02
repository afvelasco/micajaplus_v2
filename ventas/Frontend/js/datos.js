(function () {
    "use strict";

    // api.js debe cargarse ANTES que este archivo para exponer window.AppAPI.
    const API = window.AppAPI;
    const IVA = 0.19;

    // Respaldo temporal para registros creados antes de conectar la base de datos.
    const keys = {
        clients: "screenVentas.clients.v1",
        items: "screenVentas.items.v1",
        sales: "screenVentas.sales.v1"
    };
    const legacyDataVersion = "screenVentas.emptyMockData.v1";
    if (localStorage.getItem(legacyDataVersion) !== "cleared") {
        Object.keys(keys).forEach(function (collection) {
            localStorage.removeItem(keys[collection]);
        });
        localStorage.setItem(legacyDataVersion, "cleared");
    }

    const emptyRecords = [];

    function readCollection(collection, seed) {
        const saved = localStorage.getItem(keys[collection]);
        if (saved === null) {
            localStorage.setItem(keys[collection], JSON.stringify(seed));
            return seed.slice();
        }
        try {
            const value = JSON.parse(saved);
            return Array.isArray(value) ? value : seed.slice();
        } catch (e) {
            return seed.slice();
        }
    }

    function writeCollection(collection, records) {
        localStorage.setItem(keys[collection], JSON.stringify(records));
    }

    function createRepository(collection, seed, idField) {
        return {
            list: function () { return readCollection(collection, seed); },
            get: function (id) { return this.list().find(function (r) { return String(r[idField]) === String(id); }) || null; },
            save: function (record) {
                const records = this.list();
                const index = records.findIndex(function (e) { return String(e[idField]) === String(record[idField]); });
                if (index < 0) records.unshift(record);
                else records[index] = record;
                writeCollection(collection, records);
                return record;
            }
        };
    }

    const fallbackRepos = {
        clients: createRepository("clients", emptyRecords, "id"),
        items: createRepository("items", emptyRecords, "id"),
        sales: createRepository("sales", emptyRecords, "id")
    };

    function debounce(fn, wait) {
        let timer = null;
        return function () {
            const args = arguments;
            window.clearTimeout(timer);
            timer = window.setTimeout(function () { fn.apply(null, args); }, wait);
        };
    }

    function id(prefix) {
        return prefix + "-" + Date.now().toString(36) + Math.random().toString(36).slice(2, 7);
    }

    function formatMoney(value) {
        return "$ " + Math.round(Number(value) || 0).toLocaleString("es-CO");
    }

    function escapeHTML(value) {
        return String(value == null ? "" : value).replace(/[&<>"']/g, function (character) {
            return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[character];
        });
    }

    function rightArrowSvg() {
        return '<svg class="icono-flecha" width="24" height="24" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="M9.62012 18.25L15.8701 12L9.62012 5.75" stroke="#323544" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>';
    }

    function trashSvg() {
        return '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="M14.7223 12.7585C14.7426 12.3448 14.4237 11.9929 14.01 11.9726C13.5963 11.9522 13.2444 12.2711 13.2241 12.6848L12.9999 17.2415C12.9796 17.6552 13.2985 18.0071 13.7122 18.0274C14.1259 18.0478 14.4778 17.7289 14.4981 17.3152L14.7223 12.7585Z" fill="#323544"/><path d="M9.98802 11.9726C9.5743 11.9929 9.25542 12.3448 9.27577 12.7585L9.49993 17.3152C9.52028 17.7289 9.87216 18.0478 10.2859 18.0274C10.6996 18.0071 11.0185 17.6552 10.9981 17.2415L10.774 12.6848C10.7536 12.2711 10.4017 11.9522 9.98802 11.9726Z" fill="#323544"/><path fill-rule="evenodd" clip-rule="evenodd" d="M10.249 2C9.00638 2 7.99902 3.00736 7.99902 4.25V5H5.5C4.25736 5 3.25 6.00736 3.25 7.25C3.25 8.28958 3.95503 9.16449 4.91303 9.42267L5.54076 19.8848C5.61205 21.0729 6.59642 22 7.78672 22H16.2113C17.4016 22 18.386 21.0729 18.4573 19.8848L19.085 9.42267C20.043 9.16449 20.748 8.28958 20.748 7.25C20.748 6.00736 19.7407 5 18.498 5H15.999V4.25C15.999 3.00736 14.9917 2 13.749 2H10.249ZM14.499 5V4.25C14.499 3.83579 14.1632 3.5 13.749 3.5H10.249C9.83481 3.5 9.49902 3.83579 9.49902 4.25V5H14.499ZM5.5 6.5C5.08579 6.5 4.75 6.83579 4.75 7.25C4.75 7.66421 5.08579 8 5.5 8H18.498C18.9123 8 19.248 7.66421 19.248 7.25C19.248 6.83579 18.9123 6.5 18.498 6.5H5.5ZM6.42037 9.5H17.5777L16.96 19.7949C16.9362 20.191 16.6081 20.5 16.2113 20.5H7.78672C7.38995 20.5 7.06183 20.191 7.03807 19.7949L6.42037 9.5Z" fill="#323544"/></svg>';
    }

    function dateLabel(value) {
        if (!value) return "—";
        const clean = String(value).slice(0, 10);
        return new Date(clean + "T12:00:00").toLocaleDateString("es-CO", { day: "2-digit", month: "short", year: "numeric" });
    }

    function totals(sale) {
        if (typeof sale.total === "number" && !sale.lines) {
            const subtotal = sale.total / (1 + IVA);
            return { subtotal: subtotal, tax: sale.total - subtotal, total: sale.total };
        }
        const subtotal = (sale.lines || []).reduce(function (sum, line) { return sum + line.quantity * line.unitPrice; }, 0);
        const tax = subtotal * IVA;
        return { subtotal: subtotal, tax: tax, total: subtotal + tax };
    }

    function showError(error) {
        console.error(error);
        window.alert((error && error.message) || "Ocurrió un error al guardar o cargar la información.");
    }

    function setText(element, value) {
        if (element) element.textContent = value == null || value === "" ? "—" : value;
    }

    function showEmptyState(container, title, description) {
        const state = document.createElement("div");
        state.className = "estado-vacio contenedor";
        state.setAttribute("role", "status");
        const heading = document.createElement("strong");
        heading.textContent = title;
        const message = document.createElement("p");
        message.textContent = description;
        state.appendChild(heading);
        state.appendChild(message);
        container.appendChild(state);
    }

    function clientType(client) {
        return client.type === "NIT" ? "Empresa" : "Persona";
    }

    function clientStatus(client) {
        return client.status === "Inactivo" ? "Inactivo" : "Activo";
    }

    function labeledValues(container) {
        const values = {};
        if (!container) return values;
        container.querySelectorAll("#contenedor-principal section > div:nth-child(2) > div, #contenedor-principal section > dl > div").forEach(function (block) {
            const label = block.querySelector("label, dt");
            const value = block.querySelector("p, dd");
            if (label && value) values[label.textContent.trim().toLocaleUpperCase()] = value;
        });
        return values;
    }

    function createDialog(title, bodyContent, submitLabel, onSubmit) {
        const dialog = document.createElement("dialog");
        dialog.id = "dialogo-edicion";
        dialog.innerHTML = '<form method="dialog"><h2>' + escapeHTML(title) + '</h2>' + bodyContent +
            '<div id="acciones-dialogo" class="acciones-dialogo"><button id="cancelar-dialogo" class="boton-cancelar-dialogo" value="cancel">Cancelar</button><button id="guardar-dialogo" type="button" class="boton-guardar-dialogo" data-confirm>' +
            escapeHTML(submitLabel) + '</button></div></form>';
        document.body.appendChild(dialog);
        dialog.querySelector("[data-confirm]").addEventListener("click", async function () {
            if ((await onSubmit(dialog)) !== false) dialog.close();
        });
        dialog.addEventListener("close", function () { dialog.remove(); });
        dialog.showModal();
        return dialog;
    }

    function editInput(label, name, value, type, attributes) {
        return '<label class="campo-edicion">' + escapeHTML(label) + '<input type="' + escapeHTML(type || "text") +
            '" name="' + escapeHTML(name) + '" value="' + escapeHTML(value) + '"' + (attributes || "") + '></label>';
    }

    function editTextarea(label, name, value) {
        return '<label class="campo-edicion">' + escapeHTML(label) + '<textarea name="' + escapeHTML(name) + '">' +
            escapeHTML(value) + '</textarea></label>';
    }

    function createSearchDialog(options) {
        const dialog = document.createElement("dialog");
        dialog.id = "dialogo-buscador";
        dialog.innerHTML =
            '<form method="dialog">' +
                '<div id="cabecera-buscador">' +
                    '<div><h2>' + escapeHTML(options.title) + '</h2><p>' + escapeHTML(options.description) + '</p></div>' +
                    '<button id="cerrar-buscador" type="submit" value="cancel" aria-label="Cerrar">&times;</button>' +
                '</div>' +
                '<div id="campo-busqueda-buscador">' +
                    '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M17.2587 17.2593L21.2488 21.2494M19.75 11.2486C19.75 15.9419 15.9444 19.7465 11.25 19.7465C6.55558 19.7465 2.75 15.9419 2.75 11.2486C2.75 6.55528 6.55558 2.75061 11.25 2.75061C15.9444 2.75061 19.75 6.55528 19.75 11.2486Z" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>' +
                    '<input type="search" autocomplete="off" placeholder="' + escapeHTML(options.placeholder) + '" aria-label="' + escapeHTML(options.placeholder) + '">' +
                '</div>' +
                '<div id="estado-buscador" role="status">Cargando...</div>' +
                '<div id="lista-buscador" role="list"></div>' +
                (options.quantity ? '<div id="cantidad-buscador-contenedor"><label for="cantidad-buscador">Cantidad</label><input id="cantidad-buscador" type="number" min="1" value="1"></div>' : '') +
                '<div id="acciones-buscador"><button id="cancelar-buscador" type="submit" value="cancel">Cancelar</button><button id="confirmar-buscador" type="button" disabled>' + escapeHTML(options.confirmLabel) + '</button></div>' +
            '</form>';
        document.body.appendChild(dialog);

        const searchInput = dialog.querySelector("#campo-busqueda-buscador input");
        const list = dialog.querySelector("#lista-buscador");
        const status = dialog.querySelector("#estado-buscador");
        const confirmButton = dialog.querySelector("#confirmar-buscador");
        let selected = null;
        let requestVersion = 0;

        async function load() {
            const version = ++requestVersion;
            status.textContent = "Buscando...";
            status.hidden = false;
            list.innerHTML = "";
            try {
                const results = await options.search(searchInput.value.trim());
                if (version !== requestVersion) return;
                if (!results || !results.length) {
                    status.textContent = "No se encontraron resultados.";
                    status.hidden = false;
                    selected = null;
                    confirmButton.disabled = true;
                    return;
                }
                status.hidden = true;
                list.innerHTML = results.map(function (record, index) {
                    const card = options.renderCard(record);
                    return '<button type="button" class="resultado-buscador" aria-pressed="false" role="listitem" data-index="' + index + '">' + card + '</button>';
                }).join("");
                list.querySelectorAll(".resultado-buscador").forEach(function (card, index) {
                    card.addEventListener("click", function () {
                        list.querySelectorAll(".resultado-buscador").forEach(function (entry) { entry.classList.remove("seleccionado"); });
                        card.classList.add("seleccionado");
                        list.querySelectorAll(".resultado-buscador").forEach(function (entry) {
                            entry.setAttribute("aria-pressed", String(entry === card));
                        });
                        selected = results[index];
                        confirmButton.disabled = false;
                    });
                });
            } catch (error) {
                if (version !== requestVersion) return;
                status.textContent = error.message || "No fue posible realizar la búsqueda.";
                status.hidden = false;
                selected = null;
                confirmButton.disabled = true;
            }
        }

        let timer = null;
        searchInput.addEventListener("input", function () {
            window.clearTimeout(timer);
            timer = window.setTimeout(load, 180);
        });
        confirmButton.addEventListener("click", function () {
            if (!selected) return;
            if (options.onConfirm(selected, dialog) !== false) dialog.close();
        });
        dialog.addEventListener("close", function () {
            window.clearTimeout(timer);
            dialog.remove();
        });
        dialog.showModal();
        searchInput.focus();
        load();
    }

    // ===== CLIENTES (ms-02 PHP con respaldo local si está apagado) =====
    async function fetchClientsList(opts) {
        if (API && API.clients) {
            try {
                return await API.clients.list(opts);
            } catch (err) {
                console.warn("[Mi Caja] ms-02 clientes no disponible, usando datos locales:", err.message);
            }
        }
        return fallbackRepos.clients.list();
    }

    async function renderClients() {
        const list = document.querySelector("#lista-clientes");
        if (!list) return;
        const search = document.querySelector("#busqueda-clientes input");
        const selectedType = document.querySelector('#filtro-clientes button[aria-pressed="true"]');
        const selectedStatus = document.querySelector('#filtro-estado-clientes button[aria-pressed="true"]');
        const query = search ? search.value.trim().toLocaleLowerCase() : "";
        const typeFilter = selectedType ? selectedType.textContent.trim() : "Todos";
        const statusFilter = selectedStatus ? selectedStatus.textContent.trim() : "Activos";

        const rawClients = await fetchClientsList({ status: statusFilter, term: query });
        const clients = rawClients.filter(function (client) {
            const matchesQuery = [client.name, client.identification, client.email, client.phone].join(" ").toLocaleLowerCase().includes(query);
            const matchesType = typeFilter === "Todos" || clientType(client) === typeFilter;
            const status = clientStatus(client);
            const matchesStatus = statusFilter === "Todos" ||
                (statusFilter === "Activos" && status === "Activo") ||
                (statusFilter === "Inactivos" && status === "Inactivo");
            return matchesQuery && matchesType && matchesStatus;
        });

        list.innerHTML = "";
        if (!clients.length) {
            const hasRecords = rawClients.length > 0;
            showEmptyState(
                list,
                hasRecords ? "No se encontraron clientes" : "Aún no hay registros",
                hasRecords
                    ? "Prueba con otros filtros o términos de búsqueda."
                    : "Los clientes aparecerán aquí cuando estén disponibles desde la base de datos."
            );
        } else {
            clients.forEach(function (client) {
                const docKey = client.identification || client.id;
                const card = document.createElement("article");
                card.dataset.clientId = docKey;
                card.tabIndex = 0;
                card.setAttribute("role", "link");
                const inactiveBadge = clientStatus(client) === "Inactivo" ? '<span data-client-status="inactivo">Inactivo</span>' : "";
                card.innerHTML = '<div><div><h4>' + escapeHTML(client.name) + '</h4><span>' + clientType(client) + '</span>' + inactiveBadge + '</div>' +
                    '<p>' + escapeHTML(client.type + " " + client.identification) + '</p><p>' + escapeHTML([client.city, client.department].filter(Boolean).join(", ")) + '</p></div>' +
                    '<div><span>' + escapeHTML(client.phone || "Sin teléfono") + '</span>' + rightArrowSvg() + '</div>';
                list.appendChild(card);
            });
        }
        const count = document.querySelector("#encabezado-lista > div:first-child span");
        setText(count, clients.length + (clients.length === 1 ? " registro" : " registros"));
    }

    async function renderClientDetail() {
        const clientId = new URLSearchParams(location.search).get("cliente");
        if (!clientId) return;
        let client = null;
        let remoteAvailable = false;
        if (API && API.clients) {
            try {
                client = await API.clients.get(clientId);
                remoteAvailable = true;
            } catch (err) {
                console.warn("[Mi Caja] ms-02 detalle no disponible, buscando local:", err.message);
            }
        }
        if (!client) client = fallbackRepos.clients.get(clientId);
        if (!client) {
            const error = new Error("No se encontró el cliente solicitado.");
            console.error(error);
            const message = document.querySelector("#encabezado-pagina p");
            setText(message, error.message);
            if (message) message.setAttribute("role", "status");
            return;
        }

        const docKey = client.identification || client.id;
        setText(document.querySelector("#encabezado-pagina h2"), client.name);
        setText(document.querySelector("#encabezado-pagina p"), clientType(client) + " · " + client.type + " " + client.identification);
        const values = labeledValues(document);
        const replacements = {
            "TIPO DE IDENTIFICACIÓN": client.type,
            "NÚMERO DE IDENTIFICACIÓN": client.identification,
            "NOMBRE DEL CLIENTE": client.name,
            "RAZÓN SOCIAL (SOCIEDADES)": client.legalName,
            "RÉGIMEN FISCAL O TRIBUTARIO": client.taxRegime,
            "PAÍS": client.country,
            "DEPARTAMENTO": client.department,
            "CIUDAD": client.city,
            "DIRECCIÓN": client.address,
            "TELÉFONO DEL CLIENTE": client.phone,
            "EMAIL": client.email,
            "REPRESENTANTE LEGAL": client.legalRepresentative,
            "TELÉFONO DEL REPRESENTANTE LEGAL": client.representativePhone
        };
        Object.keys(replacements).forEach(function (label) { setText(values[label], replacements[label]); });

        const statusButton = document.querySelector("#cambiar-estado-cliente");
        const statusLabel = document.querySelector("#estado-cliente-detalle");
        function updateStatusControls() {
            const status = clientStatus(client);
            setText(statusLabel, status);
            if (statusLabel) statusLabel.dataset.status = status === "Inactivo" ? "inactivo" : "activo";
            setText(statusButton, status === "Activo" ? "Inhabilitar" : "Activar");
        }
        updateStatusControls();

        if (statusButton) statusButton.addEventListener("click", async function () {
            const updatedStatus = clientStatus(client) === "Activo" ? "Inactivo" : "Activo";
            try {
                if (API && API.clients && remoteAvailable) {
                    await API.clients.setStatus(docKey, updatedStatus);
                } else {
                    fallbackRepos.clients.save(Object.assign({}, client, { id: docKey, status: updatedStatus }));
                }
                client.status = updatedStatus;
                updateStatusControls();
            } catch (error) {
                fallbackRepos.clients.save(Object.assign({}, client, { id: docKey, status: updatedStatus }));
                client.status = updatedStatus;
                updateStatusControls();
                console.warn("[Mi Caja] Cambio de estado guardado en respaldo local:", error.message);
            }
        });

        const editButton = document.querySelector("#editar-cliente");
        if (editButton) editButton.addEventListener("click", function () {
            createDialog("Editar datos de contacto",
                '<div id="campos-edicion" class="campos-edicion">' +
                    editInput("Correo electrónico", "email", client.email, "email") +
                    editInput("Teléfono del cliente", "phone", client.phone, "tel") +
                    editTextarea("Dirección", "address", client.address) +
                    editInput("Representante legal", "legalRepresentative", client.legalRepresentative, "text") +
                    editInput("Teléfono del representante", "representativePhone", client.representativePhone, "tel") +
                '</div>', "Guardar cambios", async function (dialog) {
                    const form = dialog.querySelector("form");
                    if (!form.reportValidity()) return false;
                    const updatedClient = Object.assign({}, client, {
                        id: docKey,
                        identification: docKey,
                        email: form.elements.email.value.trim(),
                        phone: form.elements.phone.value.trim(),
                        address: form.elements.address.value.trim(),
                        legalRepresentative: form.elements.legalRepresentative.value.trim(),
                        representativePhone: form.elements.representativePhone.value.trim()
                    });
                    try {
                        if (API && API.clients && remoteAvailable) {
                            await API.clients.update(updatedClient);
                        } else {
                            fallbackRepos.clients.save(updatedClient);
                        }
                        Object.assign(client, updatedClient);
                        setText(values["DIRECCIÓN"], client.address);
                        setText(values["TELÉFONO DEL CLIENTE"], client.phone);
                        setText(values.EMAIL, client.email);
                        setText(values["REPRESENTANTE LEGAL"], client.legalRepresentative);
                        setText(values["TELÉFONO DEL REPRESENTANTE LEGAL"], client.representativePhone);
                    } catch (error) {
                        fallbackRepos.clients.save(updatedClient);
                        Object.assign(client, updatedClient);
                        setText(values["DIRECCIÓN"], client.address);
                        setText(values["TELÉFONO DEL CLIENTE"], client.phone);
                        setText(values.EMAIL, client.email);
                        setText(values["REPRESENTANTE LEGAL"], client.legalRepresentative);
                        setText(values["TELÉFONO DEL REPRESENTANTE LEGAL"], client.representativePhone);
                        console.warn("[Mi Caja] Cambios guardados en respaldo local:", error.message);
                    }
                });
        });
    }

    function readFieldByNameOrIndex(form, names, fallbackIndex) {
        for (let i = 0; i < names.length; i += 1) {
            const el = form.elements.namedItem(names[i]);
            if (el && typeof el.value === "string") return el.value.trim();
        }
        const inputs = form.querySelectorAll("input");
        return inputs[fallbackIndex] ? inputs[fallbackIndex].value.trim() : "";
    }

    function setUpClientForm() {
        const form = document.querySelector("#formulario-cliente");
        if (!form) return;
        const inputs = form.querySelectorAll("input");
        [0, 1, 3, 4, 5, 6, 7, 8, 9].forEach(function (index) {
            if (inputs[index]) inputs[index].required = true;
        });
        const email = Array.from(inputs).find(function (input) { return input.type === "email"; });
        if (email) email.required = true;
        form.querySelectorAll("section:first-child > div:last-child > div:first-child button").forEach(function (button) {
            button.addEventListener("click", function () {
                form.querySelectorAll("section:first-child > div:last-child > div:first-child button").forEach(function (option) {
                    option.setAttribute("aria-pressed", String(option === button));
                });
            });
        });
        form.addEventListener("submit", async function (event) {
            event.preventDefault();
            const typeBtn = form.querySelector('section:first-child > div:last-child > div:first-child button[aria-pressed="true"]');
            const identification = readFieldByNameOrIndex(form, ["numero_identificacion", "identification"], 0);
            const name = readFieldByNameOrIndex(form, ["nombre_cliente", "name"], 1);
            const legalName = readFieldByNameOrIndex(form, ["razon_social_sociedades", "legalName"], 2);
            const taxRegime = readFieldByNameOrIndex(form, ["regimen_fiscal_tributario", "taxRegime"], 3);
            const country = readFieldByNameOrIndex(form, ["pais", "country"], 4);
            const department = readFieldByNameOrIndex(form, ["departamento", "department"], 5);
            const city = readFieldByNameOrIndex(form, ["ciudad", "city"], 6);
            const address = readFieldByNameOrIndex(form, ["direccion", "address"], 7);
            const phone = readFieldByNameOrIndex(form, ["telefono_cliente", "phone"], 8);
            const emailVal = readFieldByNameOrIndex(form, ["email"], 9);
            const legalRepresentative = readFieldByNameOrIndex(form, ["representante_legal", "legalRepresentative"], 10);
            const representativePhone = readFieldByNameOrIndex(form, ["telefono_representante_legal", "representativePhone"], 11);

            const client = {
                id: identification,
                type: typeBtn ? typeBtn.textContent.trim() : "NIT",
                identification: identification,
                name: name,
                legalName: legalName,
                taxRegime: taxRegime,
                country: country,
                department: department,
                city: city,
                address: address,
                phone: phone,
                status: "Activo",
                email: emailVal,
                legalRepresentative: legalRepresentative,
                representativePhone: representativePhone
            };
            try {
                if (API && API.clients) {
                    await API.clients.create(client);
                } else {
                    fallbackRepos.clients.save(client);
                }
                window.alert("Cliente guardado correctamente.");
                location.href = "clientes.html";
            } catch (error) { showError(error); }
        });
    }

    // ===== VENTAS Y FACTURAS (ms-04 / ms-05 con respaldo local) =====
    async function renderSales() {
        const list = document.querySelector("#lista-ventas");
        if (!list) return;
        const search = document.querySelector("#busqueda-venta input");
        const selectedPayment = document.querySelector('#filtro-pago button[aria-pressed="true"]');
        const payment = selectedPayment ? selectedPayment.textContent.trim() : "Todas";
        const startDate = document.querySelector("#fecha-desde");
        const endDate = document.querySelector("#fecha-hasta");
        const from = startDate ? startDate.value : "";
        const through = endDate ? endDate.value : "";
        const query = search ? search.value.trim().toLocaleLowerCase() : "";

        let sales = null;
        if (API && API.sales) {
            try {
                sales = await API.sales.list({ from: from, through: through });
            } catch (err) {
                console.warn("[Mi Caja] ms-04 ventas no disponible, usando datos locales:", err.message);
            }
        }
        if (!sales) {
            sales = fallbackRepos.sales.list().map(function (s) {
                const c = fallbackRepos.clients.get(s.customerId);
                return Object.assign({}, s, {
                    customerName: s.customerName || (c ? c.name : "Cliente"),
                    total: totals(s).total
                });
            });
        }

        const hasRecords = sales.length > 0;
        sales = sales.filter(function (sale) {
            const matchSearch = [sale.id, sale.customerName || "", sale.customerId || ""].join(" ").toLocaleLowerCase().includes(query);
            const normalizedPayment = String(sale.payment || "").toUpperCase();
            const paymentUpper = payment.toUpperCase();
            const matchPayment = paymentUpper === "TODAS" ||
                normalizedPayment === paymentUpper ||
                (paymentUpper === "CRÉDITO" && normalizedPayment === "CREDITO");
            const matchDate = (!from || String(sale.date).slice(0, 10) >= from) && (!through || String(sale.date).slice(0, 10) <= through);
            return matchSearch && matchPayment && matchDate;
        });

        list.innerHTML = "";
        if (!sales.length) {
            showEmptyState(
                list,
                hasRecords ? "No se encontraron ventas" : "Aún no hay registros",
                hasRecords
                    ? "Prueba con otros filtros o términos de búsqueda."
                    : "Las ventas aparecerán aquí cuando estén disponibles desde la base de datos."
            );
        } else {
            sales.forEach(function (sale) {
                const totalAmount = typeof sale.total === "number" ? sale.total : totals(sale).total;
                const card = document.createElement("a");
                card.href = "facturas.html?factura=" + encodeURIComponent(sale.id);
                card.setAttribute("aria-label", "Ver factura " + sale.id);
                card.innerHTML = '<div>' + escapeHTML(sale.id) + '</div><div><h3>' + escapeHTML(sale.customerName || "Cliente") +
                    '</h3><p>' + escapeHTML(sale.customerId || "") + '</p></div><div><span>FECHA</span><strong>' +
                    escapeHTML(dateLabel(sale.date)) + '</strong></div><div><span>' + escapeHTML(sale.payment) +
                    '</span><strong>' + formatMoney(totalAmount) + '</strong></div><div>' + rightArrowSvg() + '</div>';
                const paymentBadge = card.children[3].querySelector("span");
                const pUpper = String(sale.payment || "").toUpperCase();
                if (paymentBadge) paymentBadge.dataset.payment = pUpper === "CREDITO" || pUpper === "CRÉDITO" ? "credito" : pUpper === "CONTADO" ? "contado" : "";
                list.appendChild(card);
            });
        }
        setText(document.querySelector("#encabezado-listado > div:first-child p"), sales.length + " documentos encontrados");
        setText(document.querySelector("#encabezado-listado > div:last-child strong"), formatMoney(sales.reduce(function (sum, s) {
            return sum + (typeof s.total === "number" ? s.total : totals(s).total);
        }, 0)));
    }

    async function renderInvoice() {
        if (!document.querySelector("#titulo-factura")) return;
        const invoiceId = new URLSearchParams(location.search).get("factura");
        const status = document.querySelector("#encabezado-pagina p");
        function showInvoiceEmpty(message) {
            setText(status, message);
            if (status) status.setAttribute("role", "status");
        }
        if (!invoiceId) {
            showInvoiceEmpty("Aún no hay registros. La información se cargará desde la base de datos cuando esté disponible.");
            return;
        }
        let sale = null;
        if (API && API.sales) {
            try {
                sale = await API.sales.get(invoiceId);
            } catch (err) {
                console.warn("[Mi Caja] ms-05 reportes no disponible, buscando local:", err.message);
            }
        }
        if (!sale) {
            const localSale = fallbackRepos.sales.get(invoiceId);
            if (localSale) {
                const c = fallbackRepos.clients.get(localSale.customerId) || { type: "", identification: "", name: "Cliente", email: "", address: "" };
                const sumsLocal = totals(localSale);
                sale = Object.assign({}, localSale, {
                    client: c,
                    subtotal: sumsLocal.subtotal,
                    tax: sumsLocal.tax,
                    total: sumsLocal.total
                });
            }
        }
        if (!sale) {
            showInvoiceEmpty("No se encontró la factura solicitada. La información se cargará desde la base de datos cuando esté disponible.");
            return;
        }

        const client = sale.client || { type: "", identification: "", name: "", email: "", address: "" };
        document.title = "Factura " + sale.id + " - Mi Caja PLUS";
        setText(document.querySelector("#titulo-factura"), "Factura " + sale.id);
        setText(document.querySelector("#subtitulo-factura"), "Venta realizada / Factura " + sale.id);
        setText(document.querySelector("#identificacion-cliente"), (client.type + " " + client.identification).trim());
        setText(document.querySelector("#nombre-cliente"), client.name);
        setText(document.querySelector("#datos-contacto-cliente p"), client.email);
        setText(document.querySelector("#direccion-cliente p"), client.address);
        setText(document.querySelector("#fecha-factura"), dateLabel(sale.date));
        setText(document.querySelector("#forma-pago"), sale.payment);
        setText(document.querySelector("#estado-pago"), sale.payment);

        const isCredit = String(sale.payment || "").toUpperCase() === "CREDITO" || String(sale.payment || "").toUpperCase() === "CRÉDITO";
        const dueDateBlock = document.querySelector("#fecha-limite-factura");
        if (dueDateBlock) dueDateBlock.hidden = !isCredit || !sale.dueDate;
        if (sale.dueDate) setText(document.querySelector("#valor-fecha-limite"), dateLabel(sale.dueDate));

        const tbody = document.querySelector("#tarjeta-productos tbody");
        if (tbody) {
            tbody.innerHTML = "";
            (sale.lines || []).forEach(function (line) {
                const row = document.createElement("tr");
                row.innerHTML = '<td data-label="Código">' + escapeHTML(line.code) +
                    '</td><td data-label="Artículo">' + escapeHTML(line.name) +
                    '</td><td data-label="Cantidad">' + line.quantity +
                    '</td><td data-label="Precio sin IVA">' + formatMoney(line.unitPrice) +
                    '</td><td data-label="Precio con IVA">' + formatMoney(line.unitPrice * (1 + IVA)) +
                    '</td><td data-label="Subtotal">' + formatMoney(line.unitPrice * line.quantity * (1 + IVA)) + '</td>';
                tbody.appendChild(row);
            });
        }
        const rows = document.querySelectorAll("#tarjeta-resumen > div:nth-child(2) > div:last-child > div > span:last-child");
        setText(rows[0], formatMoney(sale.subtotal));
        setText(rows[1], formatMoney(sale.tax));
        setText(document.querySelector("#total-factura"), formatMoney(sale.total));
    }

    function setUpSaleForm() {
        const addButton = document.querySelector("#agregar-articulo");
        const confirmButton = document.querySelector("#generar-venta");
        if (!addButton || !confirmButton) return;

        const customerIdInput = document.querySelector("#seccion-cliente > div:nth-child(2) > div:first-child input");
        const customerNameInput = document.querySelector("#seccion-cliente > div:nth-child(2) > div:nth-child(2) input");
        customerIdInput.readOnly = true;
        customerNameInput.readOnly = true;
        customerIdInput.value = "";
        customerNameInput.value = "";
        let selectedClient = null;

        const paymentOptions = document.querySelectorAll('input[name="forma-pago"]');
        const creditDateField = document.querySelector("#campo-fecha-limite");
        const creditDateInput = document.querySelector("#fecha-limite-credito");
        const emissionDate = document.querySelector("#fecha-emision");
        if (emissionDate) emissionDate.textContent = new Date().toLocaleDateString("es-CO");

        const now = new Date();
        const today = now.getFullYear() + "-" + String(now.getMonth() + 1).padStart(2, "0") + "-" + String(now.getDate()).padStart(2, "0");
        creditDateInput.min = today;

        function updateCreditDateAvailability() {
            const val = String(document.querySelector('input[name="forma-pago"]:checked').value || "").toUpperCase();
            const isCredit = val === "CREDITO" || val === "CRÉDITO";
            creditDateField.hidden = !isCredit;
            creditDateInput.disabled = !isCredit;
            creditDateInput.required = isCredit;
            if (!isCredit) creditDateInput.value = "";
        }
        paymentOptions.forEach(function (option) { option.addEventListener("change", updateCreditDateAvailability); });
        updateCreditDateAvailability();

        let lines = [];

        const customerButton = document.querySelector("#seccion-cliente > div:nth-child(2) > div:first-child button");
        if (customerButton) customerButton.addEventListener("click", function () {
            createSearchDialog({
                title: "Buscar cliente",
                description: "Busca por nombre, identificación o correo.",
                placeholder: "Nombre o número de identificación",
                confirmLabel: "Seleccionar",
                search: function (query) { return window.ScreenVentasAPI.searchClients(query); },
                renderCard: function (client) {
                    return '<div class="resultado-datos"><strong>' + escapeHTML(client.name) + '</strong><span>' + escapeHTML(client.type + " " + client.identification) + '</span><small>' + escapeHTML([client.city, client.department].filter(Boolean).join(", ")) + '</small></div>';
                },
                onConfirm: function (client) {
                    selectedClient = client;
                    const docKey = selectedClient.identification || selectedClient.id;
                    customerIdInput.value = docKey;
                    customerIdInput.dataset.clientId = docKey;
                    customerNameInput.value = selectedClient.name;
                    renderAccountingEntry();
                }
            });
        });

        addButton.addEventListener("click", function () {
            createSearchDialog({
                title: "Buscar producto o servicio",
                description: "Selecciona un artículo activo del catálogo (ms-03).",
                placeholder: "Código, nombre o tipo",
                confirmLabel: "Agregar",
                quantity: true,
                search: function (query) { return window.ScreenVentasAPI.searchItems(query); },
                renderCard: function (item) {
                    const salePrice = item.price * (1 - (item.discount || 0) / 100);
                    return '<div class="resultado-datos"><strong>' + escapeHTML(item.name) + '</strong><span>' + escapeHTML(item.code + " · " + item.type) + '</span></div><strong class="resultado-precio">' + escapeHTML(formatMoney(salePrice)) + '</strong>';
                },
                onConfirm: function (item, dialog) {
                    const quantity = Number(dialog.querySelector("#cantidad-buscador").value);
                    if (!item || quantity < 1) return false;
                    const discountRate = (item.discount || 0) / 100;
                    lines.push({
                        code: item.code,
                        name: item.name,
                        subaccount: item.subaccount || "",
                        accountName: item.accountName || "",
                        quantity: quantity,
                        unitPrice: item.price * (1 - discountRate),
                        discountRate: discountRate
                    });
                    renderSaleLines();
                }
            });
        });

        function renderSaleLines() {
            const tbody = document.querySelector("#seccion-productos tbody");
            tbody.innerHTML = "";
            lines.forEach(function (line, index) {
                const row = document.createElement("tr");
                const pucAccount = [line.subaccount, line.accountName].filter(Boolean).join(" · ") || "—";
                row.innerHTML = '<td data-label="Código">' + escapeHTML(line.code) +
                    '</td><td data-label="Artículo">' + escapeHTML(line.name) +
                    '</td><td data-label="Cuenta PUC">' + escapeHTML(pucAccount) +
                    '</td><td data-label="Cantidad">' + line.quantity +
                    '</td><td data-label="Precio sin IVA">' + formatMoney(line.unitPrice) +
                    '</td><td data-label="Precio con IVA">' + formatMoney(line.unitPrice * (1 + IVA)) +
                    '</td><td data-label="Subtotal">' + formatMoney(line.unitPrice * line.quantity * (1 + IVA)) +
                    '</td><td data-label="Quitar"><button type="button" data-remove-line="' + index + '" aria-label="Quitar artículo">' + trashSvg() + '</button></td>';
                tbody.appendChild(row);
            });
            updateSaleTotals();
            const subtitle = document.querySelector("#seccion-productos > header p");
            setText(subtitle, lines.length + (lines.length === 1 ? " línea añadida al documento" : " líneas añadidas al documento"));
            renderAccountingEntry();
        }

        function updateSaleTotals() {
            const sum = totals({ lines: lines });
            const rows = document.querySelectorAll("#seccion-resumen > footer > div:first-child > div > span:last-child");
            setText(rows[0], formatMoney(sum.subtotal));
            setText(rows[1], formatMoney(sum.tax));
            setText(rows[2], formatMoney(sum.total));
        }

        function renderAccountingEntry() {
            const tbody = document.querySelector("#lineas-asiento-contable");
            const footer = document.querySelector("#totales-asiento-contable");
            tbody.innerHTML = "";

            if (!selectedClient || !lines.length) {
                const row = document.createElement("tr");
                row.className = "estado-asiento";
                row.innerHTML = '<td colspan="4">Selecciona un cliente y agrega productos para construir el asiento.</td>';
                tbody.appendChild(row);
                footer.hidden = true;
                return;
            }

            function appendRow(code, account, debit, credit) {
                const row = document.createElement("tr");
                [
                    ["Código", code],
                    ["Cuenta", account],
                    ["Debe", debit],
                    ["Haber", credit]
                ].forEach(function (field) {
                    const cell = document.createElement("td");
                    cell.dataset.label = field[0];
                    cell.textContent = field[1];
                    row.appendChild(cell);
                });
                tbody.appendChild(row);
            }

            function accountAmount(value) {
                return Math.round(Number(value) || 0).toLocaleString("es-CO");
            }

            const saleTotals = totals({ lines: lines });
            const customerIdentification = selectedClient.identification || selectedClient.id;
            const receivable = Math.round(saleTotals.total);
            const accounts = [];

            lines.forEach(function (line) {
                const code = line.subaccount || "Por asignar";
                const account = line.accountName || line.name;
                const existing = accounts.find(function (entry) {
                    return entry.code === code && entry.account === account;
                });
                const amount = Number(line.unitPrice) * Number(line.quantity);
                if (existing) existing.amount += amount;
                else accounts.push({ code: code, account: account, amount: amount });
            });

            appendRow(
                "Por asignar",
                "Cliente: " + selectedClient.name + " · ID " + customerIdentification,
                accountAmount(receivable),
                "—"
            );

            const productCredits = accounts.reduce(function (sum, entry) {
                return sum + Math.round(entry.amount);
            }, 0);
            accounts.forEach(function (entry) {
                appendRow(entry.code, entry.account, "—", accountAmount(entry.amount));
            });

            const taxCredit = receivable - productCredits;
            if (taxCredit > 0) {
                appendRow("Por asignar", "IVA generado (19%)", "—", accountAmount(taxCredit));
            }

            const totalsRow = footer.querySelector("tr");
            totalsRow.cells[1].textContent = accountAmount(receivable);
            totalsRow.cells[2].textContent = accountAmount(productCredits + Math.max(0, taxCredit));
            footer.hidden = false;
        }

        document.querySelector("#seccion-productos tbody").addEventListener("click", function (event) {
            const remove = event.target.closest("[data-remove-line]");
            if (!remove) return;
            lines.splice(Number(remove.dataset.removeLine), 1);
            renderSaleLines();
        });

        confirmButton.addEventListener("click", async function (event) {
            event.preventDefault();
            if (!selectedClient) {
                window.alert("Selecciona un cliente antes de generar la venta.");
                return;
            }
            if (!lines.length) {
                window.alert("Agrega al menos un producto o servicio.");
                return;
            }
            const paymentOption = document.querySelector('input[name="forma-pago"]:checked');
            const payUpper = String(paymentOption.value || "").toUpperCase();
            const isCredit = payUpper === "CREDITO" || payUpper === "CRÉDITO";
            if (isCredit && (!creditDateInput.value || creditDateInput.value < today)) {
                window.alert("Selecciona una fecha límite de crédito válida.");
                creditDateInput.focus();
                return;
            }
            const docKey = selectedClient.identification || selectedClient.id;
            const methodField = document.querySelector("#medio-pago");
            const payload = {
                customerId: docKey,
                payment: isCredit ? "CREDITO" : "CONTADO",
                paymentMethod: methodField ? methodField.value : "EFECTIVO",
                dueDate: isCredit ? creditDateInput.value : today,
                ivaRate: IVA,
                lines: lines
            };
            try {
                let saleId;
                if (API && API.sales) {
                    const res = await API.sales.register(payload);
                    saleId = res.id;
                } else {
                    saleId = id("FV");
                    fallbackRepos.sales.save({
                        id: saleId,
                        customerId: docKey,
                        customerName: selectedClient.name,
                        date: today,
                        payment: payload.payment,
                        dueDate: isCredit ? creditDateInput.value : null,
                        lines: lines.slice()
                    });
                }
                location.href = "facturas.html?factura=" + encodeURIComponent(saleId);
            } catch (error) { showError(error); }
        });

        renderSaleLines();
    }

    function bindListControls() {
        const clientSearch = document.querySelector("#busqueda-clientes input");
        if (clientSearch) clientSearch.addEventListener("input", debounce(renderClients, 250));
        document.querySelectorAll("#filtro-clientes, #filtro-estado-clientes").forEach(function (group) {
            const buttons = group.querySelectorAll(".btn-pestana");
            buttons.forEach(function (button) {
                button.addEventListener("click", function () {
                    buttons.forEach(function (entry) {
                        const active = entry === button;
                        entry.classList.toggle("activo", active);
                        entry.setAttribute("aria-pressed", String(active));
                    });
                    renderClients();
                });
            });
        });
        const saleSearch = document.querySelector("#busqueda-venta input");
        if (saleSearch) saleSearch.addEventListener("input", debounce(renderSales, 250));
        const paymentButtons = document.querySelectorAll("#filtro-pago button");
        paymentButtons.forEach(function (button) {
            button.addEventListener("click", function () {
                paymentButtons.forEach(function (entry) {
                    const active = entry === button;
                    entry.classList.toggle("activo", active);
                    entry.setAttribute("aria-pressed", String(active));
                });
                renderSales();
            });
        });
        const startDate = document.querySelector("#fecha-desde");
        const endDate = document.querySelector("#fecha-hasta");
        const clearDatesButton = document.querySelector(".limpiar-fechas");
        if (startDate && endDate) {
            const now = new Date();
            const today = now.getFullYear() + "-" + String(now.getMonth() + 1).padStart(2, "0") + "-" + String(now.getDate()).padStart(2, "0");
            function updateDateConstraints() {
                startDate.max = endDate.value || today;
                endDate.min = startDate.value;
                endDate.max = today;
            }
            function handleDateChange(changedInput) {
                if (changedInput.value > today) changedInput.value = today;
                if (startDate.value && endDate.value && startDate.value > endDate.value) {
                    if (changedInput === startDate) endDate.value = startDate.value;
                    else startDate.value = endDate.value;
                }
                updateDateConstraints();
                renderSales();
            }
            startDate.addEventListener("change", function () { handleDateChange(startDate); });
            endDate.addEventListener("change", function () { handleDateChange(endDate); });
            if (clearDatesButton) {
                clearDatesButton.addEventListener("click", function () {
                    startDate.value = "";
                    endDate.value = "";
                    updateDateConstraints();
                    renderSales();
                });
            }
            updateDateConstraints();
        }
        document.querySelectorAll("#boton-imprimir, #imprimir-factura").forEach(function (button) {
            button.addEventListener("click", function () { window.print(); });
        });
    }

    function initialize() {
        try {
            renderClients();
            renderSales();
            renderClientDetail();
            renderInvoice();
            bindListControls();
            setUpClientForm();
            setUpSaleForm();
        } catch (error) {
            showError(error);
        }
    }

    window.AppData = {
        formatMoney: formatMoney
    };

    // Punto de integración conectado a AppAPI (con respaldo local si el microservicio está apagado).
    window.ScreenVentasAPI = {
        searchClients: async function (query) {
            const normalized = String(query || "").trim().toLocaleLowerCase();
            const list = await fetchClientsList({ status: "Activo", term: normalized });
            return list.filter(function (client) {
                return clientStatus(client) === "Activo" &&
                    [client.name, client.type, client.identification, client.email, client.city, client.department]
                        .filter(Boolean).join(" ").toLocaleLowerCase().includes(normalized);
            });
        },
        searchItems: async function (query) {
            const normalized = String(query || "").trim().toLocaleLowerCase();
            if (API && API.items) {
                try {
                    return await API.items.search(query);
                } catch (err) {
                    console.warn("[Mi Caja] ms-03 catálogo no disponible, usando datos locales:", err.message);
                }
            }
            return fallbackRepos.items.list().filter(function (item) {
                return item.status === "Activo" && [item.code, item.name, item.type]
                    .filter(Boolean).join(" ").toLocaleLowerCase().includes(normalized);
            });
        }
    };

    document.addEventListener("DOMContentLoaded", initialize);
}());