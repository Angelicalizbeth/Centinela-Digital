"""Directorio de instancias de apoyo (México) y reglas de canalización automática.
Números verificados en fuentes públicas en dic-2026 (guía de ACNUR México, Línea de la Vida/UNAM,
C5 CDMX). Confirma siempre los datos locales de tu estado antes de publicar."""

VIOLENCIAS = ["Física", "Psicológica", "Económica", "Patrimonial", "Sexual", "Digital", "Simbólica",
              "Acoso escolar (bullying)", "Discriminación", "Violencia de género", "Negligencia", "Otra"]
_MUJER = ["Violencia de género", "Sexual", "Física", "Psicológica", "Económica", "Patrimonial"]

DIRECTORIO = [
    {"id": "911", "nombre": "Emergencias 911", "tel": "911", "ambito": "Emergencia",
     "desc": "Auxilio inmediato si hay peligro para la vida o la integridad.", "atiende": []},
    {"id": "escuela", "nombre": "Orientación escolar / Dirección", "tel": "", "ambito": "Escuela",
     "desc": "Aplica el protocolo de la escuela y avisa a madres, padres o tutores.", "atiende": VIOLENCIAS},
    {"id": "vida", "nombre": "Línea de la Vida", "tel": "800 911 2000", "ambito": "Salud mental",
     "desc": "Apoyo emocional y psicológico gratuito y confidencial, las 24 horas.",
     "atiende": ["Psicológica", "Digital", "Simbólica", "Acoso escolar (bullying)", "Discriminación", "Sexual", "Física", "Violencia de género", "Otra"]},
    {"id": "dif", "nombre": "DIF / Procuraduría de Protección de Niñas, Niños y Adolescentes", "tel": "", "ambito": "Protección de menores",
     "desc": "Protege los derechos de menores. Busca la oficina de tu municipio o estado.",
     "atiende": ["Física", "Psicológica", "Sexual", "Negligencia", "Económica", "Patrimonial", "Acoso escolar (bullying)"]},
    {"id": "089", "nombre": "Denuncia Anónima 089", "tel": "089", "ambito": "Denuncia",
     "desc": "Reporta delitos sin dar tu nombre.", "atiende": ["Física", "Sexual", "Económica", "Patrimonial", "Digital", "Violencia de género"]},
    {"id": "fiscalia", "nombre": "Fiscalía / Ministerio Público", "tel": "", "ambito": "Denuncia",
     "desc": "Recibe denuncias cuando los hechos pueden ser un delito.", "atiende": ["Física", "Sexual", "Digital", "Patrimonial", "Económica", "Violencia de género"]},
    {"id": "079", "nombre": "Línea de las Mujeres 079", "tel": "079", "ambito": "Género",
     "desc": "Atención a mujeres en situación de violencia (línea nacional).", "atiende": _MUJER},
    {"id": "refugios", "nombre": "Red Nacional de Refugios", "tel": "800 822 4460", "ambito": "Género",
     "desc": "Centros de atención y refugios seguros para mujeres en situación de violencia.", "atiende": ["Violencia de género", "Física", "Sexual"]},
    {"id": "088", "nombre": "Policía Cibernética 088", "tel": "088", "ambito": "Violencia digital",
     "desc": "Denuncia y atención por violencia digital.", "atiende": ["Digital"]},
    {"id": "consejo", "nombre": "Consejo Ciudadano (CDMX)", "tel": "55 5533 5533", "ambito": "Apoyo y denuncia",
     "desc": "Apoyo emocional y denuncia por llamada o WhatsApp.", "atiende": ["Psicológica", "Física", "Sexual", "Digital", "Económica", "Patrimonial"]},
    {"id": "cndh", "nombre": "CNDH", "tel": "800 715 2000", "ambito": "Derechos humanos",
     "desc": "Quejas contra autoridades por violaciones a derechos humanos.", "atiende": ["Discriminación", "Simbólica", "Acoso escolar (bullying)"]},
]


def sugerir(tipo, riesgo):
    """Reglas de canalización automática: instancias que atienden el tipo; 911 primero si el riesgo es Alto."""
    lista = [d for d in DIRECTORIO if tipo in d["atiende"]]
    if riesgo == "Alto":
        lista.insert(0, DIRECTORIO[0])
    return lista[:5]
