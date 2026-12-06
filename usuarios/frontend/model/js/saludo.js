(() => {
    "use strict";

    const mostrarSaludo = () => {
        const elemento = document.getElementById("saludo");
        if (!elemento) return;

        const hora = new Date().getHours();
        let saludo = "Buenas noches";
        if (hora >= 6 && hora < 12) {
            saludo = "Buenos días";
        } else if (hora >= 12 && hora < 19) {
            saludo = "Buenas tardes";
        }
        elemento.textContent = saludo;
    };

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", mostrarSaludo);
    } else {
        mostrarSaludo();
    }
})();
