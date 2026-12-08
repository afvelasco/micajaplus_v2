(function () {
  "use strict";

  function getActiveNit() {
    return (
      sessionStorage.getItem("id_empresa_activa") ||
      sessionStorage.getItem("empresa_activa_agw") ||
      ""
    ).trim();
  }

  function initMenu() {
    const menu = document.getElementById("menu-lateral");
    if (!menu) return;

    const page = (document.body.dataset.menu || location.pathname.split("/").pop()).toLowerCase();
    const nit = getActiveNit();
    const hasCompany = /^\d{1,11}$/.test(nit);

    const groups = [
      {
        titulo: "Empresas",
        links: [
          ["Información de empresa", "/empresas/frontend/informacion_empresa.html", true],
          ["Gestión de IVA", "/empresas/frontend/iva.html", false],
          ["Cambiar de empresa", "/empresas/frontend/dashboard_principal.html", false]
        ]
      },
      {
        titulo: "Compras",
        links: [
          ["Compras", "/compras/comprasFrontend/compras.html", true],
          ["Proveedores", "/compras/comprasFrontend/proveedores.html", true],
          ["Catálogo", "/compras/comprasFrontend/catalogo.html", true]
        ]
      },
      {
        titulo: "Ventas",
        links: [
          ["Ventas", "/ventas/Frontend/screen_ventas/ventas.html", true],
          ["Clientes", "/ventas/Frontend/screen_ventas/clientes.html", true],
          ["Productos y servicios", "/ventas/Frontend/screen_ventas/servicios_productos.html", true]
        ]
      },
      {
        titulo: "Usuarios",
        links: [
          ["Crear usuarios", "/x/crea_usuarios.html", false],
          ["Vincular usuarios", "/x/vincular_usuario.html", false]
        ]
      }
    ];

    const nameFromHref = href => new URL(href, location.origin).pathname.split("/").pop().toLowerCase();

    const html = groups.map(group => {
      const active = group.links.some(link => nameFromHref(link[1]) === page);
      const links = group.links.map(link => {
        const [label, href, requiresCompany] = link;
        const isActive = nameFromHref(href) === page;
        const locked = requiresCompany && !hasCompany;
        return `<li${locked ? ' hidden' : ''}><a href="${href}"${isActive ? ' class="enlace-activo"' : ''}>${label}</a></li>`;
      }).join("");

      return `<div class="modulo_menu${active ? " modulo_activo abierta" : ""}">` +
        `<a href="#" class="enlace_modulo" aria-expanded="${active}">${group.titulo}</a>` +
        `<ul class="submenu">${links}</ul></div>`;
    }).join("");

    menu.innerHTML =
      '<div id="zona_marca">' +
      '<div id="logo"><figure><img src="/compras/comprasFrontend/componentes/simbolo_micaja+.png" alt="Logo MiCaja+"></figure></div>' +
      '<div id="texto_marca"><h2>MiCaja+</h2><p>Gestión Contable</p></div></div>' +
      '<nav class="navegacion-principal"><p>MENÚ PRINCIPAL</p>' + html +
      '<button type="button" class="boton-cerrar-sesion" data-logout>Cerrar sesión</button></nav>';

    menu.querySelectorAll(".enlace_modulo").forEach(link => {
      link.addEventListener("click", event => {
        event.preventDefault();
        const item = link.closest(".modulo_menu");
        const open = !item.classList.contains("abierta");
        menu.querySelectorAll(".modulo_menu").forEach(other => {
          other.classList.remove("abierta");
          other.querySelector(".enlace_modulo").setAttribute("aria-expanded", "false");
        });
        if (open) {
          item.classList.add("abierta");
          link.setAttribute("aria-expanded", "true");
        }
      });
    });

    menu.querySelector("[data-logout]")?.addEventListener("click", () => {
      ["token", "token_agw", "usuario", "usuario_agw", "empresas_agw", "empresa_activa_agw", "id_empresa_activa"].forEach(key => sessionStorage.removeItem(key));
      location.href = "/x/l";
    });

    const button = document.getElementById("boton-menu");
    if (button) button.addEventListener("click", () => {
      document.body.classList.toggle("menu-abierto");
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initMenu);
  } else {
    initMenu();
  }
})();
