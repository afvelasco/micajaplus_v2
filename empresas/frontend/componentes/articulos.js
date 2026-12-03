(() => {
  'use strict';

  const list = document.getElementById('lista-articulos');
  const form = document.getElementById('formulario-articulo');
  const editButton = document.getElementById('editar-articulo');
  if (!list && !form && !editButton) return;

  const message = document.getElementById('mensaje-articulos');
  const currency = new Intl.NumberFormat('es-CO', { maximumFractionDigits: 2 });
  let articles = [];
  let activeNit = '';
  let selectedArticle = null;

  function showMessage(text, type) {
    if (!message) return;
    message.textContent = text || '';
    message.dataset.tipo = type || 'info';
    message.hidden = !text;
  }

  function normalizeArticle(article) {
    const discount = Number(article.porcentaje_descuento ?? article.descuento ?? 0);
    const appliesDiscount = Boolean(article.aplica_descuento ?? article.aplicaDescuento);
    return {
      ...article,
      id: String(article.id ?? article.id_articulo),
      aplicaDescuento: appliesDiscount,
      descuento: discount,
      costo: Number(article.costo),
      precio: Number(article.precio),
      total: Number(article.total)
    };
  }

  function formatMoney(value) {
    return `$ ${currency.format(value)}`;
  }

  function normalizeText(value) {
    return String(value || '').trim().toLocaleLowerCase('es')
      .normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  }

  function selectedOption(group) {
    const button = group.querySelector('button[aria-pressed="true"]');
    return button ? button.textContent.trim() : '';
  }

  function selectOption(group, value) {
    const normalized = normalizeText(value);
    group.querySelectorAll('button').forEach((button) => {
      const selected = normalizeText(button.textContent) === normalized;
      button.setAttribute('aria-pressed', String(selected));
      button.classList.toggle('activo', selected);
    });
  }

  function readMoney(value) {
    let text = String(value).trim().replace(/[$\s]/g, '');
    if (!text) return NaN;
    if (text.includes(',') && text.includes('.')) {
      text = text.replace(/\./g, '').replace(',', '.');
    } else if (text.includes(',')) {
      text = text.replace(',', '.');
    } else if (/^\d{1,3}(?:\.\d{3})+$/.test(text)) {
      text = text.replace(/\./g, '');
    }
    return /^\d+(?:\.\d{1,2})?$/.test(text) ? Number(text) : NaN;
  }

  function updateTotal() {
    const price = document.getElementById('precio-articulo');
    const discount = document.getElementById('porcentaje-descuento');
    const total = document.getElementById('total-articulo');
    const group = document.getElementById('opciones-descuento-articulo');
    if (!price || !discount || !total || !group) return;

    const priceValue = readMoney(price.value);
    const percent = normalizeText(selectedOption(group)) === 'si' ? Number(discount.value) : 0;
    if (!Number.isFinite(priceValue) || !Number.isFinite(percent) || percent < 0 || percent > 100) {
      total.value = '';
      return;
    }
    total.value = formatMoney(Math.round(priceValue * (1 - percent / 100) * 100) / 100);
  }

  function setSelectorEvents() {
    document.querySelectorAll('[data-options]').forEach((group) => {
      group.addEventListener('click', (event) => {
        const button = event.target.closest('button');
        if (!button || !group.contains(button)) return;
        group.querySelectorAll('button').forEach((option) => {
          const selected = option === button;
          option.setAttribute('aria-pressed', String(selected));
          option.classList.toggle('activo', selected);
        });
        if (group.id === 'opciones-descuento-articulo') {
          const field = document.getElementById('porcentaje-descuento');
          const enabled = normalizeText(selectedOption(group)) === 'si';
          field.disabled = !enabled;
          if (!enabled) field.value = '0';
          updateTotal();
        }
      });
    });
  }

  function createElement(tag, text, className) {
    const element = document.createElement(tag);
    if (text !== undefined) element.textContent = text;
    if (className) element.className = className;
    return element;
  }

  function renderList() {
    if (!list) return;
    const search = document.getElementById('buscar-articulos');
    const counter = document.getElementById('contador-articulos');
    const typeFilter = document.querySelector('[data-tipo-filter].activo');
    const stateFilter = document.querySelector('[data-estado-filter].activo');
    const type = typeFilter ? typeFilter.dataset.tipoFilter : 'Todos';
    const state = stateFilter ? stateFilter.dataset.estadoFilter : 'Todos';
    const query = normalizeText(search ? search.value : '');
    const visible = articles.filter((article) =>
      normalizeText(`${article.nombre} ${article.codigo}`).includes(query) &&
      (type === 'Todos' || article.tipo === type) &&
      (state === 'Todos' || article.estado === state)
    );

    list.replaceChildren();
    visible.forEach((article) => {
      const card = createElement('article', undefined, 'tarjeta-blanca tarjeta-articulo');
      card.tabIndex = 0;
      card.setAttribute('role', 'link');
      card.setAttribute('aria-label', `Ver detalle de ${article.nombre}`);
      card.dataset.articuloId = article.id;
      const header = createElement('header', undefined, 'articulo-titulo');
      header.append(
        createElement('h4', article.nombre),
        createElement('span', article.estado, 'estado-articulo')
      );
      header.lastElementChild.dataset.status = article.estado;
      card.append(
        header,
        createElement('p', `${article.codigo} · ${article.tipo}`),
        createElement('span', formatMoney(article.precio), 'articulo-precio'),
        createElement('span', '›', 'articulo-flecha')
      );
      list.appendChild(card);
    });
    if (visible.length === 0) {
      list.appendChild(createElement('p', 'No se encontraron artículos para esta empresa.', 'sin-resultados-articulos'));
    }
    if (counter) counter.textContent = `${visible.length} ${visible.length === 1 ? 'registro' : 'registros'}`;
  }

  function renderDetail(article) {
    selectedArticle = article;
    editButton.disabled = false;
    const values = {
      'nombre-articulo-detalle': article.nombre,
      'resumen-articulo-detalle': `${article.tipo} · ${article.estado} · Código: ${article.codigo}`,
      'codigo-articulo-detalle': article.codigo,
      'nombre-articulo-dato': article.nombre,
      'descripcion-articulo-detalle': article.descripcion || 'Sin descripción',
      'tipo-articulo-detalle': article.tipo.toUpperCase(),
      'subcuenta-articulo-detalle': article.subcuenta || '—',
      'estado-articulo-detalle': article.estado.toUpperCase(),
      'costo-articulo-detalle': formatMoney(article.costo),
      'precio-articulo-detalle': formatMoney(article.precio),
      'aplica-descuento-detalle': article.aplicaDescuento ? 'Sí' : 'No',
      'descuento-articulo-detalle': article.aplicaDescuento ? `${article.descuento}%` : '—',
      'total-articulo-detalle': formatMoney(article.total)
    };
    Object.entries(values).forEach(([id, value]) => {
      const element = document.getElementById(id);
      if (element) element.textContent = value;
    });

    const toggleButton = document.getElementById('cambiar-estado-articulo');
    if (toggleButton) {
      toggleButton.disabled = false;
      toggleButton.textContent = article.estado === 'Activo' ? 'Inhabilitar' : 'Activar';
    }
  }

  function configureDetail() {
    editButton.addEventListener('click', () => {
      if (!selectedArticle) return;
      window.location.href = `añadir_producto_servicio.html?id=${encodeURIComponent(selectedArticle.id)}`;
    });

    const toggleButton = document.getElementById('cambiar-estado-articulo');
    if (!toggleButton) return;
    toggleButton.addEventListener('click', async () => {
      if (!selectedArticle) return;
      toggleButton.disabled = true;
      try {
        const updated = normalizeArticle(await window.MiCajaApi.request(
          'articulos',
          `/articulos/${encodeURIComponent(selectedArticle.codigo)}`,
          {
            method: 'PUT',
            companyNit: activeNit,
            body: { estado: selectedArticle.estado === 'Activo' ? 'Inactivo' : 'Activo' }
          }
        ));
        renderDetail(updated);
        showMessage('Estado actualizado.', 'success');
      } catch (error) {
        showMessage(error.message || 'No se pudo actualizar el estado.', 'error');
      } finally {
        toggleButton.disabled = false;
      }
    });
  }

  function configureForm() {
    if (!form) return;
    setSelectorEvents();
    const params = new URLSearchParams(window.location.search);
    const editingId = params.get('id');
    const existing = editingId ? articles.find((item) => item.id === editingId) : null;
    if (editingId && !existing) {
      showMessage('No se encontró el artículo solicitado en el backend.', 'error');
      form.querySelector('[type="submit"]').disabled = true;
      return;
    }

    const discountGroup = document.getElementById('opciones-descuento-articulo');
    const discountField = document.getElementById('porcentaje-descuento');
    const codeField = document.getElementById('codigo-articulo');
    if (existing) {
      document.title = 'Editar Artículo - Mi Caja PLUS';
      document.querySelector('#barra-superior h1').textContent = 'Editar artículo';
      document.querySelector('#encabezado-pagina > span').textContent = 'EDICIÓN DE REGISTRO';
      codeField.value = existing.codigo;
      codeField.readOnly = true;
      document.getElementById('nombre-articulo').value = existing.nombre;
      document.getElementById('descripcion-articulo').value = existing.descripcion;
      document.getElementById('subcuenta-articulo').value = existing.subcuenta;
      document.getElementById('costo-articulo').value = formatMoney(existing.costo);
      document.getElementById('precio-articulo').value = formatMoney(existing.precio);
      discountField.value = String(existing.descuento);
      selectOption(document.getElementById('opciones-tipo-articulo'), existing.tipo);
      selectOption(discountGroup, existing.aplicaDescuento ? 'Sí' : 'No');
      selectOption(document.getElementById('botones-selector'), existing.estado);
      form.querySelector('[type="submit"]').textContent = 'Guardar cambios';
    }

    const updateDiscountControl = () => {
      const enabled = normalizeText(selectedOption(discountGroup)) === 'si';
      discountField.disabled = !enabled;
      if (!enabled) discountField.value = '0';
      updateTotal();
    };
    document.getElementById('precio-articulo').addEventListener('input', updateTotal);
    document.getElementById('precio-articulo').addEventListener('blur', (event) => {
      const value = readMoney(event.target.value);
      if (Number.isFinite(value)) event.target.value = formatMoney(value);
    });
    document.getElementById('costo-articulo').addEventListener('blur', (event) => {
      const value = readMoney(event.target.value);
      if (Number.isFinite(value)) event.target.value = formatMoney(value);
    });
    discountField.addEventListener('input', updateTotal);
    updateDiscountControl();

    form.addEventListener('submit', async (event) => {
      event.preventDefault();
      showMessage('', 'info');
      if (!form.reportValidity()) return;

      const cost = readMoney(document.getElementById('costo-articulo').value);
      const price = readMoney(document.getElementById('precio-articulo').value);
      const appliesDiscount = normalizeText(selectedOption(discountGroup)) === 'si';
      const percent = appliesDiscount ? Number(discountField.value) : 0;
      if (!Number.isFinite(cost) || !Number.isFinite(price) || !Number.isFinite(percent) || percent < 0 || percent > 100) {
        showMessage('Verifica los valores de costo, precio y descuento.', 'error');
        return;
      }

      const payload = {
        codigo: codeField.value.trim(),
        nombre: document.getElementById('nombre-articulo').value.trim(),
        descripcion: document.getElementById('descripcion-articulo').value.trim(),
        tipo: selectedOption(document.getElementById('opciones-tipo-articulo')),
        subcuenta: document.getElementById('subcuenta-articulo').value.trim(),
        costo: cost,
        precio: price,
        aplica_descuento: appliesDiscount,
        porcentaje_descuento: percent,
        estado: selectedOption(document.getElementById('botones-selector'))
      };

      const submit = form.querySelector('[type="submit"]');
      submit.disabled = true;
      try {
        if (existing) {
          await window.MiCajaApi.request(
            'articulos',
            `/articulos/${encodeURIComponent(existing.codigo)}`,
            { method: 'PUT', companyNit: activeNit, body: payload }
          );
        } else {
          await window.MiCajaApi.request(
            'articulos',
            '/articulos',
            { method: 'POST', companyNit: activeNit, body: payload }
          );
        }
        window.location.href = 'servicios_productos.html';
      } catch (error) {
        showMessage(error.message || 'No se pudo guardar el artículo.', 'error');
      } finally {
        submit.disabled = false;
      }
    });

    document.getElementById('cancelar-articulo').addEventListener('click', () => {
      window.location.href = 'servicios_productos.html';
    });
  }

  async function initialize() {
    activeNit = window.MiCajaApi.getActiveNit();
    if (!activeNit) {
      showMessage('Selecciona una empresa antes de consultar sus artículos.', 'error');
      if (list) {
        list.replaceChildren(createElement(
          'p',
          'No hay artículos para mostrar sin una empresa seleccionada.',
          'sin-resultados-articulos'
        ));
        const counter = document.getElementById('contador-articulos');
        if (counter) counter.textContent = '0 registros';
      }
      return;
    }

    try {
      const query = new URLSearchParams();
      const search = document.getElementById('buscar-articulos');
      if (search && search.value.trim()) query.set('busqueda', search.value.trim());
      const suffix = query.toString() ? `?${query.toString()}` : '';
      const result = await window.MiCajaApi.request(
        'articulos',
        `/articulos${suffix}`,
        { companyNit: activeNit }
      );
      if (!Array.isArray(result)) {
        throw new Error('El backend devolvió una lista de artículos inválida.');
      }
      articles = result.map(normalizeArticle);
      if (articles.some((article) => article.nit !== activeNit)) {
        throw new Error('El backend devolvió artículos de otra empresa. No se mostrarán.');
      }

      if (list) {
        renderList();
        document.getElementById('buscar-articulos').addEventListener('input', renderList);
        document.querySelectorAll('[data-tipo-filter], [data-estado-filter]').forEach((button) => {
          button.addEventListener('click', () => {
            const group = button.closest('fieldset');
            group.querySelectorAll('button').forEach((option) => {
              const active = option === button;
              option.classList.toggle('activo', active);
              option.setAttribute('aria-pressed', String(active));
            });
            renderList();
          });
        });
        list.addEventListener('click', (event) => {
          const card = event.target.closest('[data-articulo-id]');
          if (card) {
            window.location.href = `detalle_producto_servicio.html?id=${encodeURIComponent(card.dataset.articuloId)}`;
          }
        });
        list.addEventListener('keydown', (event) => {
          const card = event.target.closest('[data-articulo-id]');
          if (card && (event.key === 'Enter' || event.key === ' ')) {
            event.preventDefault();
            window.location.href = `detalle_producto_servicio.html?id=${encodeURIComponent(card.dataset.articuloId)}`;
          }
        });
      }

      configureForm();
      if (editButton) {
        const id = new URLSearchParams(window.location.search).get('id') || '';
        const article = articles.find((item) => item.id === id);
        if (!article) {
          showMessage('No se encontró el artículo solicitado en el backend.', 'error');
          editButton.disabled = true;
          const toggle = document.getElementById('cambiar-estado-articulo');
          if (toggle) toggle.disabled = true;
          return;
        }
        configureDetail();
        renderDetail(article);
      }
    } catch (error) {
      const errorMessage = error.message || 'No se pudieron cargar los artículos.';
      showMessage(errorMessage, 'error');
      if (list) {
        list.replaceChildren(createElement('p', errorMessage, 'sin-resultados-articulos'));
        const counter = document.getElementById('contador-articulos');
        if (counter) counter.textContent = 'Error';
      }
      if (form) form.querySelector('[type="submit"]').disabled = true;
    }
  }

  initialize();
})();
