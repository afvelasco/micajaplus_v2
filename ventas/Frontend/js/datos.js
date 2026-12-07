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

    function roundMoney(value) {
        const amount = Number(value);
        if (!Number.isFinite(amount)) return 0;
        return Math.round((amount + Number.EPSILON) * 100) / 100;
    }

    function formatPercent(rate) {
        return (Number(rate || 0) * 100).toLocaleString("es-CO", { maximumFractionDigits: 4 }) + "%";
    }

    function ivaDisplayName(iva) {
        const name = String(iva.name || iva.id || "").trim();
        return name.replace(/\s+\d+(?:[.,]\d+)?\s*%$/, "").trim() || name;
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
            return sum + roundMoney(line.subtotal != null ? line.subtotal : line.quantity * line.unitPrice);
        }, 0);
        const tax = sale.lines.reduce(function (sum, line) {
            const lineSubtotal = Number(line.subtotal != null ? line.subtotal : line.quantity * line.unitPrice);
            return sum + roundMoney(line.taxAmount != null ? line.taxAmount : lineSubtotal * Number(line.ivaRate || 0));
        }, 0);
        return { subtotal: roundMoney(subtotal), tax: roundMoney(tax), total: roundMoney(subtotal + tax) };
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

    function applyRolePermissionsUI() {
        const writable = API && API.session && typeof API.session.canWrite === "function"
            ? API.session.canWrite()
            : true;
        if (writable) return;

        [
            'a[href="añadir_cliente.html"]',
            'a[href="añadir_producto_servicio.html"]',
            "#boton-nueva-venta",
            "#editar-cliente",
            "#cambiar-estado-cliente",
            "#editar-articulo",
            "#cambiar-estado-articulo",
            "#generar-venta",
            "#agregar-articulo",
            "#boton-nueva-nota-contable"
        ].forEach(function (selector) {
            document.querySelectorAll(selector).forEach(function (el) {
                el.hidden = true;
                if ("disabled" in el) el.disabled = true;
            });
        });
    }

    function clientType(client) {
        return client.type === "NIT" ? "Empresa" : "Persona";
    }

    function clientStatus(client) {
        return client.status === "Inactivo" ? "Inactivo" : "Activo";
    }

    function itemTypeLabel(item) {
        return String(item.type || "").toUpperCase() === "SERVICIO" ? "Servicio" : "Producto";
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

    function editSelect(label, name, options, selectedValue, attributes) {
        const optsHtml = options.map(function (opt) {
            const val = typeof opt === "string" ? opt : opt.value;
            const text = typeof opt === "string" ? opt : opt.label;
            return '<option value="' + escapeHTML(val) + '"' + (String(val) === String(selectedValue) ? " selected" : "") + '>' + escapeHTML(text) + '</option>';
        }).join("");
        return '<label class="campo-edicion">' + escapeHTML(label) + '<select name="' + escapeHTML(name) + '"' +
            (attributes || "") + '>' + optsHtml + '</select></label>';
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
        const statusFilter = selectedStatus ? selectedStatus.textContent.trim() : "Todos";

        let rawClients = [];
        try {
            rawClients = await API.clients.list({ status: statusFilter, term: query });
        } catch (error) {
            list.innerHTML = "";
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
            showEmptyState(
                list,
                "No se encontraron clientes",
                "Prueba con otros filtros o términos de búsqueda."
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
            "TELÉFONO DEL REPRESENTANTE LEGAL": client.representativePhone,
            "ESTADO": clientStatus(client)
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
            statusButton.disabled = true;
            try {
                await API.clients.setStatus(docKey, updatedStatus);
                client.status = updatedStatus;
                updateStatusControls();
            } catch (error) {
                showError(error);
            } finally {
                statusButton.disabled = false;
            }
        });

        const editButton = document.querySelector("#editar-cliente");
        if (editButton) editButton.addEventListener("click", function () {
            window.location.href = "añadir_cliente.html?cliente=" + encodeURIComponent(docKey);
        });
    }

    function setClientLocationOptions(field, placeholder, values) {
        if (!field) return;
        field.innerHTML = "";
        const prompt = document.createElement("option");
        prompt.value = "";
        prompt.textContent = placeholder;
        prompt.disabled = true;
        prompt.selected = true;
        field.appendChild(prompt);
        values.forEach(function (value) {
            const option = document.createElement("option");
            option.value = value;
            option.textContent = value;
            field.appendChild(option);
        });
    }

    async function setUpClientLocationFields(form) {
        const department = form.querySelector("#departamento-cliente");
        const city = form.querySelector("#ciudad-cliente");
        const status = form.querySelector("#aviso-ubicacion-cliente");
        if (!department || !city) return;

        function setStatus(message) {
            if (!status) return;
            status.textContent = message;
            status.hidden = !message;
        }

        setClientLocationOptions(department, "Cargando departamentos...", []);
        setClientLocationOptions(city, "Selecciona primero un departamento...", []);
        department.disabled = true;
        city.disabled = true;

        let cityRequest = 0;
        let lastDepartmentLoaded = "";

        async function loadCitiesForDepartment(rawDepartment) {
            const selectedDepartment = String(rawDepartment || "").trim();
            if (selectedDepartment === lastDepartmentLoaded && selectedDepartment !== "") return;
            lastDepartmentLoaded = selectedDepartment;

            const request = ++cityRequest;
            setStatus("");
            setClientLocationOptions(city, selectedDepartment ? "Cargando ciudades..." : "Selecciona primero un departamento...", []);
            city.disabled = true;
            if (!selectedDepartment) return;

            try {
                const cities = await API.locations.listCities(selectedDepartment);
                if (request !== cityRequest) return;
                if (!cities.length) {
                    setClientLocationOptions(city, "No hay ciudades disponibles para este departamento.", []);
                    setStatus("La base de datos no devolvió ciudades para el departamento seleccionado.");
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
        }

        department.addEventListener("change", function () {
            loadCitiesForDepartment(department.value);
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

    async function setUpClientForm() {
        const form = document.querySelector("#formulario-cliente");
        if (!form) return;
        function retainDigits(field, maxLength) {
            const value = field.value;
            const cursor = field.selectionStart;
            const digits = value.replace(/\D/g, "").slice(0, maxLength);
            if (value === digits) return;

            const cursorPosition = cursor === null
                ? digits.length
                : value.slice(0, cursor).replace(/\D/g, "").length;
            field.value = digits;
            if (cursor !== null) {
                field.setSelectionRange(cursorPosition, cursorPosition);
            }
        }
        function retainIdentifier(field, maxLength, digitsOnly) {
            const value = field.value;
            const cursor = field.selectionStart;
            const clean = function (text) {
                return digitsOnly
                    ? text.replace(/\D/g, "")
                    : text.replace(/[^A-Za-z0-9]/g, "");
            };
            const identifier = clean(value).slice(0, maxLength);
            if (value === identifier) return;

            const cursorPosition = cursor === null
                ? identifier.length
                : clean(value.slice(0, cursor)).length;
            field.value = identifier;
            if (cursor !== null) {
                field.setSelectionRange(cursorPosition, cursorPosition);
            }
        }
        form.querySelectorAll("#telefono-cliente, #telefono-representante").forEach(function (field) {
            field.addEventListener("input", function () {
                retainDigits(field, 10);
            });
        });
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

        // Asegura que #pais-cliente funcione incluso si quedó un duplicado en el HTML
        const countryFields = form.querySelectorAll("#pais-cliente");
        if (countryFields.length > 1) {
            for (let i = 1; i < countryFields.length; i += 1) {
                countryFields[i].remove();
            }
        }

        await setUpClientLocationFields(form);
        const typeButtons = form.querySelectorAll(".tipo-identificacion-opcion");
        const documentField = form.querySelector("#numero-identificacion");
        function getSelectedDocumentType() {
            const selectedType = form.querySelector(".tipo-identificacion-opcion[aria-pressed='true']");
            return selectedType ? selectedType.textContent.trim() : "NIT";
        }
        function isNumericDocument() {
            return ["NIT", "CC"].includes(getSelectedDocumentType());
        }
        function applyDocumentRules() {
            const type = getSelectedDocumentType();
            const numeric = isNumericDocument();
            documentField.pattern = numeric ? "[0-9]{1,15}" : "[A-Za-z0-9]{1,15}";
            documentField.title = type === "CC"
                ? "La cédula debe contener solo dígitos, sin puntos ni guiones."
                : type === "NIT"
                    ? "El NIT debe contener solo dígitos, sin puntos ni guiones."
                    : "La identificación solo puede contener letras y números.";
            documentField.placeholder = type === "CC"
                ? "Ej. 12345678"
                : type === "NIT" ? "Ej. 900100001" : "Ej. ABC123";
            retainIdentifier(documentField, 15, numeric);
        }
        documentField.addEventListener("input", function () {
            retainIdentifier(documentField, 15, isNumericDocument());
        });
        typeButtons.forEach(function (button) {
            button.addEventListener("click", function () {
                typeButtons.forEach(function (option) {
                    option.setAttribute("aria-pressed", String(option === button));
                });
                applyDocumentRules();
            });
        });
        applyDocumentRules();
        const editDocument = new URLSearchParams(location.search).get("cliente");
        let currentClient = null;
        const title = document.querySelector("#encabezado-pagina");
        const submitButton = form.querySelector('button[type="submit"]');
        const cancelButton = form.querySelector("#cancelar-cliente");
        const backLink = document.querySelector("#contenedor-principal nav a");
        const canWrite = API && API.session && typeof API.session.canWrite === "function"
            ? API.session.canWrite()
            : true;
        if (submitButton && !canWrite) {
            submitButton.disabled = true;
            submitButton.title = "Tu rol no tiene permiso para modificar clientes.";
        }

        if (editDocument) {
            try {
                currentClient = await API.clients.get(editDocument);
            } catch (error) {
                showError(error);
                form.hidden = true;
                return;
            }
            if (!currentClient) {
                showError(new Error("No se encontró el cliente que deseas editar."));
                form.hidden = true;
                return;
            }

            if (title) {
                setText(title.querySelector(":scope > span"), "EDICIÓN DE CLIENTE");
                setText(title.querySelector("h2"), "Editar información del cliente");
                setText(title.querySelector("p:last-child"), "Actualiza la información legal, fiscal y de contacto.");
            }
            setText(document.querySelector("#barra-superior-simple .encabezado-titulo h1"), "Editar cliente");
            document.title = "Editar cliente - Mi Caja PLUS";
            documentField.value = currentClient.identification;
            documentField.readOnly = true;
            applyDocumentRules();
            form.querySelector("#nombre-cliente").value = currentClient.name;
            form.querySelector("#razon-social").value = currentClient.legalName;
            form.querySelector("#regimen-tributario").value = currentClient.taxRegime;
            form.querySelector("#pais-cliente").value = currentClient.country;
            form.querySelector("#direccion-cliente").value = currentClient.address;
            form.querySelector("#telefono-cliente").value = currentClient.phone;
            form.querySelector("#email-cliente").value = currentClient.email;
            form.querySelector("#representante-legal").value = currentClient.legalRepresentative;
            form.querySelector("#telefono-representante").value = currentClient.representativePhone;
            typeButtons.forEach(function (button) {
                button.setAttribute("aria-pressed", String(button.textContent.trim() === currentClient.type));
            });

            const departmentField = form.querySelector("#departamento-cliente");
            const cityField = form.querySelector("#ciudad-cliente");
            if (!Array.from(departmentField.options).some(function (option) {
                return option.value === currentClient.department;
            })) {
                departmentField.add(new Option(currentClient.department, currentClient.department));
            }
            departmentField.value = currentClient.department;
            try {
                const cities = await API.locations.listCities(currentClient.department);
                setClientLocationOptions(cityField, "Selecciona una ciudad...", cities);
                if (!cities.includes(currentClient.city)) {
                    cityField.add(new Option(currentClient.city, currentClient.city));
                }
                cityField.disabled = false;
                cityField.value = currentClient.city;
            } catch (error) {
                showError(error);
                form.hidden = true;
                return;
            }
            if (submitButton) submitButton.textContent = "Guardar cambios";
            if (backLink) {
                backLink.href = "detalle_cliente.html?cliente=" + encodeURIComponent(currentClient.identification);
                const backText = Array.from(backLink.childNodes).find(function (node) {
                    return node.nodeType === Node.TEXT_NODE && node.textContent.trim() !== "";
                });
                if (backText) backText.textContent = " Volver al detalle";
            }
            if (cancelButton) {
                cancelButton.addEventListener("click", function () {
                    window.location.href = "detalle_cliente.html?cliente=" + encodeURIComponent(currentClient.identification);
                });
            }
        } else if (cancelButton) {
            cancelButton.addEventListener("click", function () {
                window.location.href = "clientes.html";
            });
        }

        form.addEventListener("submit", async function (event) {
            event.preventDefault();
            if (!form.reportValidity()) return;
            const departmentField = form.querySelector("#departamento-cliente");
            const cityField = form.querySelector("#ciudad-cliente");
            if (!departmentField.value.trim() || !cityField.value.trim()) {
                const status = form.querySelector("#aviso-ubicacion-cliente");
                if (status) {
                    status.textContent = "Ingresa o selecciona el departamento y la ciudad antes de guardar.";
                    status.hidden = false;
                }
                if (!departmentField.value.trim() && !departmentField.disabled) departmentField.focus();
                else if (!cityField.disabled) cityField.focus();
                return;
            }
            const typeBtn = form.querySelector(".tipo-identificacion-opcion[aria-pressed='true']");
            const client = {
                id: currentClient ? currentClient.identification : form.querySelector("#numero-identificacion").value.trim(),
                identification: currentClient ? currentClient.identification : form.querySelector("#numero-identificacion").value.trim(),
                type: typeBtn ? typeBtn.textContent.trim() : "NIT",
                name: form.querySelector("#nombre-cliente").value.trim(),
                legalName: form.querySelector("#razon-social").value.trim(),
                taxRegime: form.querySelector("#regimen-tributario").value,
                country: form.querySelector("#pais-cliente").value.trim() || "Colombia",
                department: departmentField.value.trim(),
                city: cityField.value.trim(),
                address: form.querySelector("#direccion-cliente").value.trim(),
                phone: form.querySelector("#telefono-cliente").value.trim(),
                status: currentClient ? currentClient.status : "Activo",
                email: form.querySelector("#email-cliente").value.trim(),
                legalRepresentative: form.querySelector("#representante-legal").value.trim(),
                representativePhone: form.querySelector("#telefono-representante").value.trim()
            };
            if (submitButton) submitButton.disabled = true;
            try {
                if (currentClient) {
                    await API.clients.update(client);
                    window.location.href = "detalle_cliente.html?cliente=" + encodeURIComponent(currentClient.identification);
                } else {
                    await API.clients.create(client);
                    window.location.href = "clientes.html";
                }
            } catch (error) {
                showError(error);
                if (submitButton) submitButton.disabled = false;
            }
        });
    }

    // ===== CATÁLOGO DE PRODUCTOS Y SERVICIOS =====
    async function renderItems() {
        const list = document.querySelector("#lista-articulos");
        if (!list) return;

        const searchInput = document.querySelector("#buscar-articulos");
        const activeTypeBtn = document.querySelector("[data-tipo-filter][aria-pressed='true']");
        const activeStatusBtn = document.querySelector("[data-estado-filter][aria-pressed='true']");

        const busqueda = searchInput ? searchInput.value.trim() : "";
        const tipo = activeTypeBtn ? activeTypeBtn.dataset.tipoFilter : "Todos";
        const estado = activeStatusBtn ? activeStatusBtn.dataset.estadoFilter : "Todos";

        let items = [];
        try {
            items = await API.items.list({ busqueda: busqueda, tipo: tipo, estado: estado });
        } catch (error) {
            list.innerHTML = "";
            showEmptyState(
                list,
                "Error al consultar artículos",
                error.message || "No fue posible cargar el catálogo de productos y servicios."
            );
            setText(document.querySelector("#contador-articulos"), "0 artículos");
            return;
        }

        list.innerHTML = "";
        if (!items.length) {
            showEmptyState(
                list,
                "No se encontraron artículos",
                "Prueba con otros filtros o términos de búsqueda."
            );
        } else {
            items.forEach(function (item) {
                const card = document.createElement("article");
                card.dataset.itemCode = item.code;
                card.tabIndex = 0;
                card.setAttribute("role", "link");
                card.className = "catalogo-item-tarjeta";

                const statusBadge = item.status === "Inactivo"
                    ? '<span data-item-status="inactivo">Inactivo</span>'
                    : '<span data-item-status="activo">Activo</span>';

                card.innerHTML =
                    '<span class="catalogo-item-icono" aria-hidden="true">' +
                        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">' +
                            '<path d="m3.75 7.5 8.25-4.5 8.25 4.5v9L12 21l-8.25-4.5z"></path>' +
                            '<path d="m3.75 7.5 8.25 4.5 8.25-4.5M12 12v9"></path>' +
                        '</svg>' +
                    '</span>' +
                    '<div class="catalogo-item-contenido">' +
                        '<div class="catalogo-item-titulo"><h4>' + escapeHTML(item.name) + '</h4>' + statusBadge + '</div>' +
                        '<p class="catalogo-item-referencia">Código ' + escapeHTML(item.code) + ' · ' + escapeHTML(itemTypeLabel(item)) + '</p>' +
                        '<strong class="catalogo-item-valor">' + formatMoney(item.price) + '</strong>' +
                    '</div>' +
                    rightArrowSvg();
                list.appendChild(card);
            });
        }

        setText(
            document.querySelector("#contador-articulos"),
            items.length + (items.length === 1 ? " artículo" : " artículos")
        );
    }

    async function renderItemDetail() {
        const codeParam = new URLSearchParams(location.search).get("codigo");
        const titleEl = document.querySelector("#nombre-articulo-detalle");
        if (!titleEl) return;

        if (!codeParam) {
            setText(document.querySelector("#resumen-articulo-detalle"), "No se especificó ningún código de artículo.");
            return;
        }

        let item = null;
        try {
            item = await API.items.get(codeParam);
        } catch (error) {
            setText(document.querySelector("#resumen-articulo-detalle"), error.message || "No fue posible consultar el artículo.");
            return;
        }

        if (!item) {
            setText(document.querySelector("#resumen-articulo-detalle"), "No se encontró el artículo solicitado.");
            return;
        }

        let activeIvas = [];
        try {
            activeIvas = await API.sales.getActiveIvas();
        } catch (error) {
            showError(error);
        }

        function paintItem(current) {
            document.title = current.name + " - MiCaja+";
            setText(document.querySelector("#nombre-articulo-detalle"), current.name);
            setText(document.querySelector("#resumen-articulo-detalle"), itemTypeLabel(current) + " · Código " + current.code);
            setText(document.querySelector("#codigo-articulo-detalle"), current.code);
            setText(document.querySelector("#nombre-articulo-dato"), current.name);
            setText(document.querySelector("#descripcion-articulo-detalle"), current.description || "Sin descripción");
            setText(document.querySelector("#tipo-articulo-detalle"), itemTypeLabel(current));
            const iva = activeIvas.find(function (rate) { return rate.id === current.ivaId; });
            setText(document.querySelector("#iva-articulo-detalle"), iva ? iva.name : (current.ivaId || "Sin asignar"));
            setText(
                document.querySelector("#subcuenta-articulo-detalle"),
                current.subaccount ? (current.accountName ? current.subaccount + " · " + current.accountName : current.subaccount) : "—"
            );
            setText(document.querySelector("#estado-articulo-detalle"), current.status);
            setText(document.querySelector("#costo-articulo-detalle"), formatMoney(current.cost));
            setText(document.querySelector("#precio-articulo-detalle"), formatMoney(current.price));
            setText(document.querySelector("#aplica-descuento-detalle"), current.appliesDiscount ? "Sí" : "No");
            setText(document.querySelector("#descuento-articulo-detalle"), current.appliesDiscount ? (current.discount + "%") : "0%");
            setText(document.querySelector("#total-articulo-detalle"), formatMoney(current.total));

            const statusBtn = document.querySelector("#cambiar-estado-articulo");
            if (statusBtn) {
                statusBtn.disabled = false;
                statusBtn.textContent = current.status === "Activo" ? "Inhabilitar" : "Activar";
            }
            const editBtn = document.querySelector("#editar-articulo");
            if (editBtn) editBtn.disabled = false;
        }

        paintItem(item);

        const statusBtn = document.querySelector("#cambiar-estado-articulo");
        if (statusBtn) {
            statusBtn.addEventListener("click", async function () {
                const nextStatus = item.status === "Activo" ? "Inactivo" : "Activo";
                try {
                    const updated = await API.items.update(item.code, {
                        nombre: item.name,
                        descripcion: item.description,
                        tipo: itemTypeLabel(item),
                        subcuenta: item.subaccount,
                        costo: String(item.cost),
                        precio: String(item.price),
                        aplica_descuento: item.appliesDiscount,
                        porcentaje_descuento: String(item.discount),
                        id_iva: item.ivaId,
                        estado: nextStatus
                    });
                    item = updated || Object.assign({}, item, { status: nextStatus });
                    paintItem(item);
                } catch (error) {
                    showError(error);
                }
            });
        }

        const editBtn = document.querySelector("#editar-articulo");
        if (editBtn) {
            editBtn.addEventListener("click", async function () {
                let activeIvas;
                try {
                    activeIvas = await API.sales.getActiveIvas();
                } catch (error) {
                    showError(error);
                    return;
                }
                if (!activeIvas.length) {
                    showError(new Error("No hay tarifas de IVA activas y vigentes disponibles."));
                    return;
                }
                const ivaOptions = [{ value: "", label: "Selecciona la tarifa de IVA" }].concat(
                    activeIvas.map(function (iva) {
                        return { value: iva.id, label: iva.name || iva.id };
                    })
                );
                createDialog(
                    "Editar artículo " + item.code,
                    '<div id="campos-edicion" class="campos-edicion">' +
                        editInput("Nombre del producto o servicio", "nombre", item.name, "text", ' maxlength="346" required') +
                        editTextarea("Descripción", "descripcion", item.description) +
                        editSelect("Tipo", "tipo", ["Producto", "Servicio"], itemTypeLabel(item)) +
                        editInput("Subcuenta PUC (6 dígitos)", "subcuenta", item.subaccount, "text", ' maxlength="6" pattern="[0-9]{6}"') +
                        editInput("Costo", "costo", item.cost, "number", ' min="0" max="99999999.99" step="0.01" required') +
                        editInput("Precio de venta", "precio", item.price, "number", ' min="0.01" max="9999999999.99" step="0.01" required') +
                        editSelect("Tarifa de IVA", "id_iva", ivaOptions, item.ivaId, " required") +
                        editSelect("¿Aplica descuento?", "aplica_descuento", [
                            { value: "false", label: "No" },
                            { value: "true", label: "Sí" }
                        ], String(item.appliesDiscount)) +
                        editInput("Porcentaje de descuento (%)", "porcentaje_descuento", item.discount, "number", ' min="0" max="100" step="0.01"') +
                    '</div>',
                    "Guardar cambios",
                    async function (dialog) {
                        const form = dialog.querySelector("form");
                        if (!form.reportValidity()) return false;
                        const applies = form.elements.aplica_descuento.value === "true";
                        const payload = {
                            nombre: form.elements.nombre.value.trim(),
                            descripcion: form.elements.descripcion.value.trim(),
                            tipo: form.elements.tipo.value,
                            subcuenta: form.elements.subcuenta.value.trim(),
                            costo: form.elements.costo.value,
                            precio: form.elements.precio.value,
                            id_iva: form.elements.id_iva.value,
                            aplica_descuento: applies,
                            porcentaje_descuento: applies ? (form.elements.porcentaje_descuento.value || "0") : "0",
                            estado: item.status
                        };
                        try {
                            const updated = await API.items.update(item.code, payload);
                            item = updated || (await API.items.get(item.code));
                            paintItem(item);
                        } catch (error) {
                            showError(error);
                            return false;
                        }
                    }
                );
            });
        }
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
                error.message || "No fue posible consultar los registros."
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
                hasRecords ? "No se encontraron registros" : "Aún no hay registros",
                hasRecords
                    ? "Prueba con otros filtros o términos de búsqueda."
                    : "No hay ventas registradas para la empresa activa."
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

    async function renderAccountingNotesSection(sale) {
        const container = document.querySelector("#contenido-factura");
        if (!container || !sale || !sale.id) return;

        let section = document.querySelector("#tarjeta-notas-contables");
        if (!section) {
            section = document.createElement("section");
            section.id = "tarjeta-notas-contables";
            const actionsFooter = container.querySelector(":scope > div:last-child");
            if (actionsFooter) {
                container.insertBefore(section, actionsFooter);
            } else {
                container.appendChild(section);
            }
        }

        const writable = API && API.session && typeof API.session.canWrite === "function"
            ? API.session.canWrite()
            : true;

        async function refreshNotes() {
            let notes = [];
            try {
                notes = await API.sales.listNotes(sale.id);
            } catch (error) {
                console.warn("No se pudieron cargar las notas contables:", error);
            }

            const rowsHtml = notes.length
                ? notes.map(function (n) {
                    return '<tr>' +
                        '<td data-label="Nota">' + escapeHTML(n.id_nota) + '</td>' +
                        '<td data-label="Tipo">' + escapeHTML(n.tipo_nota) + '</td>' +
                        '<td data-label="Fecha">' + escapeHTML(dateLabel(n.fecha)) + '</td>' +
                        '<td data-label="Valor">' + formatMoney(n.valor_modificacion) + '</td>' +
                        '<td data-label="Autorizado por">' + escapeHTML(n.autorizado_por || "—") + '</td>' +
                    '</tr>';
                }).join("")
                : '<tr><td colspan="5">No hay notas crédito o débito asociadas a esta factura.</td></tr>';

            section.innerHTML =
                '<header style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap">' +
                    '<div><h3>Notas contables (Crédito / Débito)</h3><p>Ajustes aplicados al documento</p></div>' +
                    (writable ? '<button type="button" id="boton-nueva-nota-contable" class="catalogo-boton-secundario">+ Emitir nota</button>' : '') +
                '</header>' +
                '<div class="contenedor">' +
                    '<table>' +
                        '<thead><tr><th>ID NOTA</th><th>TIPO</th><th>FECHA</th><th>VALOR</th><th>AUTORIZADO POR</th></tr></thead>' +
                        '<tbody>' + rowsHtml + '</tbody>' +
                    '</table>' +
                '</div>';

            const btnNote = section.querySelector("#boton-nueva-nota-contable");
            if (btnNote) {
                btnNote.addEventListener("click", function () {
                    createDialog(
                        "Emitir nota contable - " + sale.id,
                        '<div id="campos-edicion" class="campos-edicion">' +
                            editSelect("Tipo de nota", "tipo_nota", [
                                { value: "CREDITO", label: "Nota Crédito (disminuye valor)" },
                                { value: "DEBITO", label: "Nota Débito (aumenta valor)" }
                            ], "CREDITO") +
                            editInput("Valor de modificación (COP)", "valor_modificacion", "", "number", ' min="0.01" step="0.01" required') +
                        '</div>',
                        "Registrar nota",
                        async function (dialog) {
                            const form = dialog.querySelector("form");
                            if (!form.reportValidity()) return false;
                            try {
                                await API.sales.createNote(sale.id, {
                                    tipo_nota: form.elements.tipo_nota.value,
                                    valor_modificacion: form.elements.valor_modificacion.value
                                });
                                await refreshNotes();
                            } catch (error) {
                                showError(error);
                                return false;
                            }
                        }
                    );
                });
            }
        }

        await refreshNotes();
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
        setText(
            document.querySelector("#forma-pago"),
            sale.paymentMethod ? sale.payment + " · " + sale.paymentMethod : sale.payment
        );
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

        await renderAccountingNotesSection(sale);
    }

    function ensurePaymentMethodField() {
        const docSection = document.querySelector("#seccion-documento > div.contenedor");
        if (!docSection || document.querySelector("#medio-pago")) return document.querySelector("#medio-pago");

        const wrapper = document.createElement("div");
        wrapper.className = "contenedor";
        wrapper.innerHTML =
            '<label for="medio-pago">MEDIO DE PAGO <span aria-hidden="true">*</span></label>' +
            '<select id="medio-pago" name="medio_pago" required>' +
                '<option value="EFECTIVO" selected>Efectivo</option>' +
                '<option value="TRANSFERENCIA">Transferencia</option>' +
                '<option value="PSE">PSE</option>' +
                '<option value="BRE-B">Bre-B</option>' +
            '</select>';
        docSection.appendChild(wrapper);
        return wrapper.querySelector("#medio-pago");
    }

    function setUpSaleForm() {
        const addButton = document.querySelector("#agregar-articulo");
        const confirmButton = document.querySelector("#generar-venta");
        if (!addButton || !confirmButton) return;

        const customerIdInput = document.querySelector("#identificacion-cliente-venta");
        const customerNameField = document.querySelector("#nombre-cliente-venta");
        customerIdInput.value = "";
        customerNameField.textContent = "El nombre aparecerá al ingresar la identificación";
        let selectedClient = null;
        let customerLookupVersion = 0;
        const lookupCustomer = debounce(async function (version) {
            const identification = customerIdInput.value.trim();
            if (!identification || version !== customerLookupVersion) return;

            customerNameField.textContent = "Consultando cliente...";
            try {
                const client = await API.clients.get(identification);
                if (version !== customerLookupVersion) return;
                if (clientStatus(client) === "Inactivo") {
                    customerNameField.textContent = "El cliente está inactivo.";
                    return;
                }
                selectedClient = client;
                customerIdInput.dataset.clientId = client.identification || client.id;
                customerNameField.textContent = client.legalName || client.name || "Nombre no registrado";
            } catch (error) {
                if (version !== customerLookupVersion) return;
                selectedClient = null;
                if (error.status === 404) {
                    customerNameField.textContent = "No se encontró un cliente con esa identificación.";
                    return;
                }
                console.error(error);
                customerNameField.textContent = "No se pudo consultar el cliente: " + (error.message || "error de comunicación");
            }
        }, 350);
        customerIdInput.addEventListener("input", function () {
            customerLookupVersion += 1;
            selectedClient = null;
            delete customerIdInput.dataset.clientId;
            customerNameField.textContent = customerIdInput.value.trim()
                ? "Esperando a que termines de escribir..."
                : "El nombre aparecerá al ingresar la identificación";
            if (customerIdInput.value.trim()) lookupCustomer(customerLookupVersion);
        });

        const paymentOptions = document.querySelectorAll('input[name="forma-pago"]');
        const creditDateField = document.querySelector("#campo-fecha-limite");
        const creditDateInput = document.querySelector("#fecha-limite-credito");
        const emissionDate = document.querySelector("#fecha-emision");
        if (emissionDate) emissionDate.textContent = new Date().toLocaleDateString("es-CO");

        const methodField = ensurePaymentMethodField();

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
        let ivaLoadError = null;
        addButton.disabled = false;
        API.sales.getActiveIvas().then(function (ivas) {
            activeIvas = ivas;
        }).catch(function (error) {
            ivaLoadError = error;
            console.error("No se pudieron cargar las tarifas de IVA.", error);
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
                    const salePrice = roundMoney(item.price * (1 - (item.discount || 0) / 100));
                    const iva = activeIvas.find(function (rate) { return rate.id === item.ivaId; });
                    const ivaAmount = iva ? roundMoney(salePrice * iva.rate) : 0;
                    const finalPrice = roundMoney(salePrice + ivaAmount);
                    const ivaLabel = iva
                        ? ivaDisplayName(iva) + " · " + formatPercent(iva.rate) + " · IVA " + formatMoney(ivaAmount)
                        : item.ivaId
                            ? (ivaLoadError ? "No se pudo verificar el IVA" : "La tarifa de IVA no está vigente")
                            : "Sin IVA · 0%";
                    return '<div class="resultado-datos"><strong>' + escapeHTML(item.name) + '</strong><span>' +
                        escapeHTML(item.code + " · " + item.type) + '</span><small>' + escapeHTML(ivaLabel) +
                        '</small></div><strong class="resultado-precio">' +
                        escapeHTML(iva ? "Precio unitario con IVA: " : "Precio antes de IVA: ") +
                        escapeHTML(formatMoney(finalPrice)) + '</strong>';
                },
                onConfirm: function (item, dialog) {
                    const quantity = Number(dialog.querySelector("#cantidad-buscador").value);
                    if (!item || quantity < 1) return false;
                    const iva = activeIvas.find(function (rate) { return rate.id === item.ivaId; });
                    if (item.ivaId && !iva) {
                        window.alert(ivaLoadError
                            ? "No se pudo verificar la tarifa de IVA del artículo. Inténtalo de nuevo."
                            : "La tarifa de IVA del artículo no está activa o vigente. Actualízala en Productos y servicios.");
                        return false;
                    }
                    const discountRate = (item.discount || 0) / 100;
                    const subtotal = roundMoney(item.price * quantity * (1 - discountRate));
                    lines.push({
                        code: item.code,
                        name: item.name,
                        subaccount: item.subaccount || "",
                        accountName: item.accountName || "",
                        quantity: quantity,
                        unitPrice: roundMoney(item.price * (1 - discountRate)),
                        discountRate: discountRate,
                        ivaId: iva ? iva.id : "",
                        ivaName: iva ? iva.name : "",
                        ivaRate: iva ? iva.rate : 0,
                        subtotal: subtotal,
                        taxAmount: iva ? roundMoney(subtotal * iva.rate) : 0
                    });
                    renderSaleLines();
                }
            });
        });

        function renderSaleLines() {
            const tbody = document.querySelector("#seccion-productos tbody");
            tbody.innerHTML = "";
            if (!lines.length) {
                const emptyRow = document.createElement("tr");
                emptyRow.className = "linea-vacia";
                emptyRow.innerHTML = '<td colspan="8">Agrega un producto o servicio para iniciar el documento.</td>';
                tbody.appendChild(emptyRow);
            }
            lines.forEach(function (line, index) {
                const unitTax = roundMoney(line.unitPrice * line.ivaRate);
                const lineTotal = roundMoney(line.subtotal + line.taxAmount);
                const row = document.createElement("tr");
                row.innerHTML = '<td data-label="Código">' + escapeHTML(line.code) +
                    '</td><td data-label="Artículo">' + escapeHTML(line.name) +
                    '</td><td data-label="Cuenta PUC">' + escapeHTML(line.subaccount || "—") +
                    '</td><td data-label="Cantidad">' + line.quantity +
                    '</td><td data-label="Precio sin IVA">' + formatMoney(line.unitPrice) +
                    '</td><td data-label="Precio con IVA">' + formatMoney(line.unitPrice + unitTax) +
                    '</td><td data-label="Subtotal"><span>' + formatMoney(lineTotal) +
                    '</span></td><td><button type="button" data-remove-line="' + index + '" aria-label="Quitar artículo">' + trashSvg() + '</button></td>';
                tbody.appendChild(row);
            });
            updateSaleTotals();
            const subtitle = document.querySelector("#seccion-productos > header p");
            setText(subtitle, lines.length + (lines.length === 1 ? " línea añadida al documento" : " líneas añadidas al documento"));
        }

        function updateSaleTotals() {
            const sum = totals({ lines: lines });
            const rows = document.querySelectorAll("#seccion-resumen > footer > div:first-child > div > span:last-child");
            setText(rows[0], formatMoney(sum.subtotal));
            setText(rows[1], formatMoney(sum.tax));
            setText(rows[2], formatMoney(sum.total));
            const ivaLabel = document.querySelector("#seccion-resumen > footer > div:first-child > div:nth-child(2) > span:first-child");
            setText(ivaLabel, "IVA según tarifa asignada; sin tarifa se calcula 0");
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
            const missingIva = lines.findIndex(function (line) {
                return line.ivaId && !activeIvas.some(function (iva) { return iva.id === line.ivaId; });
            });
            if (missingIva !== -1) {
                window.alert("La tarifa de IVA de un artículo ya no está activa. Actualízala en Productos y servicios.");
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
            const lineWithSubaccount = lines.find(function (l) { return l.subaccount; });
            const payload = {
                customerId: docKey,
                subaccount: lineWithSubaccount ? lineWithSubaccount.subaccount : null,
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

        const itemSearch = document.querySelector("#buscar-articulos");
        if (itemSearch) itemSearch.addEventListener("input", debounce(renderItems, 250));
        document.querySelectorAll("[data-tipo-filter]").forEach(function (button) {
            button.addEventListener("click", function () {
                document.querySelectorAll("[data-tipo-filter]").forEach(function (entry) {
                    const active = entry === button;
                    entry.classList.toggle("activo", active);
                    entry.setAttribute("aria-pressed", String(active));
                });
                renderItems();
            });
        });
        document.querySelectorAll("[data-estado-filter]").forEach(function (button) {
            button.addEventListener("click", function () {
                document.querySelectorAll("[data-estado-filter]").forEach(function (entry) {
                    const active = entry === button;
                    entry.classList.toggle("activo", active);
                    entry.setAttribute("aria-pressed", String(active));
                });
                renderItems();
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

    function setUpSubaccountAutocomplete(subaccountInput) {
        if (!subaccountInput) return;
        let datalist = document.getElementById("lista-subcuentas-puc");
        if (!datalist) {
            datalist = document.createElement("datalist");
            datalist.id = "lista-subcuentas-puc";
            subaccountInput.insertAdjacentElement("afterend", datalist);
        }
        subaccountInput.setAttribute("list", "lista-subcuentas-puc");

        let validSubaccounts = [];
        API.puc.listSubaccounts("").then(function (list) {
            validSubaccounts = list;
            datalist.innerHTML = list.map(function (sc) {
                return '<option value="' + escapeHTML(sc.codigo_subcuenta) + '">' +
                    escapeHTML(sc.codigo_subcuenta + " - " + sc.nombre_subcuenta) + '</option>';
            }).join("");
        }).catch(function (err) {
            console.warn("No se pudo precargar el catálogo PUC:", err);
        });

        subaccountInput.addEventListener("blur", function () {
            const val = subaccountInput.value.trim();
            if (!val || !validSubaccounts.length) {
                subaccountInput.setCustomValidity("");
                return;
            }
            const exists = validSubaccounts.some(function (sc) {
                return String(sc.codigo_subcuenta).trim() === val;
            });
            subaccountInput.setCustomValidity(
                exists ? "" : "La subcuenta PUC ingresada no existe o no está activa en el catálogo."
            );
        });
        subaccountInput.addEventListener("input", function () {
            subaccountInput.setCustomValidity("");
        });
    }

    async function bindCatalogPriceRules() {
        const form = document.querySelector("#formulario-articulo");
        if (!form) return;

        const itemCodeInput = form.querySelector("#codigo-articulo");
        const itemNameInput = form.querySelector("#nombre-articulo");
        const costInput = form.querySelector("#costo-articulo");
        const salePriceInput = form.querySelector("#precio-articulo");
        const discountInput = form.querySelector("#porcentaje-descuento");
        const discountHelp = form.querySelector("#ayuda-porcentaje-descuento");
        const discountGroup = form.querySelector(".catalogo-opciones-descuento");
        const subaccountInput = form.querySelector("#subcuenta-articulo");
        const ivaSelect = form.querySelector("#iva-articulo");
        const totalOutput = form.querySelector("#total-articulo");
        const ivaBreakdownOutput = form.querySelector("#detalle-iva-articulo");
        const submitButton = form.querySelector('button[type="submit"]');
        let activeIvas = [];
        const totalFormatter = new Intl.NumberFormat("es-CO", {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2
        });
        const priceFormatter = new Intl.NumberFormat("es-CO", {
            maximumFractionDigits: 2
        });
        const maximumCost = 99999999.99;
        const maximumPrice = 9999999999.99;

        function parseMoneyInput(value) {
            const text = String(value).trim().replace(/\s/g, "");
            const match = text.match(/^([\d.]+)(?:,(\d{1,2}))?$/);
            if (!match) return NaN;
            const integerDigits = match[1].replace(/\./g, "");
            if (!/^\d+$/.test(integerDigits)) return NaN;
            return Number(integerDigits + (match[2] ? "." + match[2] : ""));
        }

        function validateMoneyInput(input, minimum, minimumInclusive) {
            if (!input.value.trim()) {
                input.setCustomValidity("");
                return NaN;
            }

            const amount = parseMoneyInput(input.value);
            if (!Number.isFinite(amount)) {
                input.setCustomValidity("Ingresa un valor válido; usa puntos para miles y coma para decimales.");
                return NaN;
            }
            if (minimumInclusive ? amount < minimum : amount <= minimum) {
                input.setCustomValidity(minimumInclusive
                    ? "El valor no puede ser menor que cero."
                    : "El precio de venta debe ser mayor que cero.");
                return NaN;
            }
            const maximum = input === costInput ? maximumCost : maximumPrice;
            if (amount > maximum) {
                input.setCustomValidity(
                    "El valor máximo permitido es $ " + priceFormatter.format(maximum) + "."
                );
                return NaN;
            }

            input.setCustomValidity("");
            return amount;
        }

        function formatMoneyInput(input, minimumInclusive, preserveCaret) {
            const originalValue = input.value;
            const cursor = preserveCaret ? input.selectionStart : null;
            const amount = validateMoneyInput(input, 0, minimumInclusive);
            if (!Number.isFinite(amount)) return;

            const formattedValue = priceFormatter.format(amount);
            input.value = formattedValue;
            if (cursor === null || input.selectionStart !== input.selectionEnd) return;

            const prefix = originalValue.slice(0, cursor);
            const digitsBeforeCursor = (prefix.match(/\d/g) || []).length;
            const hasComma = originalValue.includes(",");
            const decimalMark = hasComma ? "," : "";
            const decimalPosition = decimalMark ? prefix.lastIndexOf(decimalMark) : -1;
            const decimalDigitsBeforeCursor = decimalPosition < 0
                ? 0
                : (prefix.slice(decimalPosition + 1).match(/\d/g) || []).length;
            let nextCursor = 0;

            if (decimalPosition >= 0) {
                const formattedDecimalPosition = formattedValue.indexOf(",");
                nextCursor = formattedDecimalPosition + 1;
                let decimalDigits = 0;
                while (decimalDigits < decimalDigitsBeforeCursor &&
                    nextCursor < formattedValue.length) {
                    if (/\d/.test(formattedValue[nextCursor])) decimalDigits++;
                    nextCursor++;
                }
            } else {
                let digits = 0;
                while (digits < digitsBeforeCursor && nextCursor < formattedValue.length) {
                    if (/\d/.test(formattedValue[nextCursor])) digits++;
                    nextCursor++;
                }
            }
            input.setSelectionRange(nextCursor, nextCursor);
        }

        function bindCharacterFilter(input, specialCharacters, message) {
            if (!input) return;
            let lastAcceptedValue = input.value;
            input.addEventListener("beforeinput", function (event) {
                if (typeof event.data === "string" && specialCharacters.test(event.data)) {
                    event.preventDefault();
                }
            });
            input.addEventListener("paste", function (event) {
                const pastedValue = event.clipboardData && event.clipboardData.getData("text");
                if (pastedValue && specialCharacters.test(pastedValue)) {
                    event.preventDefault();
                }
            });
            input.addEventListener("input", function () {
                if (specialCharacters.test(input.value)) {
                    input.value = lastAcceptedValue;
                    input.setCustomValidity(message);
                    return;
                }
                input.setCustomValidity("");
                lastAcceptedValue = input.value;
            });
        }

        bindCharacterFilter(
            itemCodeInput,
            /[^A-Za-z0-9]/,
            "Usa solo letras y números en el código."
        );
        bindCharacterFilter(
            itemNameInput,
            /[^A-Za-zÀ-ÖØ-öø-ÿ0-9 ]/,
            "Usa solo letras, números y espacios en el nombre."
        );

        setUpSubaccountAutocomplete(subaccountInput);
        if (ivaSelect) {
            try {
                activeIvas = await API.sales.getActiveIvas();
            } catch (error) {
                ivaSelect.innerHTML = '<option value="">Tarifas de IVA no disponibles</option>';
                ivaSelect.disabled = true;
                if (submitButton) submitButton.disabled = true;
                showError(error);
                return;
            }
            if (!activeIvas.length) {
                ivaSelect.innerHTML = '<option value="">No hay tarifas de IVA vigentes</option>';
                ivaSelect.disabled = true;
                if (submitButton) submitButton.disabled = true;
                showError(new Error("No hay tarifas de IVA activas y vigentes disponibles."));
                return;
            }
            ivaSelect.innerHTML = '<option value="">Selecciona la tarifa de IVA</option>' +
                activeIvas.map(function (iva) {
                    return '<option value="' + escapeHTML(iva.id) + '">' +
                        escapeHTML(iva.name || iva.id) +
                    '</option>';
                }).join("");
        }

        function updateCalculatedTotal() {
            if (!totalOutput || !salePriceInput || salePriceInput.value === "") {
                if (totalOutput) totalOutput.textContent = "Valor calculado";
                if (ivaBreakdownOutput) ivaBreakdownOutput.textContent = "";
                return;
            }

            const salePrice = parseMoneyInput(salePriceInput.value);
            if (!Number.isFinite(salePrice)) {
                totalOutput.textContent = "Valor calculado";
                if (ivaBreakdownOutput) ivaBreakdownOutput.textContent = "";
                return;
            }

            const selectedIva = activeIvas.find(function (iva) {
                return iva.id === (ivaSelect ? ivaSelect.value : "");
            });
            if (!selectedIva) {
                totalOutput.textContent = "Selecciona una tarifa de IVA";
                if (ivaBreakdownOutput) {
                    ivaBreakdownOutput.textContent = "El total se calculará al seleccionar una tarifa.";
                }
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
            const base = roundMoney(salePrice * (1 - percentage / 100));
            const ivaAmount = roundMoney(base * selectedIva.rate);
            const total = roundMoney(base + ivaAmount);
            totalOutput.textContent = "$ " + totalFormatter.format(total);
            if (ivaBreakdownOutput) {
                const baseLabel = appliesDiscount && percentage > 0
                    ? "Base después del descuento"
                    : "Precio base";
                ivaBreakdownOutput.textContent =
                    baseLabel + ": $ " + totalFormatter.format(base) +
                    " · IVA " + formatPercent(selectedIva.rate) + ": $ " +
                    totalFormatter.format(ivaAmount);
            }
        }

        if (ivaSelect) {
            ivaSelect.addEventListener("change", updateCalculatedTotal);
        }

        if (costInput && salePriceInput) {
            const priceHelp = form.querySelector("#ayuda-precio-articulo");
            function updateCostWarning() {
                const cost = parseMoneyInput(costInput.value);
                const salePrice = parseMoneyInput(salePriceInput.value);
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
                let lastAcceptedValue = input.value;
                const specialCharacters = /[^\d.,]/;
                input.addEventListener("beforeinput", function (event) {
                    if (typeof event.data === "string" && specialCharacters.test(event.data)) {
                        event.preventDefault();
                    }
                });
                input.addEventListener("paste", function (event) {
                    const pastedValue = event.clipboardData && event.clipboardData.getData("text");
                    if (pastedValue && specialCharacters.test(pastedValue)) {
                        event.preventDefault();
                    }
                });
                input.addEventListener("input", function () {
                    if (specialCharacters.test(input.value)) {
                        input.value = lastAcceptedValue;
                        input.setCustomValidity("Usa solo números, puntos y comas en el monto.");
                        return;
                    }
                    input.setCustomValidity("");
                    if (input.selectionStart === input.selectionEnd) {
                        formatMoneyInput(input, input === costInput, true);
                    } else {
                        validateMoneyInput(input, 0, input === costInput);
                    }
                    updateCostWarning();
                    updateCalculatedTotal();
                    lastAcceptedValue = input.value;
                });
                input.addEventListener("blur", function () {
                    formatMoneyInput(input, input === costInput, false);
                    updateCostWarning();
                    updateCalculatedTotal();
                    lastAcceptedValue = input.value;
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
            validateMoneyInput(costInput, 0, true);
            validateMoneyInput(salePriceInput, 0, false);
            if (!form.reportValidity()) return;

            const allOptionGroups = Array.from(form.querySelectorAll("fieldset.catalogo-opciones"));
            const selectedOption = function (group) {
                return group && group.querySelector('button[aria-pressed="true"]');
            };
            const typeGroup = allOptionGroups[0];
            const discGroup = allOptionGroups.find(function (group) {
                return /descuento/i.test(group.querySelector("legend").textContent);
            });
            const statusGroup = allOptionGroups[allOptionGroups.length - 1];
            const appliesDiscount = selectedOption(discGroup)
                .textContent.trim().toLowerCase() === "sí";
            const payload = {
                codigo: form.querySelector("#codigo-articulo").value.trim(),
                nombre: form.querySelector("#nombre-articulo").value.trim(),
                descripcion: form.querySelector("#descripcion-articulo").value.trim(),
                tipo: selectedOption(typeGroup).textContent.trim(),
                subcuenta: subaccountInput ? subaccountInput.value.trim() : "",
                costo: String(parseMoneyInput(costInput.value)),
                precio: String(parseMoneyInput(salePriceInput.value)),
                id_iva: ivaSelect ? ivaSelect.value : "",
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

    async function initialize() {
        if (API && API.session && typeof API.session.protegerAccesoVentas === "function") {
            const ok = await API.session.protegerAccesoVentas();
            if (!ok) return;
        } else if (API && API.session && typeof API.session.exigirEmpresaSeleccionada === "function") {
            if (!API.session.exigirEmpresaSeleccionada()) return;
        }

        try {
            applyRolePermissionsUI();
            await bindCatalogPriceRules();
            renderClients();
            renderItems();
            renderItemDetail();
            renderSales();
            renderClientDetail();
            renderInvoice();
            bindListControls();
            await setUpClientForm();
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