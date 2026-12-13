(function () {
  "use strict";

  const PERMISOS_MODULOS = Object.freeze({
    empresas: ["CONTADOR", "AUXILIAR", "TESORERO", "FACTURADOR", "ALMACEN", "VENDEDORES"],
    compras: ["CONTADOR", "AUXILIAR", "ALMACEN"],
    ventas: ["CONTADOR", "AUXILIAR", "FACTURADOR", "VENDEDORES"],
    usuarios: ["CONTADOR"],
    iva: ["CONTADOR"]
  });

  function getActiveNit() {
    return (
      sessionStorage.getItem("id_empresa_activa") ||
      sessionStorage.getItem("empresa_activa_agw") ||
      ""
    ).trim();
  }

  function obtenerRolesSesion() {
    const nit = getActiveNit();
    let rolGlobal = String(sessionStorage.getItem("rol_global_agw") || "").trim().toUpperCase();
    if (!rolGlobal && window.ComprasDatosAPI && typeof window.ComprasDatosAPI.obtenerRolGlobal === "function") {
      rolGlobal = String(window.ComprasDatosAPI.obtenerRolGlobal() || "").trim().toUpperCase();
    }
    if (!rolGlobal) {
      for (const clave of ["usuario_agw", "usuario", "micajaplus.usuario", "micajaplus_usuario"]) {
        const crudo = sessionStorage.getItem(clave) || localStorage.getItem(clave);
        if (!crudo) continue;
        try {
          const usr = JSON.parse(crudo);
          const r = String(usr?.rol || "").trim().toUpperCase();
          if (r) {
            rolGlobal = r;
            break;
          }
        } catch {
          /* noop */
        }
      }
    }

    let rolEmpresa = "";
    if (window.ComprasDatosAPI && typeof window.ComprasDatosAPI.obtenerRolActual === "function") {
      rolEmpresa = String(window.ComprasDatosAPI.obtenerRolActual() || "").trim().toUpperCase();
    }
    if (!rolEmpresa) {
      rolEmpresa = String(sessionStorage.getItem("rol_compras") || "").trim().toUpperCase();
    }
    if (!rolEmpresa && nit) {
      const empresasRaw = sessionStorage.getItem("empresas_agw") || localStorage.getItem("empresas_agw");
      if (empresasRaw) {
        try {
          const lista = JSON.parse(empresasRaw);
          if (Array.isArray(lista)) {
            const emp = lista.find(item => String(item?.nit || item?.nit_empresa || "").trim() === nit);
            rolEmpresa = String(emp?.rol_en_empresa || emp?.rol || "").trim().toUpperCase();
          }
        } catch {
          /* noop */
        }
      }
    }

    const rolEfectivo = (nit ? (rolEmpresa || rolGlobal) : rolGlobal) || rolEmpresa;
    return {
      rolGlobal: rolGlobal || rolEfectivo,
      rolEfectivo
    };
  }

  function tienePermiso(rol, rolesPermitidos) {
    if (!Array.isArray(rolesPermitidos) || rolesPermitidos.length === 0) return true;
    if (!rol) return false;
    return rolesPermitidos.includes(rol);
  }

  let toggleBotonRegistrado = false;

  function initMenu() {
    const menu = document.getElementById("menu-lateral");
    if (!menu) return;

    const page = (document.body.dataset.menu || location.pathname.split("/").pop()).toLowerCase();
    const nit = getActiveNit();
    const hasCompany = /^\d{1,11}$/.test(nit);
    const { rolGlobal, rolEfectivo } = obtenerRolesSesion();

    const groups = [
      {
        titulo: "Empresas",
        roles: PERMISOS_MODULOS.empresas,
        ambitoGlobal: false,
        links: [
          ["Información de empresa", "/empresas/frontend/informacion_empresa.html", true, PERMISOS_MODULOS.empresas, false],
          ["Gestión de IVA", "/empresas/frontend/iva.html", false, PERMISOS_MODULOS.iva, true],
          ["Cambiar de empresa", "/empresas/frontend/dashboard_principal.html", false, PERMISOS_MODULOS.empresas, false]
        ]
      },
      {
        titulo: "Compras",
        roles: PERMISOS_MODULOS.compras,
        ambitoGlobal: false,
        links: [
          ["Compras", "/compras/comprasFrontend/compras.html", true, PERMISOS_MODULOS.compras, false],
          ["Proveedores", "/compras/comprasFrontend/proveedores.html", true, PERMISOS_MODULOS.compras, false],
          ["Productos y servicios", "/compras/comprasFrontend/catalogo.html", true, PERMISOS_MODULOS.compras, false]
        ]
      },
      {
        titulo: "Ventas",
        roles: PERMISOS_MODULOS.ventas,
        ambitoGlobal: false,
        links: [
          ["Ventas", "/ventas/Frontend/screen_ventas/ventas.html", true, PERMISOS_MODULOS.ventas, false],
          ["Clientes", "/ventas/Frontend/screen_ventas/clientes.html", true, PERMISOS_MODULOS.ventas, false],
          ["Productos y servicios", "/ventas/Frontend/screen_ventas/servicios_productos.html", true, PERMISOS_MODULOS.ventas, false]
        ]
      },
      {
        titulo: "Usuarios",
        roles: PERMISOS_MODULOS.usuarios,
        ambitoGlobal: true,
        links: [
          ["Crear usuarios", "/x/crea_usuarios.html", false, PERMISOS_MODULOS.usuarios, true],
          ["Vincular usuarios", "/x/vincular_usuario.html", false, PERMISOS_MODULOS.usuarios, true]
        ]
      }
    ];

    const nameFromHref = href => new URL(href, location.origin).pathname.split("/").pop().toLowerCase();

    const gruposVisibles = groups
      .filter(group => tienePermiso(group.ambitoGlobal ? rolGlobal : rolEfectivo, group.roles))
      .map(group => ({
        ...group,
        links: group.links.filter(link => tienePermiso(link[4] ? rolGlobal : rolEfectivo, link[3]))
      }))
      .filter(group => group.links.length > 0);

    const html = gruposVisibles.map(group => {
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

    const button = document.getElementById("boton-menu");
    if (button && !toggleBotonRegistrado) {
      toggleBotonRegistrado = true;
      button.addEventListener("click", () => {
        document.body.classList.toggle("menu-abierto");
      });
    }
  }

  window.addEventListener("compras:sesion-verificada", initMenu);

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initMenu);
  } else {
    initMenu();
  }
})();
