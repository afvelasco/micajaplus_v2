document.addEventListener('DOMContentLoaded', function () {
  const form = document.getElementById('form-login-empresas');
  if (!form) return;

  const button = form.querySelector('button[type="submit"]');
  const message = document.getElementById('mensaje-login');

  form.addEventListener('submit', async function (event) {
    event.preventDefault();
    if (!form.reportValidity()) return;

    button.disabled = true;
    message.textContent = '';
    try {
      const base = (window.MI_CAJA_API_BASES && window.MI_CAJA_API_BASES.agw)
        || 'http://127.0.0.1:25569';
      const response = await fetch(`${base}/agw/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          identificacion: document.getElementById('identificacion-login').value.trim(),
          contrasena: document.getElementById('contrasena-login').value,
          plataforma: 'WEB'
        })
      });
      const result = await response.json();
      if (!response.ok || !result.ok || !result.token) {
        throw new Error(result.error || 'No se pudo iniciar sesión.');
      }

      sessionStorage.setItem('token', result.token);
      sessionStorage.setItem('token_agw', result.token);
      sessionStorage.setItem('usuario', JSON.stringify(result.usuario || {}));
      sessionStorage.setItem('usuario_agw', JSON.stringify(result.usuario || {}));
      sessionStorage.setItem('empresas_agw', JSON.stringify(result.empresas || []));
      window.location.replace('dashboard_principal.html');
    } catch (error) {
      message.textContent = error.message || 'No se pudo conectar con el servicio de autenticación.';
    } finally {
      button.disabled = false;
    }
  });
});
