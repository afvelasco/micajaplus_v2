(function () {
    "use strict";

    /* Solo números (documento/NIT, dígito de verificación, cuentas). */
    document.querySelectorAll("[data-solo-numeros]").forEach(campo => {
        campo.addEventListener("input", () => {
            campo.value = campo.value.replace(/\D/g, "");
        });
    });

    /* Teléfono: 10 dígitos y debe iniciar en 3. */
    document.querySelectorAll("[data-telefono]").forEach(campo => {
        const validar = () => {
            campo.value = campo.value.replace(/\D/g, "").slice(0, 10);
            const valor = campo.value;
            let mensaje = "";
            if (valor && valor[0] !== "3") mensaje = "El teléfono debe iniciar en 3.";
            else if (valor && valor.length !== 10) mensaje = "El teléfono debe tener 10 dígitos.";
            campo.setCustomValidity(mensaje);
        };
        campo.addEventListener("input", validar);
        validar();
    });
})();

const porcentaje = document.getElementById("porcentaje_rte_ica");

porcentaje?.addEventListener("input", function () {
    if (this.value > 100) {
        this.value = 100;
    }
});
