(function () {
    "use strict";

    // api.js debe cargarse ANTES que este archivo para exponer window.AppAPI.
    const API = window.AppAPI;

    function debounce(fn, wait) {
        let timer = null;
        return function () {
            const args = arguments;
            window.clearTimeout(timer);
            timer = window.setTimeout(function () { fn.apply(null, args); }, wait);
        };
    }

    function formatMoney(value) {
        return "$ " + Math.round(Number(value) || 0).toLocaleString("es-CO");
    }

    function formatPercent(rate) {
        return (Number(rate || 0) * 100).toLocaleString("es-CO", { maximumFractionDigits: 4 }) + "%";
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
        if (!sale.lines) {
            const subtotal = Number(sale.subtotal || sale.total || 0);
            const tax = Number(sale.tax || sale.valor_iva || 0);
            const total = Number(sale.total || subtotal + tax);
            return { subtotal: subtotal, tax: tax, total: total };
        }
        const subtotal = sale.lines.reduce(function (sum, line) {
            return sum + Number(line.subtotal != null ? line.subtotal : line.quantity * line.unitPrice);
        }, 0);
        const tax = sale.lines.reduce(function (sum, line) {
            const lineSubtotal = Number(line.subtotal != null ? line.subtotal : line.quantity * line.unitPrice);
            return sum + Number(line.taxAmount != null ? line.taxAmount : lineSubtotal * Number(line.ivaRate || 0));
        }, 0);
        return { subtotal: subtotal, tax: tax, total: subtotal + tax };
    }

    function showError(error) {
        console.error(error);
        window.alert((error && error.message) || "Ocurrió un error al comunicarse con el servidor.");
    }

    function setText(element, value) {
        if (element) element.textContent = value == null || value === "" ? "—" : value;
    }

    function showEmptyState(container, title, description) {
        const state = document.createElement("div");
        state.className = "estado-vacio contenedor";
        state.setAttribute("role", "status");
        if (title) {
            const heading = document.createElement("strong");
            heading.textContent = title;
            state.appendChild(heading);
        }
        const message = document.createElement("p");
        message.textContent = description;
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

    // ===== CLIENTES =====
    async function renderClients() {
        const list = document.querySelector("#lista-clientes");
        if (!list) return;
        const search = document.querySelector("#busqueda-clientes input");
        const selectedType = document.querySelector('#filtro-clientes button[aria-pressed="true"]');
        const selectedStatus = document.querySelector('#filtro-estado-clientes button[aria-pressed="true"]');
        const query = search ? search.value.trim().toLocaleLowerCase() : "";
        const typeFilter = selectedType ? selectedType.textContent.trim() : "Todos";
        const statusFilter = selectedStatus ? selectedStatus.textContent.trim() : "Activos";

        let rawClients = [];
        try {
            rawClients = await API.clients.list({ status: statusFilter, term: query });
        } catch (error) {
            list.innerHTML = "";
            if (error && error.status === 403) {
                console.error("Error al consultar clientes", error);
                showEmptyState(
                    list,
                    "",
                    "El directorio de clientes aparecerá aquí cuando se conecte la administración de clientes."
                );
                setText(document.querySelector("#encabezado-lista > div:first-child span"), "0 registros");
                return;
            }
            showEmptyState(
                list,
                "Error al consultar clientes",
                error.message || "No fue posible consultar los clientes."
            );
            setText(document.querySelector("#encabezado-lista > div:first-child span"), "0 registros");
            return;
        }

        list.innerHTML = "";
        const clients = rawClients.filter(function (client) {
            const matchesQuery = [client.name, client.identification, client.email, client.phone].join(" ").toLocaleLowerCase().includes(query);
            const matchesType = typeFilter === "Todos" || clientType(client) === typeFilter;
            const status = clientStatus(client);
            const matchesStatus = statusFilter === "Todos" ||
                (statusFilter === "Activos" && status === "Activo") ||
                (statusFilter === "Inactivos" && status === "Inactivo");
            return matchesQuery && matchesType && matchesStatus;
        });

        if (!clients.length) {
            const hasRecords = rawClients.length > 0;
            showEmptyState(
                list,
                hasRecords ? "No se encontraron clientes" : "",
                hasRecords
                    ? "Prueba con otros filtros o términos de búsqueda."
                    : "El directorio de clientes aparecerá aquí cuando se conecte la administración de clientes."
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
        try {
            client = await API.clients.get(clientId);
        } catch (error) {
            const message = document.querySelector("#encabezado-pagina p");
            setText(message, error.message || "No fue posible consultar el cliente.");
            if (message) message.setAttribute("role", "status");
            return;
        }

        if (!client) {
            const message = document.querySelector("#encabezado-pagina p");
            setText(message, "No se encontró el cliente solicitado.");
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
                await API.clients.setStatus(docKey, updatedStatus);
                client.status = updatedStatus;
                updateStatusControls();
            } catch (error) {
                showError(error);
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
                        await API.clients.update(updatedClient);
                        Object.assign(client, updatedClient);
                        setText(values["DIRECCIÓN"], client.address);
                        setText(values["TELÉFONO DEL CLIENTE"], client.phone);
                        setText(values.EMAIL, client.email);
                        setText(values["REPRESENTANTE LEGAL"], client.legalRepresentative);
                        setText(values["TELÉFONO DEL REPRESENTANTE LEGAL"], client.representativePhone);
                    } catch (error) {
                        showError(error);
                        return false;
                    }
                });
        });
    }

    function readFieldByNameOrIndex(form, names, fallbackIndex) {
        for (let i = 0; i < names.length; i += 1) {
            const el = form.elements.namedItem(names[i]);
            if (el && typeof el.value === "string") return el.value.trim();
        }
        const fields = form.querySelectorAll("input, select, textarea");
        return fields[fallbackIndex] ? fields[fallbackIndex].value.trim() : "";
    }

    function setClientLocationOptions(select, placeholder, values) {
        select.innerHTML = "";
        const prompt = document.createElement("option");
        prompt.value = "";
        prompt.textContent = placeholder;
        prompt.disabled = true;
        prompt.selected = true;
        select.appendChild(prompt);
        values.forEach(function (value) {
            const option = document.createElement("option");
            option.value = value;
            option.textContent = value;
            select.appendChild(option);
        });
    }

    async function setUpClientLocationFields(form) {
        const department = form.querySelector("#departamento-cliente");
        const city = form.querySelector("#ciudad-cliente");
        const status = form.querySelector("#aviso-ubicacion-cliente");
        if (!department || !city || !status) return;

        function setStatus(message) {
            status.textContent = message;
            status.hidden = !message;
        }

        setClientLocationOptions(department, "Cargando departamentos...", []);
        setClientLocationOptions(city, "Selecciona primero un departamento...", []);
        department.disabled = true;
        city.disabled = true;

        let cityRequest = 0;
        department.addEventListener("change", async function () {
            const selectedDepartment = department.value;
            const request = ++cityRequest;
            setStatus("");
            setClientLocationOptions(city, selectedDepartment ? "Cargando ciudades..." : "Selecciona primero un departamento...", []);
            city.disabled = true;
            if (!selectedDepartment) return;

            try {
                const cities = await API.locations.listCities(selectedDepartment);
                if (request !== cityRequest || selectedDepartment !== department.value) return;
                if (!cities.length) {
                    setClientLocationOptions(city, "No hay ciudades disponibles.", []);
                    setStatus("No se encontraron ciudades para el departamento seleccionado.");
                    return;
                }
                setClientLocationOptions(city, "Selecciona una ciudad...", cities);
                city.disabled = false;
            } catch (error) {
                if (request !== cityRequest) return;
                console.error("Error al consultar ciudades", error);
                setClientLocationOptions(city, "No se pudieron cargar las ciudades.", []);
                setStatus("No fue posible cargar las ciudades. Intenta de nuevo más tarde.");
            }
        });

        try {
            const departments = await API.locations.listDepartments();
            if (!departments.length) {
                throw new Error("La base de datos no devolvió departamentos.");
            }
            setClientLocationOptions(department, "Selecciona un departamento...", departments);
            department.disabled = false;
        } catch (error) {
            console.error("Error al consultar departamentos", error);
            setClientLocationOptions(department, "No se pudieron cargar los departamentos.", []);
            setStatus("No fue posible cargar los departamentos. Intenta de nuevo más tarde.");
        }
    }

    function setUpClientForm() {
        const form = document.querySelector("#formulario-cliente");
        if (!form) return;
        [
            "#numero-identificacion",
            "#nombre-cliente",
            "#regimen-tributario",
            "#pais-cliente",
            "#departamento-cliente",
            "#ciudad-cliente",
            "#direccion-cliente",
            "#telefono-cliente",
            "#email-cliente"
        ].forEach(function (selector) {
            const field = form.querySelector(selector);
            if (field) field.required = true;
        });
        setUpClientLocationFields(form);
        form.querySelectorAll("section:first-child > div:last-child > div:first-child button").forEach(function (button) {
            button.addEventListener("click", function () {
                form.querySelectorAll("section:first-child > div:last-child > div:first-child button").forEach(function (option) {
                    option.setAttribute("aria-pressed", String(option === button));
                });
            });
        });
        form.addEventListener("submit", async function (event) {
            event.preventDefault();
            const departmentField = form.querySelector("#departamento-cliente");
            const cityField = form.querySelector("#ciudad-cliente");
            if (!departmentField.value || !cityField.value) {
                const status = form.querySelector("#aviso-ubicacion-cliente");
                status.textContent = "Selecciona el departamento y la ciudad antes de guardar.";
                status.hidden = false;
                if (!departmentField.value && !departmentField.disabled) departmentField.focus();
                else if (!cityField.disabled) cityField.focus();
                return;
            }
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
                await API.clients.create(client);
                window.alert("Cliente guardado correctamente.");
                location.href = "clientes.html";
            } catch (error) {
                showError(error);
            }
        });
    }

    // ===== VENTAS Y FACTURAS =====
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

        list.innerHTML = "";
        let sales = [];
        try {
            sales = await API.sales.list({ from: from, through: through });
        } catch (error) {
            showEmptyState(
                list,
                "Error al consultar ventas",
                error.message || "No fue posible consultar las ventas."
            );
            setText(document.querySelector("#encabezado-listado > div:first-child p"), "0 documentos encontrados");
            setText(document.querySelector("#encabezado-listado > div:last-child strong"), formatMoney(0));
            return;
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
                card.dataset.saleId = sale.id;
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
        try {
            sale = await API.sales.get(invoiceId);
        } catch (error) {
            showInvoiceEmpty(error.message || "No fue posible consultar la factura en el servidor.");
            return;
        }

        if (!sale) {
            showInvoiceEmpty("No se encontró la factura solicitada.");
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
                    '</td><td data-label="IVA">' + formatPercent(line.ivaRate) +
                    '</td><td data-label="Precio con IVA">' + formatMoney(line.unitPrice * (1 + Number(line.ivaRate || 0))) +
                    '</td><td data-label="Subtotal">' + formatMoney(Number(line.subtotal) + Number(line.taxAmount)) + '</td>';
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
        let activeIvas = [];
        addButton.disabled = true;
        API.sales.getActiveIvas().then(function (ivas) {
            activeIvas = ivas;
            addButton.disabled = activeIvas.length === 0;
            if (!activeIvas.length) {
                showError(new Error("No hay tarifas de IVA activas y vigentes disponibles."));
            }
        }).catch(function (error) {
            addButton.disabled = true;
            showError(error);
        });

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
                description: "Selecciona un artículo activo del catálogo.",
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
                        discountRate: discountRate,
                        ivaId: "",
                        ivaName: "",
                        ivaRate: 0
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
                    '</td><td data-label="IVA"><select data-iva-line="' + index + '" aria-label="IVA para ' + escapeHTML(line.name) + '" required>' +
                        '<option value="">Seleccionar IVA</option>' +
                        activeIvas.map(function (iva) {
                            return '<option value="' + escapeHTML(iva.id) + '"' +
                                (line.ivaId === iva.id ? " selected" : "") + '>' +
                                escapeHTML(iva.name || "IVA") + " · " + formatPercent(iva.rate) + '</option>';
                        }).join("") +
                    '</select></td><td data-label="Precio con IVA">' + formatMoney(line.unitPrice * (1 + Number(line.ivaRate || 0))) +
                    '</td><td data-label="Subtotal">' + formatMoney(line.unitPrice * line.quantity * (1 + Number(line.ivaRate || 0))) +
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
            const ivaLabel = document.querySelector("#seccion-resumen > footer > div:first-child > div:nth-child(2) > span:first-child");
            setText(ivaLabel, "IVA según las tarifas seleccionadas");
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
                appendRow("Por asignar", "IVA generado según tarifas seleccionadas", "—", accountAmount(taxCredit));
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
        document.querySelector("#seccion-productos tbody").addEventListener("change", function (event) {
            const select = event.target.closest("[data-iva-line]");
            if (!select) return;
            const line = lines[Number(select.dataset.ivaLine)];
            const iva = activeIvas.find(function (item) { return item.id === select.value; });
            if (!line) return;
            line.ivaId = iva ? iva.id : "";
            line.ivaName = iva ? iva.name : "";
            line.ivaRate = iva ? iva.rate : 0;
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
            const missingIva = lines.findIndex(function (line) {
                return !activeIvas.some(function (iva) { return iva.id === line.ivaId; });
            });
            if (missingIva !== -1) {
                window.alert("Selecciona una tarifa de IVA activa para cada producto o servicio.");
                const selector = document.querySelector('[data-iva-line="' + missingIva + '"]');
                if (selector) selector.focus();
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
                lines: lines
            };
            try {
                const res = await API.sales.register(payload);
                const saleId = res.id;
                location.href = saleId
                    ? "facturas.html?factura=" + encodeURIComponent(saleId)
                    : "ventas.html";
            } catch (error) {
                showError(error);
            }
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

    function bindCatalogPriceRules() {
        const form = document.querySelector("#formulario-articulo");
        if (!form) return;

        const costInput = form.querySelector("#costo-articulo");
        const salePriceInput = form.querySelector("#precio-articulo");
        const discountInput = form.querySelector("#porcentaje-descuento");
        const discountHelp = form.querySelector("#ayuda-porcentaje-descuento");
        const discountGroup = form.querySelector(".catalogo-opciones-descuento");
        const totalOutput = form.querySelector("#total-articulo");
        const submitButton = form.querySelector('button[type="submit"]');
        const totalFormatter = new Intl.NumberFormat("es-CO", {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2
        });

        function updateCalculatedTotal() {
            if (!totalOutput || !salePriceInput || salePriceInput.value === "") {
                if (totalOutput) totalOutput.textContent = "Valor calculado";
                return;
            }

            const salePrice = salePriceInput.valueAsNumber;
            if (!Number.isFinite(salePrice)) {
                totalOutput.textContent = "Valor calculado";
                return;
            }

            const selectedDiscountOption =
                discountGroup && discountGroup.querySelector('button[aria-pressed="true"]');
            const appliesDiscount =
                selectedDiscountOption &&
                selectedDiscountOption.textContent.trim().toLowerCase() === "sí";
            const percentage = appliesDiscount && discountInput
                ? (Number(discountInput.value) || 0)
                : 0;
            const total = Math.round(
                (salePrice * (1 - percentage / 100) + Number.EPSILON) * 100
            ) / 100;
            totalOutput.textContent = "$ " + totalFormatter.format(total);
        }

        if (costInput && salePriceInput) {
            const priceHelp = form.querySelector("#ayuda-precio-articulo");
            function updateCostWarning() {
                const cost = costInput.valueAsNumber;
                const salePrice = salePriceInput.valueAsNumber;
                const salePriceIsBelowCost =
                    costInput.value !== "" &&
                    salePriceInput.value !== "" &&
                    Number.isFinite(cost) &&
                    Number.isFinite(salePrice) &&
                    salePrice < cost;

                salePriceInput.classList.toggle("precio-menor-costo", salePriceIsBelowCost);
                salePriceInput.setAttribute("aria-invalid", String(salePriceIsBelowCost));
                if (priceHelp) priceHelp.hidden = !salePriceIsBelowCost;
            }

            [costInput, salePriceInput].forEach(function (input) {
                input.addEventListener("input", function () {
                    updateCostWarning();
                    updateCalculatedTotal();
                });
                input.addEventListener("change", function () {
                    updateCostWarning();
                    updateCalculatedTotal();
                });
            });
            updateCostWarning();
        }

        if (discountInput) {
            discountInput.min = "0";
            discountInput.max = "100";
            discountInput.addEventListener("input", function () {
                const discount = discountInput.valueAsNumber;
                let warningMessage = "";
                if (Number.isFinite(discount) && discount > 100) {
                    discountInput.value = "100";
                    warningMessage = "El máximo permitido es 100%.";
                } else if (Number.isFinite(discount) && discount < 0) {
                    discountInput.value = "0";
                    warningMessage = "El mínimo permitido es 0%.";
                }
                if (discountHelp) {
                    discountHelp.textContent = warningMessage;
                    discountHelp.hidden = !warningMessage;
                }
                updateCalculatedTotal();
            });

        }

        const optionGroups = form.querySelectorAll("fieldset.catalogo-opciones");
        optionGroups.forEach(function (group) {
            const legend = group.querySelector("legend");
            const isDiscountGroup = legend && /descuento/i.test(legend.textContent);
            const buttons = group.querySelectorAll("button.catalogo-opcion");
            buttons.forEach(function (button) {
                button.addEventListener("click", function () {
                    buttons.forEach(function (option) {
                        option.setAttribute("aria-pressed", String(option === button));
                    });
                    if (isDiscountGroup && discountInput) {
                        const appliesDiscount = button.textContent.trim().toLowerCase() === "sí";
                        discountInput.disabled = !appliesDiscount;
                        if (!appliesDiscount) discountInput.value = "0";
                        if (discountHelp) {
                            discountHelp.hidden = true;
                            discountHelp.textContent = "";
                        }
                        updateCalculatedTotal();
                    }
                });
            });
        });
        updateCalculatedTotal();

        form.addEventListener("submit", async function (event) {
            event.preventDefault();
            if (!form.reportValidity()) return;

            const optionGroups = Array.from(form.querySelectorAll("fieldset.catalogo-opciones"));
            const selectedOption = function (group) {
                return group && group.querySelector('button[aria-pressed="true"]');
            };
            const typeGroup = optionGroups[0];
            const discountGroup = optionGroups.find(function (group) {
                return /descuento/i.test(group.querySelector("legend").textContent);
            });
            const statusGroup = optionGroups[optionGroups.length - 1];
            const appliesDiscount = selectedOption(discountGroup)
                .textContent.trim().toLowerCase() === "sí";
            const payload = {
                codigo: form.querySelector("#codigo-articulo").value.trim(),
                nombre: form.querySelector("#nombre-articulo").value.trim(),
                descripcion: form.querySelector("#descripcion-articulo").value.trim(),
                tipo: selectedOption(typeGroup).textContent.trim(),
                subcuenta: form.querySelector("#subcuenta-articulo").value.trim(),
                costo: costInput.value,
                precio: salePriceInput.value,
                aplica_descuento: appliesDiscount,
                porcentaje_descuento: appliesDiscount ? discountInput.value : "0",
                estado: selectedOption(statusGroup).textContent.trim()
            };

            if (submitButton) submitButton.disabled = true;
            try {
                await API.items.create(payload);
                window.location.href = "servicios_productos.html";
            } catch (error) {
                showError(error);
                if (submitButton) submitButton.disabled = false;
            }
        });
    }

    function initialize() {
        if (API && API.session && typeof API.session.exigirEmpresaSeleccionada === "function") {
            if (!API.session.exigirEmpresaSeleccionada()) return;
        }
        try {
            bindCatalogPriceRules();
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

    window.ScreenVentasAPI = {
        searchClients: async function (query) {
            const normalized = String(query || "").trim().toLocaleLowerCase();
            const list = await API.clients.list({ status: "Activo", term: normalized });
            return list.filter(function (client) {
                return clientStatus(client) === "Activo" &&
                    [client.name, client.type, client.identification, client.email, client.city, client.department]
                        .filter(Boolean).join(" ").toLocaleLowerCase().includes(normalized);
            });
        },
        searchItems: async function (query) {
            return await API.items.search(query);
        }
    };

    document.addEventListener("DOMContentLoaded", initialize);
}());