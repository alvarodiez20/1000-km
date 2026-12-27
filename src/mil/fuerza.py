"""Rutinas de fuerza por fase. Los dibujos están en site/ejercicios/ (ver scripts/importar_dibujos.py)."""

from __future__ import annotations

def _e(nombre: str, musculos: str, para: str, pasos: list[str], ojo: str, por: str = "") -> dict:
    return {"nombre": nombre, "musculos": musculos.split(), "para": para, "pasos": pasos, "ojo": ojo, "por": por}


EJERCICIOS = {
    "sentadilla_goblet": _e("Sentadilla goblet", "cuadriceps gluteos",
        "Piernas fuertes para empujar en las cuestas y aguantar el frenazo de cada paso cuesta abajo.",
        ["Pies algo más abiertos que la cadera, puntas un poco hacia fuera y el peso pegado al pecho. Sin pesa, vale una mochila cargada.",
         "Coge aire y lleva la cadera atrás y abajo hasta que los muslos queden casi paralelos al suelo, o hasta donde llegues sin levantar los talones.",
         "Empuja el suelo con todo el pie y sube soltando el aire."],
        "Que las rodillas no se metan hacia dentro: siguen la dirección de las puntas."),
    "peso_muerto_rumano": _e("Peso muerto rumano", "isquios gluteos lumbar",
        "Refuerza la parte de atrás del muslo, que frena la pierna justo antes de apoyar, y el empuje de cadera al subir.",
        ["De pie, el peso en las manos y las rodillas un poco flexionadas. Se quedan así todo el rato.",
         "Lleva la cadera atrás, como para cerrar una puerta con el culo. El peso baja rozando las piernas y la espalda sigue recta.",
         "Cuando notes que tira detrás del muslo (suele ser bajo la rodilla), aprieta los glúteos y vuelve."],
        "No es una sentadilla ni hay que tocar el suelo: si la espalda se redondea, has bajado demasiado."),
    "talones_lentos": _e("Elevación de talones lenta", "gemelo soleo",
        "Prepara el gemelo y el tendón de Aquiles, que absorben y devuelven el golpe en cada zancada.",
        ["De pie, pies al ancho de la cadera y una mano en la pared para el equilibrio.",
         "Sube de puntillas todo lo que puedas y aguanta un segundo arriba.",
         "Baja contando 3 segundos hasta apoyar el talón."],
        "No rebotes ni te quedes a medio camino. Si se queda fácil, hazlo a una pierna."),
    "puente_una_pierna": _e("Puente de glúteo a una pierna", "gluteos isquios",
        "Un glúteo fuerte evita que la cadera se hunda en cada apoyo y que la rodilla se vaya hacia dentro.",
        ["Boca arriba, un pie apoyado cerca del culo y la otra pierna estirada en el aire.",
         "Empuja con el talón y sube la cadera hasta alinear hombros, cadera y rodilla.",
         "Aprieta un segundo arriba y baja despacio, sin llegar a descansar."],
        "La cadera no se ladea ni se arquea la zona lumbar. Si no sale, empieza con los dos pies.", "por pierna"),
    "plancha_lateral": _e("Plancha lateral", "oblicuos gluteos",
        "Sujeta el tronco y la cadera de lado, para no bambolearte cuando llega el cansancio o el terreno se complica.",
        ["Tumbado de lado, codo justo debajo del hombro y piernas estiradas.",
         "Sube la cadera hasta que el cuerpo sea una línea recta de la cabeza a los pies.",
         "Aguanta respirando y cambia de lado."],
        "No dejes que la cadera caiga o se vaya atrás. Versión fácil: rodillas apoyadas.", "por lado"),
    "sentadilla": _e("Sentadilla o prensa", "cuadriceps gluteos",
        "Más fuerza máxima: cada zancada te cuesta un porcentaje menor de lo que puedes hacer.",
        ["Barra sobre la parte alta de la espalda, no en el cuello, o siéntate en la prensa con los pies al ancho de la cadera.",
         "Baja controlando en unos 2 segundos, con el abdomen apretado.",
         "Sube con decisión empujando con todo el pie."],
        "Antes de cargar peso, que la técnica salga limpia. No redondees la espalda."),
    "talones_recta": _e("Talones con peso, rodilla recta", "gemelo",
        "Fuerza de gemelo para propulsarte, sobre todo en las subidas.",
        ["De pie con una mano en la pared: a una pierna, o a dos con una mancuerna o mochila cargada.",
         "Con la rodilla estirada, sube de puntillas del todo.",
         "Baja despacio. Si puedes, con la punta en un escalón para ganar recorrido."],
        "Sin doblar la rodilla para darte impulso."),
    "talones_flexionada": _e("Talones con peso, rodilla flexionada", "soleo",
        "El sóleo es de los músculos que más fuerza hacen al correr; con la rodilla doblada se trabaja más.",
        ["Sentado, las puntas apoyadas y un peso sobre los muslos, cerca de las rodillas.",
         "Sube los talones todo lo que puedas.",
         "Aguanta un segundo arriba y baja despacio."],
        "Aquí se puede con bastante peso: si salen 15 sin esfuerzo, añade."),
    "zancada_bulgara": _e("Zancada búlgara", "cuadriceps gluteos",
        "Correr es ir saltando de una pierna a otra: esto iguala las dos y prepara las bajadas.",
        ["De espaldas a un banco o una silla firme, apoya el empeine del pie de atrás.",
         "Baja recto, con el peso en el pie de delante, hasta que la rodilla de atrás casi toque el suelo.",
         "Sube empujando con la pierna de delante."],
        "Si el talón de delante se levanta, da un paso más largo. Empieza sin peso.", "por pierna"),
    "plancha": _e("Plancha", "abdomen",
        "Un tronco firme para no encorvarte al final de las tiradas largas ni con la mochila de monte.",
        ["Antebrazos en el suelo con los codos bajo los hombros.",
         "Estira las piernas y apóyate en las puntas, con el cuerpo en línea recta.",
         "Aprieta abdomen y glúteos y respira."],
        "La cadera ni se hunde ni sube en pico. Versión fácil: rodillas apoyadas."),
    "sentadilla_pesada": _e("Sentadilla pesada", "cuadriceps gluteos",
        "Fuerza máxima, que ayuda a gastar menos al mismo ritmo.",
        ["Haz antes 2 o 3 series de calentamiento subiendo el peso.",
         "Baja controlando con el abdomen apretado.",
         "Sube con toda la intención, aunque la barra vaya lenta."],
        "Deja siempre 1 o 2 repeticiones sin hacer. Sin soportes de seguridad, no cargues a tope."),
    "peso_muerto": _e("Peso muerto", "gluteos isquios lumbar",
        "Fuerza de toda la cadena de atrás para subir con potencia.",
        ["Barra sobre el medio del pie; agáchate y cógela con la espalda recta.",
         "Empuja el suelo con los pies y ponte de pie con la barra pegada a las piernas.",
         "Bájala controlando, llevando primero la cadera atrás."],
        "La espalda recta manda más que el peso. Si es tu primera vez, que alguien te mire."),
    "talones_pesados": _e("Elevación de talones pesada", "gemelo soleo",
        "Un tendón de Aquiles más resistente y más rígido, que devuelve mejor cada impulso.",
        ["De pie con bastante peso y una mano de apoyo.",
         "Sube fuerte hasta arriba del todo.",
         "Baja en 2 o 3 segundos."],
        "Mejor menos peso que recortar el recorrido."),
    "pogos": _e("Saltos de pogo", "gemelo soleo",
        "Enseña al tobillo a rebotar como un muelle: menos tiempo en el suelo y zancada más barata.",
        ["De pie, rodillas casi rectas. Como saltar a la comba, con cuerda o sin ella.",
         "Da saltitos rápidos y bajos, empujando solo con el tobillo.",
         "Cae sobre la parte delantera del pie y vuelve a salir enseguida."],
        "Calienta antes y hazlos sobre suelo firme. Si molesta el Aquiles, déjalos."),
    "escalon_salto": _e("Escalón con salto", "cuadriceps gluteos gemelo",
        "Potencia a una pierna para las rampas y los escalones del monte.",
        ["Un pie sobre un escalón o banco bajo y estable.",
         "Empuja con esa pierna y salta hacia arriba.",
         "Aterriza suave, doblando la rodilla, y repite. Luego la otra."],
        "Prioriza aterrizar bien antes que saltar mucho.", "por pierna"),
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


# ejercicio: (dibujo de Workout Guide, orden de sus fotogramas desde la postura inicial)
DIBUJOS = {
    "sentadilla_goblet": ("goblet-squat", (3, 2, 1)),
    "peso_muerto_rumano": ("dumbbell-romanian-deadlift", (3, 2, 1)),
    "talones_lentos": ("calf-raise", (3, 2, 1)),
    "puente_una_pierna": ("single-leg-glute-bridge", (3, 2, 1)),
    "plancha_lateral": ("side-plank", (2,)),
    "sentadilla": ("squat", (1, 2, 3)),
    "talones_recta": ("single-leg-calf-raise", (3, 2, 1)),
    "talones_flexionada": ("seated-calf-raise", (3, 2, 1)),
    "zancada_bulgara": ("bulgarian-split-squat", (3, 2, 1)),
    "plancha": ("plank", (1,)),
    "sentadilla_pesada": ("squat", (1, 2, 3)),
    "peso_muerto": ("deadlift", (3, 2, 1)),
    "talones_pesados": ("standing-calf-raise", (3, 2, 1)),
    "pogos": ("jump-rope", (3, 2, 1)),
    "escalon_salto": ("step-up", (3, 1, 2)),
}
# milisegundos en: postura inicial, intermedia, final e intermedia de vuelta
TEMPOS = {"talones_lentos": (500, 250, 900, 1500), "pogos": (170, 130, 170, 130), "escalon_salto": (700, 300, 500, 300)}
TEMPO = (900, 350, 900, 350)

NOTAS = {
    "A": "Calienta 5 minutos. Descansa 1 minuto entre series. Peso que te deje hacer 2 o 3 repeticiones más: esta fase es para aprender el gesto.",
    "B": "Calienta 5 minutos. Descansa 2 minutos entre series. Sube el peso cuando completes todas las repeticiones con buena técnica.",
    "C": "Calienta 10 minutos. Descansa 2 o 3 minutos entre series. Primero los saltos, estando fresco, y después las pesas.",
}


# ejercicios en los que tiene sentido apuntar los kilos
CON_PESO = {"sentadilla_goblet", "peso_muerto_rumano", "sentadilla", "talones_recta", "talones_flexionada",
            "zancada_bulgara", "sentadilla_pesada", "peso_muerto", "talones_pesados"}
DESCANSOS = {"A": 60, "B": 120, "C": 150}  # s entre series


def descripcion(clave: str) -> str:
    return ", ".join(f"{EJERCICIOS[e]['nombre']} {series}" for e, series in RUTINAS[clave][1]) + "."


def catalogo() -> dict:
    def ficha(e: str, series: str) -> dict:
        slug, order = DIBUJOS[e]
        return {"id": e, "series": series, **EJERCICIOS[e], "tempo": TEMPOS.get(e, TEMPO), "peso": e in CON_PESO,
                "fotos": [f"ejercicios/{slug}-{i}.webp" for i in range(len(order))]}

    return {k: {"titulo": titulo, "nota": NOTAS[k], "descanso": DESCANSOS[k], "ejercicios": [ficha(e, series) for e, series in lista]}
            for k, (titulo, lista) in RUTINAS.items()}
