# Módulo de Usuarios

El AGW sirve el login en `http://<host>:25569/login.html` (alias de `index.html`) y expone la autenticación en el mismo puerto.

MiCaja+ puede enviar `return_to` al login. Tras autenticar, `form_agw.js` solo acepta el retorno a páginas permitidas de MiCaja+ en el mismo host, puerto `8080`; si se abre el login directamente, vuelve al dashboard de MiCaja+ en ese origen. El token se entrega en el fragmento de la URL para que el cliente lo consuma y lo retire enseguida. Si MiCaja+ se publica en otro origen, agréguelo a `MI_CAJA_ORIGENES_PERMITIDOS` antes de cargar `js/form_agw.js`.