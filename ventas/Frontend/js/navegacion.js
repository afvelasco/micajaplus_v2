(function () {
    "use strict";

    const links = [
        { id: "clientes", label: "Clientes", href: "clientes.html", icon: "fa-users", match: /clientes|detalle_cliente|añadir_cliente/ },
        { id: "ventas", label: "Ventas y facturas", href: "ventas.html", icon: "fa-file-invoice-dollar", match: /ventas|facturas|añadir_venta/ }
    ];

    function escapeHTML(value) {
        return String(value == null ? "" : value).replace(/[&<>"']/g, function (ch) {
            return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch];
        });
    }

    function currentPage() {
        return location.pathname.split(/[\\/]/).pop().toLowerCase();
    }

    function goTo(href) {
        location.href = href;
    }

    function addFloatingAction(label, href, icon) {
        const action = document.createElement("a");
        action.href = href;
        action.id = "accion-flotante";
        action.innerHTML = '<i class="fa-solid ' + escapeHTML(icon) + '"></i> ' + escapeHTML(label);
        action.style.cssText = "position:fixed;right:28px;bottom:24px;z-index:20;background:#0c4160;color:#fff;padding:13px 20px;border-radius:28px;text-decoration:none;font-weight:700;box-shadow:0 4px 12px #011e3140;display:flex;align-items:center;gap:9px";
        document.body.appendChild(action);
    }

    function setUpMenu() {
        const menu = document.createElement("aside");
        const session = window.AppAPI ? window.AppAPI.session : null;
        const usuario = session ? session.getUsuario() : null;
        const userName = usuario ? escapeHTML(usuario.nombre) : "Sin sesión";
        const nitValue = session && session.getNit ? session.getNit() : "";
        const nitLabel = nitValue ? "NIT " + escapeHTML(nitValue) : "";
        menu.id = "menu-lateral";
        menu.setAttribute("aria-label", "Navegación principal");
        const page = currentPage();
        const navItems = links.map(function (item) {
            const active = item.match.test(page);
            return '<li id="menu-modulo-' + escapeHTML(item.id) + '" data-active="' + String(active) + '"><a href="' + escapeHTML(item.href) + '"><i class="fa-solid ' + escapeHTML(item.icon) + '"></i><span>' + escapeHTML(item.label) + '</span></a></li>';
        }).join("");
        menu.innerHTML = '<div id="menu-cabecera"><div id="menu-logo"><i class="fa-solid fa-cash-register"></i></div><div id="menu-marca"><h2>Mi Caja PLUS</h2><span>GESTIÓN COMERCIAL</span></div></div>' +
            '<nav id="menu-navegacion"><p id="menu-titulo-seccion">MÓDULOS</p><ul id="menu-lista">' + navItems + '</ul></nav>' +
            '<div id="menu-pie"><div id="menu-estado"><span id="menu-punto-estado"></span><div><strong>' + userName + '</strong><p>' + nitLabel + '</p></div></div><p id="menu-version"><a href="#" id="cerrar-sesion" style="color:inherit">Cerrar sesión</a></p></div>';
        document.body.appendChild(menu);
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
            if (window.innerWidth > 768) closeMenu();
        });
    }

    function setUpPageActions() {
        const page = currentPage();
        if (page === "clientes.html") addFloatingAction("Añadir cliente", "añadir_cliente.html", "fa-plus");
        const newSale = document.querySelector("#boton-nueva-venta");
        if (newSale) newSale.href = "añadir_venta.html";

        const backTarget = /detalle_cliente|añadir_cliente/.test(page) ? "clientes.html" : "ventas.html";
        document.querySelectorAll("#contenedor-principal > div:first-child button").forEach(function (button) {
            button.addEventListener("click", function () { goTo(backTarget); });
        });
        document.querySelectorAll("#cancelar-cliente").forEach(function (button) {
            button.addEventListener("click", function () { goTo(backTarget); });
        });
        const invoiceBack = document.querySelector("#contenido-factura > div:last-child a");
        if (invoiceBack) invoiceBack.href = "ventas.html";
    }

    function setUpCardNavigation() {
        document.addEventListener("click", function (event) {
            const clientCard = event.target.closest("#lista-clientes [data-client-id]");
            if (clientCard && clientCard.dataset.clientId) {
                goTo("detalle_cliente.html?cliente=" + encodeURIComponent(clientCard.dataset.clientId));
                return;
            }
        });
        document.addEventListener("keydown", function (event) {
            if (event.key !== "Enter" && event.key !== " ") return;
            const card = event.target.closest("#lista-clientes [data-client-id]");
            if (card) {
                event.preventDefault();
                card.click();
            }
        });
    }

    document.addEventListener("DOMContentLoaded", function () {
        setUpMenu();
        setUpPageActions();
        setUpCardNavigation();
    });
}());
