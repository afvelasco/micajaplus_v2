document.addEventListener('DOMContentLoaded', async function () {
  const queryNit = new URLSearchParams(window.location.search).get('id') || '';
  const nit = window.MiCajaApi.getActiveNit() || (/^\d{1,11}$/.test(queryNit) ? queryNit : '');
  const movementList = document.querySelector('#tarjeta-ultimos-movimientos .lista-detalle');
  const setText = (id, value) => {
    const element = document.getElementById(id);
    if (element) element.textContent = value;
  };
  if (!nit) {
    setText('dashboard-error', 'Selecciona una empresa antes de abrir el dashboard.');
    return;
  }
  sessionStorage.setItem('id_empresa_activa', nit);

  const money = new Intl.NumberFormat('es-CO', {
    style: 'currency',
    currency: 'COP',
    maximumFractionDigits: 2
  });

  try {
    const response = await window.MiCajaApi.request(
      'empresas',
      `/empresas/${encodeURIComponent(nit)}/dashboard`,
      { companyNit: nit }
    );
    const company = response.empresa;
    const metrics = response.metricas;
    setText('dashboard-nombre-empresa', company.razon_social || company.nombre_comercial);
    setText('dashboard-nit-empresa', `NIT: ${company.nit}-${company.digito_verificacion}`);
    setText('dashboard-ingresos-mes', money.format(metrics.ingresos_mes || 0));
    setText('dashboard-gastos-mes', money.format(metrics.gastos_mes || 0));
    setText('dashboard-facturas-pendientes', String(metrics.facturas_pendientes || 0));
    setText('dashboard-balance-estimado', money.format(metrics.balance_general_estimado || 0));

    if (movementList) {
      movementList.replaceChildren();
      const movements = metrics.ultimos_movimientos || [];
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
    setText('dashboard-error', error.message || 'No se pudo cargar el dashboard.');
    if (movementList) {
      movementList.replaceChildren();
      const item = document.createElement('li');
      item.className = 'fila-detalle';
      item.textContent = error.message || 'No se pudo cargar el dashboard.';
      movementList.appendChild(item);
    }
  }
});
