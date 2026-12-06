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
  const entrada = (window.MI_CAJA_API_BASES && window.MI_CAJA_API_BASES.entrada) || '/x';
  const claveEventoSesion = 'agw_sesion_unica_evento';
  const idPestana = sessionStorage.getItem('agw_id_pestana')
    || (window.crypto && typeof window.crypto.randomUUID === 'function'
      ? window.crypto.randomUUID()
      : `${Date.now()}-${Math.random().toString(16).slice(2)}`);
  sessionStorage.setItem('agw_id_pestana', idPestana);
  const canalSesion = typeof BroadcastChannel !== 'undefined'
    ? new BroadcastChannel('micajaplus_sesion_unica')
    : null;

  function limpiarSesionLocal() {
    [
      'token',
      'token_agw',
      'usuario',
      'usuario_agw',
      'empresas_agw',
      'empresa_activa_agw',
      'id_empresa_activa',
      'agw_id_pestana'
    ].forEach(clave => sessionStorage.removeItem(clave));
  }

  function emitirEventoSesion(tipo) {
    const evento = { tipo, id: idPestana, ts: Date.now() };
    try {
      if (canalSesion) canalSesion.postMessage(evento);
    } catch {}
    try {
      localStorage.setItem(claveEventoSesion, JSON.stringify(evento));
    } catch {}
  }

  function manejarEventoSesion(evento) {
    if (!evento || evento.id === idPestana) return;
    if (evento.tipo === 'CERRAR_TODAS' || evento.tipo === 'NUEVA_SESION'
      || evento.tipo === 'RECLAMAR_PESTANA') {
      limpiarSesionLocal();
      window.location.replace(new URL(`${entrada}/l`, window.location.origin).toString());
    }
  }

  if (canalSesion) canalSesion.addEventListener('message', evento => manejarEventoSesion(evento.data));
  window.addEventListener('storage', evento => {
    if (evento.key !== claveEventoSesion || !evento.newValue) return;
    try {
      manejarEventoSesion(JSON.parse(evento.newValue));
    } catch {
      return;
    }
  });

  let confirmacionCierreAbierta = false;

  function confirmarCerrarSesion() {
    if (confirmacionCierreAbierta) return Promise.resolve(false);
    confirmacionCierreAbierta = true;
    return new Promise(resolver => {
      const dialogo = document.createElement('dialog');
      dialogo.className = 'alerta-empresa';
      dialogo.innerHTML =
        '<div class="alerta-empresa__contenido">' +
          '<h2>¿Desea cerrar su sesión?</h2>' +
          '<p id="alerta-empresa-mensaje">Se cerrará la sesión en este dispositivo.</p>' +
          '<div class="alerta-empresa__acciones">' +
            '<button type="button" class="alerta-empresa__boton alerta-empresa__boton--secundario" data-accion="cancelar">Cancelar</button>' +
            '<button type="button" class="alerta-empresa__boton alerta-empresa__boton--peligro" data-accion="confirmar">Cerrar sesión</button>' +
          '</div>' +
        '</div>';

      const cerrar = resultado => {
        confirmacionCierreAbierta = false;
        if (dialogo.open) dialogo.close();
        dialogo.remove();
        resolver(resultado);
      };

      dialogo.addEventListener('click', evento => {
        const boton = evento.target.closest('[data-accion]');
        if (!boton) return;
        cerrar(boton.dataset.accion === 'confirmar');
      });
      dialogo.addEventListener('cancel', evento => {
        evento.preventDefault();
        cerrar(false);
      });

      document.body.append(dialogo);
      dialogo.showModal();
      const botonConfirmar = dialogo.querySelector('[data-accion="confirmar"]');
      if (botonConfirmar) botonConfirmar.focus();
    });
  }

  async function cerrarSesionAGW(evento) {
    if (evento && typeof evento.preventDefault === 'function') evento.preventDefault();

    const confirmado = await confirmarCerrarSesion();
    if (!confirmado) return;

    const tokenActual = sessionStorage.getItem('token_agw') || sessionStorage.getItem('token') || '';
    try {
      await fetch('/agw/logout', {
        method: 'POST',
        credentials: 'include',
        headers: {
          'Content-Type': 'application/json',
          ...(tokenActual ? { 'Authorization': `Bearer ${encodeURIComponent(tokenActual)}` } : {})
        },
        body: JSON.stringify(tokenActual ? { token: tokenActual } : {})
      });
    } catch {
      return;
    } finally {
      emitirEventoSesion('CERRAR_TODAS');
      limpiarSesionLocal();
      window.location.replace(new URL(`${entrada}/l`, window.location.origin).toString());
    }
  }

  window.cerrarSesionAGW = cerrarSesionAGW;
  document.addEventListener('click', evento => {
    if (evento.target?.closest?.('[data-logout], #btn-logout, #cerrar-sesion')) {
      cerrarSesionAGW(evento);
    }
  });

  function redirigirAlLogin(errorSesion) {
    const login = `${entrada}/l`;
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

  fetch(`${entrada}/v1`, {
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

    emitirEventoSesion('RECLAMAR_PESTANA');
    document.documentElement.style.visibility = 'visible';
  }).catch(function (error) {
    if (error.status === 401) {
      limpiarSesionLocal();
    }
    redirigirAlLogin(true);
  });
})();
