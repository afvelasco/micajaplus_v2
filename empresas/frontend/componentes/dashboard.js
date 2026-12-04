document.addEventListener('DOMContentLoaded', async function () {
  window.addEventListener('hashchange', function () {
    if (window.location.hash) {
      window.location.replace('dashboard_principal.html?aviso=empresa-no-disponible');
    }
  });

  const url = new URL(window.location.href);
  const ids = url.searchParams.getAll('id');
  if ((ids.length > 0 && (ids.length !== 1 || !/^\d{1,11}$/.test(ids[0])))
      || Array.from(url.searchParams.keys()).some(key => key !== 'id')
      || url.hash) {
    window.location.replace('dashboard_principal.html?aviso=empresa-no-disponible');
    return;
  }

  const seleccionado = sessionStorage.getItem('id_empresa_activa') || '';
  const nit = ids.length ? ids[0] : (/^\d{1,11}$/.test(seleccionado) ? seleccionado : '');
  if (!nit) {
    window.location.replace('dashboard_principal.html?aviso=seleccionar-empresa');
    return;
  }

  if (!ids.length) {
    url.searchParams.set('id', nit);
    window.history.replaceState(window.history.state, '', url);
  }
  const movementList = document.querySelector('#tarjeta-ultimos-movimientos .lista-detalle');
  const setText = (id, value) => {
    const element = document.getElementById(id);
    if (element) element.textContent = value;
  };
  const setListMessage = (list, message) => {
    if (!list) return;
    const item = document.createElement('li');
    item.className = 'fila-detalle';
    item.textContent = message;
    list.replaceChildren(item);
  };
  const setError = (message, showCompanyLink) => {
    const error = document.getElementById('dashboard-error');
    if (!error) return;
    error.replaceChildren(document.createTextNode(message));
    if (showCompanyLink) {
      error.append(document.createTextNode(' '));
      const link = document.createElement('a');
      link.href = 'dashboard_principal.html';
      link.textContent = 'Volver al listado de empresas';
      error.appendChild(link);
    }
  };

  const money = new Intl.NumberFormat('es-CO', {
    style: 'currency',
    currency: 'COP',
    maximumFractionDigits: 2
  });

  try {
    const response = await window.MiCajaApi.request(
      'a9',
      { companyNit: nit, parameter: nit }
    );
    if (!response || !response.empresa || !response.metricas) {
      throw new Error('El backend devolvió datos incompletos para el dashboard.');
    }
    const company = response.empresa;
    const metrics = response.metricas;
    if (String(company.nit) !== nit) {
      throw new Error('El backend devolvió datos de otra empresa. No se mostrarán.');
    }
    const metricNames = [
      'ingresos_mes',
      'gastos_mes',
      'facturas_pendientes',
      'balance_general_estimado'
    ];
    metricNames.forEach((name) => {
      if (typeof metrics[name] !== 'number' || !Number.isFinite(metrics[name])) {
        throw new Error(`El backend devolvió un valor inválido para ${name}.`);
      }
    });
    const companyName = company.razon_social || company.nombre_comercial;
    if (typeof companyName !== 'string' || companyName.trim() === '') {
      throw new Error('El backend no devolvió el nombre de la empresa.');
    }
    if (!Array.isArray(metrics.ultimos_movimientos)) {
      throw new Error('El backend devolvió una lista de movimientos inválida.');
    }

    sessionStorage.setItem('id_empresa_activa', nit);
    sessionStorage.setItem('empresa_activa_agw', nit);
    window.dispatchEvent(new Event('empresa-activa-actualizada'));

    setText('dashboard-nombre-empresa', companyName);
    setText(
      'dashboard-nit-empresa',
      `NIT: ${company.nit}${company.digito_verificacion ? `-${company.digito_verificacion}` : ''}`
    );
    setText('dashboard-ingresos-mes', money.format(metrics.ingresos_mes));
    setText('dashboard-gastos-mes', money.format(metrics.gastos_mes));
    setText('dashboard-facturas-pendientes', String(metrics.facturas_pendientes));
    setText('dashboard-balance-estimado', money.format(metrics.balance_general_estimado));
    setText('dashboard-ingresos-periodo', `Datos de ${new Date().toLocaleDateString('es-CO', {
      month: 'long',
      year: 'numeric'
    })}`);
    setText('dashboard-gastos-periodo', `Datos de ${new Date().toLocaleDateString('es-CO', {
      month: 'long',
      year: 'numeric'
    })}`);

    if (movementList) {
      movementList.replaceChildren();
      const movements = metrics.ultimos_movimientos;
      if (movements.length === 0) {
        const empty = document.createElement('li');
        empty.className = 'fila-detalle';
        empty.textContent = 'No hay movimientos recientes para mostrar.';
        movementList.appendChild(empty);
      } else {
        movements.forEach((movement) => {
          const item = document.createElement('li');
          item.className = 'fila-detalle';
          const description = document.createElement('span');
          description.className = 'descripcion-fila';
          description.textContent = movement.descripcion;
          const amount = document.createElement('strong');
          amount.className = `monto-fila ${movement.tipo === 'INGRESO' ? 'monto-ingreso' : 'monto-egreso'}`;
          amount.textContent = `${movement.tipo === 'INGRESO' ? '+' : '-'}${money.format(movement.monto)}`;
          item.append(description, amount);
          movementList.appendChild(item);
        });
      }
    }

  } catch (error) {
    if (error.status === 403 || error.status === 404) {
      window.location.replace('dashboard_principal.html?aviso=empresa-no-disponible');
      return;
    }
    const message = error.message || 'No se pudo cargar el dashboard.';
    setError(message, true);
    setText('dashboard-nombre-empresa', 'No se pudo cargar la empresa');
    [
      'dashboard-ingresos-mes',
      'dashboard-gastos-mes',
      'dashboard-facturas-pendientes',
      'dashboard-balance-estimado'
    ].forEach((id) => setText(id, '—'));
    setListMessage(movementList, message);
  }
});
