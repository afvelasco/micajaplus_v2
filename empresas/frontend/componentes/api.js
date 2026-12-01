(function () {
  'use strict';

  const defaultBases = {
    empresas: 'http://127.0.0.1:3000/api/v1',
    saldos: 'http://127.0.0.1:8002/api/v1',
    articulos: 'http://127.0.0.1:8003/api/v1',
    agw: 'http://127.0.0.1:25569'
  };
  const configuredBases = window.MI_CAJA_API_BASES || {};

  class ApiError extends Error {
    constructor(message, status, details) {
      super(message);
      this.name = 'ApiError';
      this.status = status;
      this.details = details || {};
    }
  }

  function getToken() {
    return sessionStorage.getItem('token') || sessionStorage.getItem('token_agw') || '';
  }

  function getActiveNit() {
    const nit = sessionStorage.getItem('id_empresa_activa') || '';
    return /^\d{1,11}$/.test(nit) ? nit : '';
  }

  async function request(service, path, options) {
    const settings = options || {};
    const token = getToken();
    if (!token) {
      throw new ApiError('Tu sesión no está disponible. Inicia sesión nuevamente.', 401);
    }
    if (!Object.prototype.hasOwnProperty.call(defaultBases, service)) {
      throw new ApiError('El servicio solicitado no está configurado.', 500);
    }

    const headers = new Headers(settings.headers || {});
    headers.set('Authorization', `Bearer ${encodeURIComponent(token)}`);
    if (settings.body !== undefined) {
      headers.set('Content-Type', 'application/json');
    }
    if (settings.companyNit) {
      headers.set('X-Company-NIT', settings.companyNit);
    }

    const base = configuredBases[service] || defaultBases[service];
    const response = await fetch(`${base}${path}`, {
      method: settings.method || 'GET',
      headers,
      body: settings.body === undefined ? undefined : JSON.stringify(settings.body)
    });

    let payload = null;
    if (response.status !== 204) {
      try {
        payload = await response.json();
      } catch {
        throw new ApiError('El servidor devolvió una respuesta que no es JSON.', response.status);
      }
    }

    if (!response.ok) {
      throw new ApiError(
        payload && (payload.message || payload.error)
          ? (payload.message || payload.error)
          : `La solicitud falló (${response.status}).`,
        response.status,
        (payload && (payload.detalles || payload.details)) || {}
      );
    }
    return payload;
  }

  window.MiCajaApi = Object.freeze({
    ApiError,
    defaultBases: Object.freeze(defaultBases),
    getActiveNit,
    getToken,
    request
  });
})();
