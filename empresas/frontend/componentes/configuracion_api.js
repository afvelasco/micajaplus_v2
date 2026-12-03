(function () {
  'use strict';

  const protocolo = window.location.protocol === 'https:' ? 'https:' : 'http:';
  const host = window.location.hostname || '127.0.0.1';
  const origen = `${protocolo}//${host}`;
  const basesPorDefecto = {
    empresas: `${origen}:3000/api/v1`,
    saldos: `${origen}:8002/api/v1`,
    articulos: `${origen}:8003/api/v1`,
    agw: `${origen}:25569`,
    loginUsuarios: `${origen}:25569/login.html`
  };

  window.MI_CAJA_API_BASES = Object.freeze({
    ...basesPorDefecto,
    ...(window.MI_CAJA_API_BASES || {})
  });
})();
