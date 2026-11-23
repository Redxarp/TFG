"""Catálogo ficticio de expedientes y plantillas de actividad.

Todos los nombres, empresas y dominios son inventados. Los dominios usan el
TLD reservado ``.example`` para que nunca coincidan con organizaciones reales.
"""

ABOGADO = "asouto@vento.example"  # Ana Souto, asociada senior (usuaria simulada)
DESPACHO_DOMINIO = "vento.example"

COMPANEROS = {
    "jvarela": "jvarela@vento.example",  # socio procesal
    "mlopez": "mlopez@vento.example",  # socia mercantil
    "pcastro": "pcastro@vento.example",  # asociado laboral
    "rgomez": "rgomez@vento.example",  # junior
    "lnovo": "lnovo@vento.example",  # fiscal
    "secretaria": "secretaria@vento.example",
}

EXPEDIENTES = [
    {
        "id": "EXP-2026-0142",
        "cliente": "Conservas Rías Altas S.L.",
        "asunto": "Reclamación de cantidad contra distribuidor por facturas impagadas",
        "materia": "Procesal civil",
        "contraparte": "Distribuciones Meseta S.A.",
        "dominio_cliente": "riasaltas.example",
        "carpeta": "2026-0142 Rías Altas - Reclamación Meseta",
        "contactos": ["jfernandez@riasaltas.example", "administracion@riasaltas.example"],
        "equipo": [COMPANEROS["jvarela"], COMPANEROS["rgomez"]],
        "palabras_clave": ["demanda", "reclamación de cantidad", "juicio ordinario", "facturas impagadas", "monitorio", "Meseta"],
    },
    {
        "id": "EXP-2026-0157",
        "cliente": "Conservas Rías Altas S.L.",
        "asunto": "Revisión y renegociación de contratos de suministro",
        "materia": "Mercantil",
        "contraparte": None,
        "dominio_cliente": "riasaltas.example",
        "carpeta": "2026-0157 Rías Altas - Contratos suministro",
        "contactos": ["jfernandez@riasaltas.example", "compras@riasaltas.example"],
        "equipo": [COMPANEROS["mlopez"]],
        "palabras_clave": ["contrato de suministro", "cláusula", "penalización", "renovación", "proveedores", "exclusividad"],
    },
    {
        "id": "EXP-2026-0098",
        "cliente": "Naviera Breogán S.A.",
        "asunto": "Despido disciplinario de directivo",
        "materia": "Laboral",
        "contraparte": "Marcos Pereiro Lago",
        "dominio_cliente": "navierabreogan.example",
        "carpeta": "2026-0098 Naviera Breogán - Despido Pereiro",
        "contactos": ["rrhh@navierabreogan.example", "director.general@navierabreogan.example"],
        "equipo": [COMPANEROS["pcastro"]],
        "palabras_clave": ["despido disciplinario", "carta de despido", "conciliación", "SMAC", "indemnización", "alta dirección"],
    },
    {
        "id": "EXP-2026-0171",
        "cliente": "Grupo Hotelero Atlántico S.A.",
        "asunto": "Compraventa de hotel en Sanxenxo: due diligence y SPA",
        "materia": "Mercantil / M&A",
        "contraparte": "Inversiones Costa Verde S.L.",
        "dominio_cliente": "ghatlantico.example",
        "carpeta": "2026-0171 GH Atlántico - Compra hotel Sanxenxo",
        "contactos": ["cfo@ghatlantico.example", "legal@ghatlantico.example"],
        "equipo": [COMPANEROS["mlopez"], COMPANEROS["rgomez"]],
        "palabras_clave": ["due diligence", "data room", "SPA", "compraventa", "licencias", "hotel", "Sanxenxo"],
    },
    {
        "id": "EXP-2026-0120",
        "cliente": "Textil Mariñán S.L.",
        "asunto": "Concurso de acreedores y plan de reestructuración",
        "materia": "Concursal",
        "contraparte": None,
        "dominio_cliente": "textilmarinan.example",
        "carpeta": "2026-0120 Textil Mariñán - Concurso",
        "contactos": ["gerencia@textilmarinan.example"],
        "equipo": [COMPANEROS["jvarela"]],
        "palabras_clave": ["concurso de acreedores", "administración concursal", "masa activa", "plan de reestructuración", "créditos", "insolvencia"],
    },
    {
        "id": "EXP-2026-0133",
        "cliente": "Lucía Ferreiro Castro",
        "asunto": "Herencia y partición de bienes",
        "materia": "Civil / Sucesiones",
        "contraparte": "Hermanos Ferreiro Castro",
        "dominio_cliente": None,  # particular: usa un correo personal
        "carpeta": "2026-0133 Ferreiro - Herencia",
        "contactos": ["lucia.ferreiro@correo.example"],
        "equipo": [],
        "palabras_clave": ["testamento", "herencia", "partición", "legítima", "notaría", "cuaderno particional"],
    },
    {
        "id": "EXP-2026-0165",
        "cliente": "Tecnologías Orzán S.L.",
        "asunto": "Inspección tributaria de IVA",
        "materia": "Fiscal",
        "contraparte": "AEAT",
        "dominio_cliente": "orzantech.example",
        "carpeta": "2026-0165 Orzán - Inspección IVA",
        "contactos": ["finanzas@orzantech.example"],
        "equipo": [COMPANEROS["lnovo"]],
        "palabras_clave": ["inspección", "IVA", "AEAT", "requerimiento", "acta", "alegaciones", "deducciones"],
    },
    {
        "id": "EXP-2026-0149",
        "cliente": "Cooperativa Láctea do Miño",
        "asunto": "Recurso contencioso-administrativo por reintegro de subvención",
        "materia": "Administrativo",
        "contraparte": "Administración autonómica",
        "dominio_cliente": "lacteamino.example",
        "carpeta": "2026-0149 Láctea Miño - Recurso subvención",
        "contactos": ["presidencia@lacteamino.example"],
        "equipo": [COMPANEROS["jvarela"]],
        "palabras_clave": ["recurso", "contencioso-administrativo", "subvención", "reintegro", "resolución", "PAC"],
    },
    {
        "id": "INT-FORM",
        "cliente": "Vento (interno)",
        "asunto": "Formación y gestión del conocimiento",
        "materia": "Interno",
        "facturable": False,
        "equipo": [],
        "palabras_clave": ["formación", "webinar", "sesión formativa", "novedades legislativas", "curso"],
    },
    {
        "id": "INT-GEST",
        "cliente": "Vento (interno)",
        "asunto": "Gestión interna del despacho",
        "materia": "Interno",
        "facturable": False,
        "equipo": [COMPANEROS["secretaria"]],
        "palabras_clave": ["comité", "reunión de área", "circular interna", "evaluación", "imputación de horas", "objetivos"],
    },
]

# Peso relativo de cada expediente en la carga de trabajo de la abogada simulada.
CARGA = {
    "EXP-2026-0142": 0.20,
    "EXP-2026-0157": 0.09,
    "EXP-2026-0098": 0.12,
    "EXP-2026-0171": 0.20,
    "EXP-2026-0120": 0.13,
    "EXP-2026-0133": 0.07,
    "EXP-2026-0165": 0.11,
    "EXP-2026-0149": 0.08,
}

# Plantillas de actividad por expediente. Hay elementos deliberadamente poco
# informativos (``Documento1.docx``, «Re: lo que hablamos»...) para que el
# dataset no sea trivial.
PLANTILLAS = {
    "EXP-2026-0142": {
        "docs": ["Demanda_RiasAltas_Meseta_v3.docx", "Escrito_aportacion_documentos.docx", "Requerimiento_previo_pago.docx", "Documento1.docx"],
        "pdfs": ["Facturas_impagadas_Meseta.pdf", "Contrato_distribucion_2023.pdf", "Decreto_admision_demanda.pdf"],
        "correos": ["Demanda contra Distribuciones Meseta", "Facturas pendientes Meseta", "Re: plazo para contestar demanda", "Documentación reclamación", "Re: Re: audiencia previa"],
        "reuniones": ["Preparación audiencia previa Rías Altas", "Llamada cliente - reclamación Meseta"],
        "busquedas": ["intereses de demora facturas comerciales Ley 3/2004", "juicio ordinario reclamación cantidad prueba documental", "prescripción acción reclamación facturas"],
    },
    "EXP-2026-0157": {
        "docs": ["Contrato_suministro_RiasAltas_rev2.docx", "Comentarios_clausula_penalizacion.docx", "borrador_v2.docx"],
        "pdfs": ["Contrato_suministro_vigente.pdf", "Condiciones_generales_proveedor.pdf"],
        "correos": ["Comentarios al contrato de suministro", "Re: cláusula de exclusividad", "Renovación contratos proveedores", "Re: penalizaciones por retraso"],
        "reuniones": ["Revisión contratos suministro - Rías Altas", "Negociación condiciones con proveedor"],
        "busquedas": ["cláusula penal contratos mercantiles moderación judicial", "pacto de exclusividad contrato de suministro"],
    },
    "EXP-2026-0098": {
        "docs": ["Carta_despido_Pereiro.docx", "Papeleta_conciliacion_respuesta.docx", "Informe_hechos_disciplinarios.docx", "Documento2.docx"],
        "pdfs": ["Contrato_alta_direccion_Pereiro.pdf", "Papeleta_SMAC.pdf"],
        "correos": ["Despido Sr. Pereiro", "Re: carta de despido - revisión final", "Citación acto de conciliación", "Re: indemnización alta dirección"],
        "reuniones": ["Estrategia despido - Naviera Breogán", "Preparación conciliación SMAC"],
        "busquedas": ["despido disciplinario alta dirección RD 1382/1985", "transgresión buena fe contractual jurisprudencia"],
    },
    "EXP-2026-0171": {
        "docs": ["SPA_Hotel_Sanxenxo_v5.docx", "Informe_due_diligence_legal.docx", "Q&A_data_room.xlsx", "Notas_reunion.docx"],
        "pdfs": ["Licencia_actividad_hotel.pdf", "Nota_simple_registral_finca.pdf", "Cuentas_anuales_vendedor.pdf"],
        "correos": ["Data room - nuevos documentos", "Re: SPA comentarios vendedor", "Q&A due diligence", "Re: Re: manifestaciones y garantías", "Calendario firma compraventa"],
        "reuniones": ["Kick-off due diligence hotel", "Negociación SPA con Costa Verde", "Llamada CFO GH Atlántico"],
        "busquedas": ["manifestaciones y garantías compraventa de empresas", "licencia turística establecimiento hotelero Galicia"],
    },
    "EXP-2026-0120": {
        "docs": ["Solicitud_concurso_voluntario.docx", "Plan_reestructuracion_borrador.docx", "Lista_acreedores.xlsx"],
        "pdfs": ["Informe_administracion_concursal.pdf", "Auto_declaracion_concurso.pdf", "Balance_situacion.pdf"],
        "correos": ["Informe administración concursal", "Re: listado de acreedores", "Plan de reestructuración - borrador", "Re: comunicación de créditos"],
        "reuniones": ["Reunión administración concursal Mariñán", "Comité acreedores - plan reestructuración"],
        "busquedas": ["clasificación de créditos concurso privilegio especial", "plan de reestructuración homologación judicial TRLC"],
    },
    "EXP-2026-0133": {
        "docs": ["Cuaderno_particional_Ferreiro.docx", "Calculo_legitimas.xlsx", "Carta_hermanos.docx"],
        "pdfs": ["Testamento_Ferreiro.pdf", "Inventario_bienes.pdf"],
        "correos": ["Herencia de su padre - siguiente paso", "Re: cita notaría", "Re: valoración de inmuebles", "Documentación herencia"],
        "reuniones": ["Reunión con Lucía Ferreiro", "Cita notaría partición herencia"],
        "busquedas": ["cálculo legítima larga Galicia derecho civil gallego", "partición herencia desacuerdo herederos"],
    },
    "EXP-2026-0165": {
        "docs": ["Alegaciones_acta_IVA.docx", "Respuesta_requerimiento_AEAT.docx", "Documento3.docx"],
        "pdfs": ["Requerimiento_AEAT_IVA.pdf", "Acta_disconformidad.pdf", "Libro_registro_IVA.pdf"],
        "correos": ["Requerimiento AEAT - documentación", "Re: plazo alegaciones acta", "Inspección IVA - novedades", "Re: deducciones IVA soportado"],
        "reuniones": ["Comparecencia inspección AEAT", "Revisión alegaciones con Orzán"],
        "busquedas": ["deducibilidad IVA soportado afectación actividad", "plazo alegaciones acta disconformidad LGT"],
    },
    "EXP-2026-0149": {
        "docs": ["Recurso_contencioso_subvencion.docx", "Escrito_interposicion.docx", "borrador_final.docx"],
        "pdfs": ["Resolucion_reintegro_subvencion.pdf", "Expediente_administrativo.pdf"],
        "correos": ["Resolución de reintegro", "Re: recurso contencioso - plazos", "Expediente administrativo completo", "Re: medidas cautelares"],
        "reuniones": ["Estrategia recurso - Cooperativa Láctea"],
        "busquedas": ["reintegro subvenciones prescripción Ley General Subvenciones", "medidas cautelares contencioso-administrativo suspensión"],
    },
}

# Correos internos poco informativos (se asignan a un expediente del compañero).
CORREOS_AMBIGUOS = ["Re: lo que hablamos", "Duda rápida", "Te paso esto", "Revisión pendiente", "Re: Re: ok", "Para mañana"]
REUNIONES_AMBIGUAS = ["Seguimiento asunto", "Revisión interna", "Punto rápido"]

GENERICOS = [
    ("Outlook", "Bandeja de entrada - asouto@vento.example - Outlook"),
    ("Teams", "Chat | Microsoft Teams"),
    ("Explorador", "Explorador de archivos"),
    ("Outlook", "Calendario - Outlook"),
    ("Edge", "Nueva pestaña - Microsoft Edge"),
    ("Edge", "CENDOJ - Buscador de jurisprudencia - Microsoft Edge"),
]

# Actividad interna recurrente.
INTERNO = {
    "comite": ("INT-GEST", "Comité semanal área procesal-mercantil"),
    "imputacion": ("INT-GEST", "Revisión imputación de horas semanal"),
    "webinar": ("INT-FORM", "Webinar: novedades de la Ley de Eficiencia de la Justicia"),
    "correos": ["Circular interna: cierre de facturación", "Evaluación anual - objetivos", "Nueva política de teletrabajo", "Convocatoria formación compliance"],
}
