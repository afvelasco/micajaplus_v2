/*
    * Validación del formulario "Nuevo proveedor".
    */
(function () {
    "use strict";

    const formulario = document.getElementById("formulario_nuevo_proveedor");
    if (!formulario) return;

    // Misma expresión que usa el backend para validar el correo.
    const REGEX_CORREO = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

    const controles = Array.from(formulario.querySelectorAll("input, select, textarea"))
        .filter(control => !["hidden", "button", "submit", "reset"].includes(control.type));

    const tocados = new WeakSet();
    let hayCambios = false;

    const sinSoloEspacios = valor => (valor && !valor.trim() ? "No puede contener solo espacios." : "");

    // Reglas adicionales a las nativas (required, pattern, maxlength).
    // Devuelven "" si el valor es correcto. Un campo vacío lo resuelve "required".
    const reglas = {
        razon_social: sinSoloEspacios,
        nombre_comercial: sinSoloEspacios,
        direccion_proveedor: sinSoloEspacios,
        nombre_representante: sinSoloEspacios,
        nombre_titular: sinSoloEspacios,

        correo_proveedor(valor) {
            const correo = valor.trim();
            if (!correo) return "";
            if (correo.length > 255) return "El correo no puede superar 255 caracteres.";
            if (!REGEX_CORREO.test(correo)) {
                return "Escribe un correo válido, por ejemplo: contabilidad@empresa.com";
            }
            return "";
        },

        ciudad_proveedor(valor) {
            const texto = valor.trim();
            if (!texto) return "";
            const opciones = Array.from(document.querySelectorAll("#lista-ciudades option"));
            if (!opciones.length) {
                return "No se pudo cargar la lista de ciudades. Recarga la página.";
            }
            const existe = opciones.some(op => op.value.toLowerCase() === texto.toLowerCase());
            return existe ? "" : "Elige una ciudad de la lista (ej: Palmira, Valle del Cauca).";
        }
    };

    function mensajeNativo(control) {
        const v = control.validity;
        if (v.valid) return "";
        if (v.valueMissing) {
            return control.tagName === "SELECT" ? "Selecciona una opción." : "Este campo es obligatorio.";
        }
        if (v.patternMismatch) return control.title || "El formato no es válido.";
        if (v.tooShort) return `Debe tener al menos ${control.minLength} caracteres.`;
        if (v.tooLong) return `No puede superar ${control.maxLength} caracteres.`;
        if (v.typeMismatch) return "El formato no es válido.";
        return control.validationMessage;
    }

    // Devuelve el mensaje de error actual ("" si el campo es válido).
    function evaluar(control) {
        // Los teléfonos ya los valida parametros.js (data-telefono): solo leemos su estado.
        if (control.hasAttribute("data-telefono")) {
            return control.validity.customError ? control.validationMessage : mensajeNativo(control);
        }

        control.setCustomValidity("");
        let mensaje = "";
        if (!control.readOnly && reglas[control.id]) mensaje = reglas[control.id](control.value);
        if (!mensaje) mensaje = mensajeNativo(control);
        control.setCustomValidity(mensaje);
        return mensaje;
    }

    function pintar(control) {
        const campo = control.closest(".campo");
        if (!campo) {
            evaluar(control);
            return;
        }

        const mensaje = evaluar(control);
        let aviso = campo.querySelector(":scope > .mensaje-error");

        if (!mensaje || !tocados.has(control)) {
            campo.classList.remove("campo--error");
            control.removeAttribute("aria-invalid");
            control.removeAttribute("aria-describedby");
            if (aviso) aviso.remove();
            return;
        }

        if (!aviso) {
            aviso = document.createElement("small");
            aviso.className = "mensaje-error";
            aviso.id = `error_${control.id}`;
            aviso.setAttribute("role", "alert");
            campo.appendChild(aviso);
        }
        aviso.textContent = mensaje;
        campo.classList.add("campo--error");
        control.setAttribute("aria-invalid", "true");
        control.setAttribute("aria-describedby", aviso.id);
    }

    // Limpia espacios sobrantes y pasa el correo a minúsculas (el backend hace lo mismo).
    function normalizar(control) {
        if (control.readOnly || !["text", "email", "tel"].includes(control.type)) return;
        let valor = control.value.trim().replace(/\s{2,}/g, " ");
        if (control.id === "correo_proveedor") valor = valor.replace(/\s+/g, "").toLowerCase();
        if (valor !== control.value) control.value = valor;
    }

    controles.forEach(control => {
        control.addEventListener("input", () => pintar(control));
        control.addEventListener("change", () => {
            tocados.add(control);
            pintar(control);
        });
        control.addEventListener("blur", () => {
            normalizar(control);
            tocados.add(control);
            pintar(control);
        });
        // Se dispara en todos los campos inválidos cuando se intenta guardar.
        control.addEventListener("invalid", () => {
            tocados.add(control);
            pintar(control);
        });
    });

    // Cualquier edición del usuario marca el formulario como "con cambios".
    formulario.addEventListener("input", () => { hayCambios = true; });
    formulario.addEventListener("change", () => { hayCambios = true; });

    // proveedores.js llama a reset() al abrir "Nuevo proveedor" y tras guardar.
    formulario.addEventListener("reset", () => {
        hayCambios = false;
        setTimeout(() => {
            controles.forEach(control => {
                tocados.delete(control);
                pintar(control);
            });
        }, 0);
    });

    // Confirmar antes de salir si hay datos sin guardar.
    document
        .querySelectorAll("#volver_historial_nuevo_proveedor, #acciones_nuevo_proveedor a")
        .forEach(enlace => {
            enlace.addEventListener("click", evento => {
                if (!hayCambios) return;
                if (!window.confirm("Tienes datos sin guardar. ¿Deseas salir de todos modos?")) {
                    evento.preventDefault();
                    return;
                }
                hayCambios = false;
            });
        });

    // También al cerrar o recargar la pestaña con el formulario abierto.
    window.addEventListener("beforeunload", evento => {
        if (hayCambios && window.location.hash === "#nuevo_proveedor") {
            evento.preventDefault();
            evento.returnValue = "";
        }
    });
})();