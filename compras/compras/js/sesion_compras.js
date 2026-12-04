"use strict";

(function () {
    const CLAVE_TOKEN = "token_agw";
    const CLAVE_TOKEN_ALT = "token";
    const CLAVE_EMPRESA = "empresa_activa_agw";
    const CLAVE_EMPRESA_EMPRESAS = "id_empresa_activa";
    const CLAVE_EMPRESAS = "empresas_agw";

    const token = sessionStorage.getItem(CLAVE_TOKEN)
        || sessionStorage.getItem(CLAVE_TOKEN_ALT);
    const nit = sessionStorage.getItem(CLAVE_EMPRESA_EMPRESAS)
        || sessionStorage.getItem(CLAVE_EMPRESA);

    if (!token) {
        const login = "../../usuarios/frontend/model/index.html";
        location.replace(login);
        return;
    }

    if (!nit) {
        location.replace("../../empresas/frontend/dashboard_principal.html");
        return;
    }

    sessionStorage.setItem(CLAVE_EMPRESA, nit);
    sessionStorage.setItem(CLAVE_EMPRESA_EMPRESAS, nit);

    let empresas = [];
    try {
        empresas = JSON.parse(sessionStorage.getItem(CLAVE_EMPRESAS) || "[]");
    } catch (_error) {
        empresas = [];
    }

    const empresa = empresas.find((registro) =>
        registro && String(registro.nit).trim() === String(nit).trim()
    );
    const nombre = empresa
        ? (empresa.nombre_comercial || empresa.razon_social || `Empresa ${nit}`)
        : `Empresa ${nit}`;

    document.querySelectorAll("#nombre_empresa").forEach((elemento) => {
        elemento.textContent = nombre;
    });
})();
