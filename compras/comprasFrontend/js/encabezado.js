function actualizarEmpresaEnEncabezado() {
    const etiqueta = document.getElementById("empresa-activa-encabezado");
    if (!etiqueta) return;

    const session = window.AppAPI && window.AppAPI.session;
    let empresa = session && typeof session.getEmpresa === "function"
        ? session.getEmpresa()
        : null;
    let nit = session && typeof session.getNit === "function"
        ? session.getNit()
        : "";

    if (!nit) {
        nit = (sessionStorage.getItem("empresa_activa_agw") || sessionStorage.getItem("id_empresa_activa") || "").trim();
    }
    if (!empresa && nit) {
        try {
            const empresasRaw = sessionStorage.getItem("empresas_agw") || localStorage.getItem("empresas_agw") || "[]";
            const empresas = JSON.parse(empresasRaw);
            empresa = Array.isArray(empresas)
                ? empresas.find(registro => registro && String(registro.nit).trim() === nit) || null
                : null;
        } catch (error) {
            empresa = null;
        }
    }

    const nombre = empresa && (empresa.nombre_comercial || empresa.razon_social);

    if (nombre && nit) {
        etiqueta.textContent = `${nombre} · NIT ${nit}`;
    } else if (nombre) {
        etiqueta.textContent = nombre;
    } else if (nit) {
        etiqueta.textContent = `NIT ${nit}`;
    } else {
        etiqueta.textContent = "Empresa no seleccionada";
    }
}

document.addEventListener("DOMContentLoaded", actualizarEmpresaEnEncabezado);
