(function () {
    "use strict";

    const links = [
        { id: "clientes", label: "Clientes", href: "clientes.html", match: /clientes|detalle_cliente|añadir_cliente/ },
        { id: "catalogo", label: "Productos y servicios", href: "servicios_productos.html", match: /servicios_productos|detalle_producto_servicio|añadir_producto_servicio/ }
    ];

    function escapeHTML(value) {
        return String(value == null ? "" : value).replace(/[&<>"']/g, function (ch) {
            return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch];
        });
    }

    function currentPage() {
        return decodeURIComponent(location.pathname.split(/[\/]/).pop() || "").toLowerCase();
    }

    function currentFullLocation() {
        return currentPage() + decodeURIComponent(location.search || "").toLowerCase();
    }

    function goTo(href) {
        location.href = href;
    }

    function readStoredValue(keys) {
        for (let i = 0; i < keys.length; i += 1) {
            const value = sessionStorage.getItem(keys[i]) || localStorage.getItem(keys[i]);
            if (value && value.trim()) return value.trim();
        }
        return "";
    }

    function getActiveCompany() {
        const session = window.AppAPI && window.AppAPI.session;
        let company = session && typeof session.getEmpresa === "function" ? session.getEmpresa() : null;
        let nit = session && typeof session.getNit === "function"
            ? session.getNit()
            : readStoredValue(["id_empresa_activa", "empresa_activa_agw", "micajaplus.nit", "micajaplus_nit_empresa"]);

        if (!nit) nit = readStoredValue(["id_empresa_activa", "empresa_activa_agw", "micajaplus.nit", "micajaplus_nit_empresa"]);
        function companyMatchesNit(candidate) {
            if (!candidate) return false;
            const candidateNit = String(candidate.nit || candidate.nit_empresa || "").trim();
            return Boolean(nit && candidateNit === nit);
        }
        if (!companyMatchesNit(company)) company = null;

        if (!company) {
            const companyRaw = readStoredValue(["micajaplus_empresa", "micajaplus.empresa"]);
            if (companyRaw) {
                try {
                    company = JSON.parse(companyRaw);
                } catch (error) {
                    company = null;
                }
            }
            if (!companyMatchesNit(company)) company = null;
        }

        if (!company && nit) {
            const companiesRaw = readStoredValue(["empresas_agw"]);
            if (companiesRaw) {
                try {
                    const companies = JSON.parse(companiesRaw);
                    if (Array.isArray(companies)) {
                        company = companies.find(function (item) {
                            return String(item.nit || item.nit_empresa || "").trim() === nit;
                        }) || null;
                    }
                } catch (error) {
                    company = null;
                }
            }
        }

        return company;
    }

    function getHeaderCompanyLabel() {
        const session = window.AppAPI && window.AppAPI.session;
        const company = getActiveCompany();
        let nit = session && typeof session.getNit === "function" ? session.getNit() : "";
        if (!nit) nit = readStoredValue(["id_empresa_activa", "empresa_activa_agw", "micajaplus.nit", "micajaplus_nit_empresa"]);

        const name = company && (company.nombre_comercial || company.razon_social);
        const companyNit = nit || (company && (company.nit || company.nit_empresa));
        if (name && companyNit) return name + " · NIT " + companyNit;
        if (name) return name;
        if (companyNit) return "NIT " + companyNit;
        return "Empresa no seleccionada";
    }

    function setHeaderCompanyLabel() {
        const headerContent = document.querySelector("#barra-superior > div > div, #barra-superior-simple > div > div");
        const title = headerContent && headerContent.querySelector("h1");
        if (!title) return;

        let companyLabel = headerContent.querySelector("#empresa-activa-encabezado");
        if (!companyLabel) {
            companyLabel = document.createElement("span");
            companyLabel.id = "empresa-activa-encabezado";
            title.insertAdjacentElement("afterend", companyLabel);
        }
        companyLabel.textContent = getHeaderCompanyLabel();
    }

    const PERMISOS_MODULOS = {
        empresas: ["CONTADOR", "AUXILIAR", "TESORERO", "FACTURADOR", "ALMACEN", "VENDEDORES"],
        compras: ["CONTADOR", "AUXILIAR", "ALMACEN"],
        ventas: ["CONTADOR", "AUXILIAR", "FACTURADOR", "VENDEDORES"],
        usuarios: ["CONTADOR"],
        iva: ["CONTADOR"]
    };

    function obtenerRolesSesionMenu(nit) {
        let rolGlobal = readStoredValue(["rol_global_agw"]);
        if (!rolGlobal) {
            const rawUsr = readStoredValue(["usuario_agw", "usuario", "micajaplus.usuario", "micajaplus_usuario"]);
            if (rawUsr) {
                try {
                    const parsed = JSON.parse(rawUsr);
                    rolGlobal = String((parsed && parsed.rol) || "").trim().toUpperCase();
                } catch (error) {
                    rolGlobal = "";
                }
            }
        }
        if (!rolGlobal) {
            rolGlobal = readStoredValue(["micajaplus.rol", "micajaplus_rol"]).toUpperCase();
        }

        let rolEmpresa = "";
        const activeCompany = getActiveCompany();
        if (activeCompany) {
            rolEmpresa = String(activeCompany.rol_en_empresa || activeCompany.rol || "").trim().toUpperCase();
        }

        const rolEfectivo = (nit ? (rolEmpresa || rolGlobal) : rolGlobal) || rolEmpresa;
        return {
            rolGlobal: (rolGlobal || rolEfectivo).toUpperCase(),
            rolEfectivo: rolEfectivo.toUpperCase()
        };
    }

    function tienePermisoMenu(rol, permitidos, vistaPrevia) {
        if (vistaPrevia) return true;
        if (!Array.isArray(permitidos) || permitidos.length === 0) return true;
        if (!rol) return false;
        return permitidos.indexOf(rol) !== -1;
    }

    function setUpMenu() {
        const menu = document.createElement("header");
        const session = window.AppAPI ? window.AppAPI.session : null;
        const routes = Object.assign({
            selectorEmpresaUrl: "/dashboard_principal.html",
            companyInfoUrl: "/informacion_empresa.html",
            ivaUrl: "/iva.html",
            comprasUrl: "../../../compras/comprasFrontend/compras.html",
            suppliersUrl: "../../../compras/comprasFrontend/proveedores.html",
            comprasCatalogUrl: "../../../compras/comprasFrontend/catalogo.html",
            createUserUrl: "/x/crea_usuarios.html",
            linkUserUrl: "/x/vincular_usuario.html"
        }, window.AppAPI && window.AppAPI.ROUTES ? window.AppAPI.ROUTES : {});
        const nitValue = (session && session.getNit ? session.getNit() : "") || readStoredValue(["id_empresa_activa", "empresa_activa_agw", "micajaplus.nit", "micajaplus_nit_empresa"]);
        const tieneEmpresa = Boolean(nitValue);
        const vistaPrevia = Boolean(session && session.previewMode);
        const rolesSesion = obtenerRolesSesionMenu(nitValue);

        menu.id = "menu-lateral";
        const fullLoc = currentFullLocation();

        const menuGroups = [
            {
                id: "empresas",
                label: "Empresas",
                roles: PERMISOS_MODULOS.empresas,
                ambitoGlobal: false,
                items: [
                    { label: "Información de empresa", href: routes.companyInfoUrl, requiresCompany: true, match: /informacion_empresa/, roles: PERMISOS_MODULOS.empresas, ambitoGlobal: false },
                    { label: "Gestión de IVA", href: routes.ivaUrl, match: /iva/, roles: PERMISOS_MODULOS.iva, ambitoGlobal: true },
                    { label: "Cambiar de empresa", href: routes.selectorEmpresaUrl, match: /dashboard_principal/, roles: PERMISOS_MODULOS.empresas, ambitoGlobal: false }
                ]
            },
            {
                id: "compras",
                label: "Compras",
                roles: PERMISOS_MODULOS.compras,
                ambitoGlobal: false,
                items: [
                    { label: "Compras", href: routes.comprasUrl, match: /compras\.html/, roles: PERMISOS_MODULOS.compras, ambitoGlobal: false },
                    { label: "Proveedores", href: routes.suppliersUrl, match: /proveedores/, roles: PERMISOS_MODULOS.compras, ambitoGlobal: false },
                    { label: "Catálogo", href: routes.comprasCatalogUrl, match: /catalogo\.html/, roles: PERMISOS_MODULOS.compras, ambitoGlobal: false }
                ],
                lockedByCompany: true
            },
            {
                id: "ventas",
                label: "Ventas",
                roles: PERMISOS_MODULOS.ventas,
                ambitoGlobal: false,
                href: "ventas.html",
                match: /ventas|facturas|añadir_venta/,
                items: links,
                lockedByCompany: true
            },
            {
                id: "usuarios",
                label: "Usuarios",
                roles: PERMISOS_MODULOS.usuarios,
                ambitoGlobal: true,
                items: [
                    { label: "Crear usuarios", href: routes.createUserUrl, match: /crea_usuarios/, roles: PERMISOS_MODULOS.usuarios, ambitoGlobal: true },
                    { label: "Vincular usuarios", href: routes.linkUserUrl, match: /vincular_usuario/, roles: PERMISOS_MODULOS.usuarios, ambitoGlobal: true }
                ]
            }
        ];

        const gruposVisibles = menuGroups
            .filter(function (group) {
                const rolEval = group.ambitoGlobal ? rolesSesion.rolGlobal : rolesSesion.rolEfectivo;
                return tienePermisoMenu(rolEval, group.roles, vistaPrevia);
            })
            .map(function (group) {
                return Object.assign({}, group, {
                    items: group.items.filter(function (item) {
                        const rolEval = item.ambitoGlobal ? rolesSesion.rolGlobal : rolesSesion.rolEfectivo;
                        return tienePermisoMenu(rolEval, item.roles, vistaPrevia);
                    })
                });
            })
            .filter(function (group) {
                return Boolean(group.href || group.items.length > 0);
            });

        const moduleItems = gruposVisibles.map(function (group) {
            const active = Boolean((group.match && group.match.test(fullLoc)) || group.items.some(function (item) {
                return item.match && item.match.test(fullLoc);
            }));
            const submenuId = "submenu-" + group.id;

            let submenuItems = "";
            if (!group.items.length) {
                submenuItems = '<li><span class="menu-sin-opciones" aria-disabled="true">Sin opciones disponibles</span></li>';
            } else {
                submenuItems = group.items.map(function (item) {
                    let itemActive = item.match ? item.match.test(fullLoc) : false;
                    const itemLocked = Boolean((group.lockedByCompany || item.requiresCompany) && !tieneEmpresa && !vistaPrevia);
                    const bloqueadoAttr = itemLocked ? ' aria-disabled="true" data-bloqueado-empresa="true" title="Seleccione una empresa primero"' : "";
                    return '<li data-active="' + String(itemActive) + '">' +
                        '<a href="' + escapeHTML(item.href) + '"' +
                        (itemActive ? ' aria-current="page"' : '') +
                        bloqueadoAttr +
                        '><span>' + escapeHTML(item.label) + '</span></a></li>';
                }).join("");
            }

            const groupLinkActive = group.href && currentPage() === group.href.toLowerCase();
            const groupLinkLocked = Boolean(group.href && group.lockedByCompany && !tieneEmpresa && !vistaPrevia);
            const moduleTrigger = group.href
                ? '<div class="menu-desplegable-fila">' +
                '<a class="menu-desplegable-enlace" href="' + escapeHTML(group.href) + '"' +
                (groupLinkActive ? ' aria-current="page"' : '') +
                (groupLinkLocked ? ' aria-disabled="true" data-bloqueado-empresa="true" title="Seleccione una empresa primero"' : '') +
                '><span>' + escapeHTML(group.label) + '</span></a>' +
                '<button type="button" class="menu-desplegable-boton" aria-expanded="' + String(active) +
                '" aria-controls="' + submenuId + '" aria-label="Mostrar u ocultar opciones de ' +
                escapeHTML(group.label) + '"></button></div>'
                : '<button type="button" class="menu-desplegable-boton" aria-expanded="' + String(active) +
                '" aria-controls="' + submenuId + '"><span>' + escapeHTML(group.label) + '</span></button>';

            return '<li id="menu-modulo-' + escapeHTML(group.id) + '" class="opcion-menu' +
                (active ? ' opcion-activa abierta' : '') +
                (group.lockedByCompany && !tieneEmpresa && !vistaPrevia ? ' opcion-bloqueada' : '') + '">' +
                moduleTrigger +
                '<ul id="' + submenuId + '" class="submenu">' + submenuItems + '</ul></li>';
        }).join("");

        menu.innerHTML = '<div id="zona_marca"><div id="logo"><figure><img src="componentes/simbolo_micaja+.png" alt="Logo MiCaja+"></figure></div><div id="texto_marca"><h2>MiCaja+</h2><p>Gestión Contable</p></div></div>' +
            '<nav id="role_navegacion_interfacesdashboard_principal_1" class="navegacion-principal" aria-label="Navegación principal"><p>MENÚ PRINCIPAL</p><ul id="menu-modulos">' + moduleItems + '</ul>' +
            '<button type="button" class="boton-cerrar-sesion" id="cerrar-sesion">Cerrar sesión</button></nav>';
        document.body.appendChild(menu);

        menu.querySelectorAll("#menu-modulos .menu-desplegable-boton").forEach(function (button) {
            button.addEventListener("click", function () {
                const currentItem = button.closest(".opcion-menu");
                const shouldOpen = !currentItem.classList.contains("abierta");
                menu.querySelectorAll("#menu-modulos .opcion-menu").forEach(function (item) {
                    item.classList.remove("abierta");
                    item.querySelector(".menu-desplegable-boton").setAttribute("aria-expanded", "false");
                });
                if (shouldOpen) {
                    currentItem.classList.add("abierta");
                    button.setAttribute("aria-expanded", "true");
                }
            });
        });

        menu.querySelectorAll('[data-bloqueado-empresa="true"]').forEach(function (linkEl) {
            linkEl.addEventListener("click", function (event) {
                event.preventDefault();
                window.alert("Debes seleccionar una empresa antes de continuar.");
                location.href = routes.selectorEmpresaUrl;
            });
        });

        const logoutLink = menu.querySelector("#cerrar-sesion");
        if (logoutLink) logoutLink.addEventListener("click", function (event) {
            event.preventDefault();
            if (window.AppAPI) window.AppAPI.logout();
        });

        const backdrop = document.createElement("div");
        backdrop.id = "menu-backdrop";
        backdrop.setAttribute("aria-hidden", "true");
        document.body.appendChild(backdrop);

        const header = document.querySelector("#barra-superior, #barra-superior-simple");
        const headerContent = header && header.firstElementChild;
        if (!headerContent) return;

        const menuButton = document.createElement("button");
        menuButton.type = "button";
        menuButton.id = "menu-mobile-button";
        menuButton.innerHTML = '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true"><path d="M4 6L20 6M4 18L20 18M4 12L20 12" stroke="#FFFFFF" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"></path></svg>';
        menuButton.setAttribute("aria-label", "Abrir menú de navegación");
        menuButton.setAttribute("aria-controls", "menu-lateral");
        menuButton.setAttribute("aria-expanded", "false");
        headerContent.insertBefore(menuButton, headerContent.firstChild);

        function closeMenu() {
            document.body.dataset.menuOpen = "false";
            menuButton.setAttribute("aria-expanded", "false");
            menuButton.setAttribute("aria-label", "Abrir menú de navegación");
        }

        menuButton.addEventListener("click", function () {
            const isOpen = document.body.dataset.menuOpen !== "true";
            document.body.dataset.menuOpen = String(isOpen);
            menuButton.setAttribute("aria-expanded", String(isOpen));
            menuButton.setAttribute("aria-label", isOpen ? "Cerrar menú de navegación" : "Abrir menú de navegación");
        });
        backdrop.addEventListener("click", closeMenu);
        document.addEventListener("keydown", function (event) {
            if (event.key === "Escape") closeMenu();
        });
        window.addEventListener("resize", function () {
            if (window.innerWidth >= 1200) closeMenu();
        });
    }

    function setUpPageActions() {
        const page = currentPage();
        const newSale = document.querySelector("#boton-nueva-venta");
        if (newSale) newSale.href = "añadir_venta.html";

        let backTarget = "ventas.html";
        if (/detalle_cliente|añadir_cliente/.test(page)) {
            backTarget = "clientes.html";
        } else if (/detalle_producto_servicio|añadir_producto_servicio/.test(page)) {
            backTarget = "servicios_productos.html";
        }

        document.querySelectorAll("#contenedor-principal > nav button").forEach(function (button) {
            button.addEventListener("click", function () { goTo(backTarget); });
        });
        document.querySelectorAll("#cancelar-cliente").forEach(function (button) {
            button.addEventListener("click", function () { goTo("clientes.html"); });
        });
        const invoiceBack = document.querySelector("#contenido-factura > div:last-child a");
        if (invoiceBack) invoiceBack.href = "ventas.html";
    }

    function setUpCardNavigation() {
        document.addEventListener("click", function (event) {
            if (event.target.closest("a, button, input, select")) return;

            const clientCard = event.target.closest("#lista-clientes [data-client-id]");
            if (clientCard && clientCard.dataset.clientId) {
                goTo("detalle_cliente.html?cliente=" + encodeURIComponent(clientCard.dataset.clientId));
                return;
            }

            const saleCard = event.target.closest("#lista-ventas [data-sale-id]");
            if (saleCard && saleCard.dataset.saleId) {
                goTo("facturas.html?factura=" + encodeURIComponent(saleCard.dataset.saleId));
                return;
            }

            const itemCard = event.target.closest("#lista-articulos [data-item-code]");
            if (itemCard && itemCard.dataset.itemCode) {
                goTo("detalle_producto_servicio.html?codigo=" + encodeURIComponent(itemCard.dataset.itemCode));
            }
        });
        document.addEventListener("keydown", function (event) {
            if (event.key !== "Enter" && event.key !== " ") return;
            const card = event.target.closest("#lista-clientes [data-client-id], #lista-ventas [data-sale-id], #lista-articulos [data-item-code]");
            if (card) {
                event.preventDefault();
                card.click();
            }
        });
    }

    document.addEventListener("DOMContentLoaded", function () {
        setHeaderCompanyLabel();
        if (window.AppAPI && window.AppAPI.session && typeof window.AppAPI.session.exigirEmpresaSeleccionada === "function") {
            if (!window.AppAPI.session.exigirEmpresaSeleccionada()) return;
        }
        setUpMenu();
        setUpPageActions();
        setUpCardNavigation();
    });
}());