(function () {
  'use strict';

  const entrada = (window.MI_CAJA_API_BASES && window.MI_CAJA_API_BASES.entrada) || '/x';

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
    const nit = sessionStorage.getItem('id_empresa_activa')
      || sessionStorage.getItem('empresa_activa_agw')
      || '';
    return /^\d{1,11}$/.test(nit) ? nit : '';
  }

  async function request(operation, options) {
    const settings = options || {};
    const token = getToken();
    if (!token) {
      throw new ApiError('Tu sesión no está disponible. Inicia sesión nuevamente.', 401);
    }
    if (!/^[a-z][0-9]$/.test(operation)) {
      throw new ApiError('El servicio solicitado no está configurado.', 500);
    }

    const headers = new Headers(settings.headers || {});
    headers.set('Authorization', `Bearer ${encodeURIComponent(token)}`);
    headers.set('Accept', 'application/json');
    if (settings.body !== undefined) {
      headers.set('Content-Type', 'application/json');
    }
    if (settings.companyNit) {
      headers.set('X-Company-NIT', settings.companyNit);
    }

    const parameter = settings.parameter === undefined
      ? ''
      : `/${encodeURIComponent(String(settings.parameter))}`;
    const query = settings.query ? `?${settings.query.toString()}` : '';
    const response = await fetch(`${entrada}/${operation}${parameter}${query}`, {
      method: settings.method || 'GET',
      headers,
      body: settings.body === undefined ? undefined : JSON.stringify(settings.body),
      cache: settings.cache || 'no-store'
    });

    let payload = null;
    if (response.status !== 204) {
      try {
        payload = await response.json();
      } catch {
        const contentType = response.headers.get('content-type') || 'sin Content-Type';
        const endpoint = new URL(response.url, window.location.href).pathname;
        console.error('La API devolvió una respuesta no JSON.', {
          endpoint,
          status: response.status,
          contentType
        });
        throw new ApiError(
          'No fue posible cargar la información. Inténtalo de nuevo.',
          response.status
        );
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
    getActiveNit,
    getToken,
    request
  });
})();
