from datetime import datetime
from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

AZUL_NOCTURNO = colors.HexColor("#011E31")
AZUL_OCEANO = colors.HexColor("#0C4160")
FONDO_FILA = colors.HexColor("#F4F7FA")
BORDE_HIELO = colors.HexColor("#D7E0EB")


def _formatear_valor(valor) -> str:
    if valor is None:
        return "—"
    if isinstance(valor, float):
        return f"{valor:,.2f}"
    return str(valor)


def generar_pdf_reporte(datos: dict) -> bytes:
    buffer = BytesIO()
    registros = datos.get("registros") or []
    columnas = list(registros[0].keys()) if registros else []
    tamano_pagina = landscape(letter) if len(columnas) > 6 else letter

    doc = SimpleDocTemplate(
        buffer,
        pagesize=tamano_pagina,
        leftMargin=1.5 * cm,
        rightMargin=1.5 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
    )

    estilos = getSampleStyleSheet()
    estilo_titulo = ParagraphStyle(
        "TituloMiCaja",
        parent=estilos["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=15,
        textColor=AZUL_NOCTURNO,
        spaceAfter=4,
    )
    estilo_sub = ParagraphStyle(
        "SubtituloMiCaja",
        parent=estilos["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#68869A"),
        spaceAfter=10,
    )
    estilo_celda = ParagraphStyle(
        "CeldaTabla",
        parent=estilos["Normal"],
        fontSize=7.5,
        leading=9.5,
        textColor=AZUL_NOCTURNO,
    )
    estilo_cabecera = ParagraphStyle(
        "CabeceraTabla",
        parent=estilos["Normal"],
        fontName="Helvetica-Bold",
        fontSize=7.5,
        leading=9.5,
        textColor=colors.white,
    )

    empresa = datos.get("empresa") or {}
    nit = empresa.get("nit", "")
    dv = empresa.get("digito_verificacion", "")
    razon = empresa.get("razon_social") or empresa.get("nombre_comercial") or "Empresa"
    filtros = datos.get("filtros") or {}
    periodo = f"{filtros.get('fecha_inicio') or 'Inicio'} a {filtros.get('fecha_fin') or 'Hoy'}"

    elementos = [
        Paragraph(datos.get("titulo", "Reporte de Empresa"), estilo_titulo),
        Paragraph(
            f"<b>{razon}</b> · NIT {nit}-{dv} · Período: {periodo} · Generado: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            estilo_sub,
        ),
    ]

    # Tabla de resumen
    resumen = datos.get("resumen") or {}
    if resumen:
        filas_resumen = [
            [
                Paragraph(k.replace("_", " ").upper(), estilo_cabecera),
                Paragraph(_formatear_valor(v), estilo_celda),
            ]
            for k, v in resumen.items()
        ]
        tabla_resumen = Table(filas_resumen, colWidths=[6 * cm, 5 * cm], hAlign="LEFT")
        tabla_resumen.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (0, -1), AZUL_OCEANO),
                ("BACKGROUND", (1, 0), (1, -1), FONDO_FILA),
                ("GRID", (0, 0), (-1, -1), 0.5, BORDE_HIELO),
                ("PADDING", (0, 0), (-1, -1), 5),
            ])
        )
        elementos.extend([tabla_resumen, Spacer(1, 14)])

    # Tabla de registros
    if not registros:
        elementos.append(Paragraph("No se encontraron registros para los filtros seleccionados.", estilo_sub))
    else:
        encabezados = [Paragraph(c.replace("_", " ").upper(), estilo_cabecera) for c in columnas]
        filas_tabla = [encabezados]
        for reg in registros:
            filas_tabla.append([Paragraph(_formatear_valor(reg.get(c)), estilo_celda) for c in columnas])

        ancho_disponible = tamano_pagina[0] - 3 * cm
        ancho_col = ancho_disponible / max(len(columnas), 1)
        tabla_datos = Table(filas_tabla, colWidths=[ancho_col] * len(columnas), repeatRows=1)
        tabla_datos.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), AZUL_NOCTURNO),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, FONDO_FILA]),
                ("GRID", (0, 0), (-1, -1), 0.4, BORDE_HIELO),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("PADDING", (0, 0), (-1, -1), 4),
            ])
        )
        elementos.append(tabla_datos)

    doc.build(elementos)
    return buffer.getvalue()