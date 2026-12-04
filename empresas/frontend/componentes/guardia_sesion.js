(function () {
  'use strict';

  document.documentElement.style.visibility = 'hidden';

  const tokenDesdeRetorno = new URLSearchParams(window.location.hash.slice(1)).get('token');
  if (tokenDesdeRetorno) {
    sessionStorage.setItem('token', tokenDesdeRetorno);
    sessionStorage.setItem('token_agw', tokenDesdeRetorno);
    window.history.replaceState(
      window.history.state,
      '',
      `${window.location.pathname}${window.location.search}`
    );
  }

  const token = sessionStorage.getItem('token') || sessionStorage.getItem('token_agw') || '';
  const host = window.location.hostname || '127.0.0.1';
  const protocolo = window.location.protocol === 'https:' ? 'https:' : 'http:';
  const agw = (window.MI_CAJA_API_BASES && window.MI_CAJA_API_BASES.agw)
    || `${protocolo}//${host}:8000`;

  function redirigirAlLogin(errorSesion) {
    const login = (window.MI_CAJA_API_BASES && window.MI_CAJA_API_BASES.loginUsuarios)
      || `${protocolo}//${host}:8000/index.html`;
    const destino = new URL(login, window.location.href);
    const retorno = new URL(window.location.href);
    retorno.hash = '';
    destino.searchParams.set('return_to', retorno.toString());
    if (errorSesion) {
      destino.searchParams.set('error_sesion', '1');
    }
    window.location.replace(destino.toString());
  }

  if (!token) {
    redirigirAlLogin();
    return;
  }

  fetch(`${agw}/agw/verificar-acceso`, {
    method: 'POST',
    credentials: 'include',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${encodeURIComponent(token)}`
    },
    body: JSON.stringify({ token, modulo: 'empresas' })
  }).then(async function (respuesta) {
    let resultado;
    try {
      resultado = await respuesta.json();
    } catch {
      throw new Error('El servicio de autenticación devolvió una respuesta inválida.');
    }

    if (!respuesta.ok || !resultado.ok) {
      const error = new Error(resultado.error || 'Tu sesión no tiene acceso a este módulo.');
      error.status = respuesta.status;
      throw error;
    }

    if (resultado.token) {
      sessionStorage.setItem('token', resultado.token);
      sessionStorage.setItem('token_agw', resultado.token);
    }

    document.documentElement.style.visibility = 'visible';
  }).catch(function (error) {
    if (error.status === 401) {
      sessionStorage.removeItem('token');
      sessionStorage.removeItem('token_agw');
      sessionStorage.removeItem('usuario');
      sessionStorage.removeItem('usuario_agw');
      sessionStorage.removeItem('empresas_agw');
      sessionStorage.removeItem('empresa_activa_agw');
      sessionStorage.removeItem('id_empresa_activa');
    }
    redirigirAlLogin(true);
  });
})();
