"""Rutinas de fuerza por fase. Los dibujos de cada ejercicio están en site/index.html (FIGURAS)."""

from __future__ import annotations

# clave: (nombre, cómo se hace)
EJERCICIOS = {
    "sentadilla_goblet": ("Sentadilla goblet", "Peso pegado al pecho. Cadera atrás y abajo, talones en el suelo, rodillas hacia las puntas. Sin peso, vale una mochila cargada."),
    "peso_muerto_rumano": ("Peso muerto rumano", "Rodillas algo flexionadas. Lleva la cadera atrás con la espalda recta hasta notar la parte de atrás del muslo, y vuelve."),
    "talones_lentos": ("Elevación de talones lenta", "Sube de puntillas y baja contando 3 segundos. Apóyate en una pared."),
    "puente_una_pierna": ("Puente de glúteo a una pierna", "Boca arriba, un pie apoyado. Sube la cadera sin que se ladee y baja despacio."),
    "plancha_lateral": ("Plancha lateral", "Codo debajo del hombro. Sube la cadera hasta quedar en línea y aguanta. Los dos lados."),
    "sentadilla": ("Sentadilla o prensa", "Barra sobre la espalda (o prensa). Baja controlando y sube con decisión, sin redondear la espalda."),
    "talones_recta": ("Talones con peso, rodilla recta", "De pie, sube del todo y baja despacio. Trabaja el gemelo."),
    "talones_flexionada": ("Talones con peso, rodilla flexionada", "Sentado, peso sobre las rodillas, levanta los talones. Trabaja el sóleo."),
    "zancada_bulgara": ("Zancada búlgara", "Pie de atrás en un banco. Baja recto hasta que la rodilla de atrás casi toque el suelo."),
    "plancha": ("Plancha", "Antebrazos y puntas de los pies. Cuerpo en línea, sin hundir la cadera."),
    "sentadilla_pesada": ("Sentadilla pesada", "Pocas repeticiones con bastante peso y técnica limpia. Deja siempre una o dos sin hacer."),
    "peso_muerto": ("Peso muerto", "Barra pegada a las piernas, espalda recta. Empuja el suelo y ponte de pie."),
    "talones_pesados": ("Elevación de talones pesada", "De pie con peso. Sube fuerte y baja despacio."),
    "pogos": ("Saltos de pogo", "Saltitos cortos con las rodillas casi rectas, rebotando con el tobillo."),
    "escalon_salto": ("Escalón con salto", "Un pie en el escalón: empuja, salta y aterriza suave. Cambia de pierna."),
}

RUTINAS = {
    "A": ("Fuerza A: base", [("sentadilla_goblet", "3x10"), ("peso_muerto_rumano", "3x10"), ("talones_lentos", "3x15"),
                             ("puente_una_pierna", "3x12"), ("plancha_lateral", "3x30 s")]),
    "B": ("Fuerza B: carga", [("sentadilla", "3x6-8"), ("peso_muerto_rumano", "3x6-8"), ("talones_recta", "3x8"),
                              ("talones_flexionada", "3x10"), ("zancada_bulgara", "3x8"), ("plancha", "3x45 s")]),
    "C": ("Fuerza C: potencia", [("sentadilla_pesada", "3x5"), ("peso_muerto", "3x5"), ("talones_pesados", "3x6"),
                                 ("pogos", "3x20 s"), ("escalon_salto", "3x6")]),
}


def rutina_de_fase(fase: str) -> str:
    return fase if fase in ("A", "B") else "C"


def descripcion(clave: str) -> str:
    return ", ".join(f"{EJERCICIOS[e][0]} {series}" for e, series in RUTINAS[clave][1]) + "."


def catalogo() -> dict:
    return {k: {"titulo": titulo, "ejercicios": [{"id": e, "nombre": EJERCICIOS[e][0], "como": EJERCICIOS[e][1], "series": s}
                                                 for e, s in lista]}
            for k, (titulo, lista) in RUTINAS.items()}
