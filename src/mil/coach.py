"""Coach por reglas: comenta cada carrera y da el consejo del momento. Sin IA ni servicios externos.

Se calcula al construir el panel (`mil build`) a partir de las carreras, su detalle y el plan.
No es consejo médico: son reglas sencillas de entrenamiento.
"""

from __future__ import annotations

import datetime as dt

from .planner import PASO, SPIKE
from .util import DIAS_LARGO, fmt_pace, to_date

CADENCIA_BAJA = 160


def _point(nivel: str, texto: str) -> dict:
    return {"nivel": nivel, "texto": texto}


def _km(v: float) -> str:
    return f"{v:.1f}".replace(".", ",")


def _samples(series: dict) -> list[tuple[float, float, float | None, float | None]]:
    """(segundo, duración del tramo, FC, velocidad) para cada punto de la gráfica."""
    t = series.get("t") or []
    hr, v = series.get("hr") or [None] * len(t), series.get("v") or [None] * len(t)
    return [(t[i], max(t[i] - t[i - 1], 0), hr[i], v[i])
            for i in range(1, len(t)) if t[i] is not None and t[i - 1] is not None]


def share_above(run: dict, detail: dict | None, ceiling: int) -> float | None:
    """Fracción del tiempo por encima del techo de rodaje fácil."""
    rows = [(d, hr) for _, d, hr, _ in _samples((detail or {}).get("series") or {}) if hr and d]
    total = sum(d for d, _ in rows)
    if total:
        return sum(d for d, hr in rows if hr > ceiling) / total
    z = run.get("hr_zone_s")
    return sum(z[2:]) / sum(z) if z and sum(z) else None


def _halves(detail: dict | None, warmup: float = 0) -> tuple[list, list] | None:
    rows = [r for r in _samples((detail or {}).get("series") or {}) if r[0] > warmup and r[1] and r[3] and r[3] > 0.5]
    total = sum(r[1] for r in rows)
    if total < 600:
        return None
    acc, first, second = 0.0, [], []
    for r in rows:
        acc += r[1]
        (first if acc <= total / 2 else second).append(r)
    return first, second


def _mean(rows: list, i: int) -> float | None:
    vals = [(r[i], r[1]) for r in rows if r[i]]
    w = sum(d for _, d in vals)
    return sum(x * d for x, d in vals) / w if w else None


def review_run(run: dict, detail: dict | None, previous: list[dict], planned: dict | None, ceiling: int) -> dict:
    points: list[dict] = []
    km = run["distance_km"]

    if planned and planned.get("km"):
        ratio = km / planned["km"]
        if ratio > 1.25:
            points.append(_point("ojo", f"Tocaban {_km(planned['km'])} km y has hecho {_km(km)}. El plan ya sube poco a poco: no hace falta adelantarlo."))
        elif ratio < 0.75:
            points.append(_point("info", f"Tocaban {_km(planned['km'])} km y has hecho {_km(km)}. No pasa nada, y no los sumes a la siguiente."))
        else:
            points.append(_point("bien", f"Distancia en línea con el plan ({_km(planned['km'])} km)."))

    lo = to_date(run["date"]) - dt.timedelta(days=30)
    prev = [a["distance_km"] for a in previous if to_date(a["date"]) >= lo]
    if prev and km > max(SPIKE * max(prev), max(prev) + PASO) + 0.05:
        points.append(_point("ojo", f"Es un {int((km / max(prev) - 1) * 100)}% más larga que tu carrera más larga de los 30 días previos. Sube la distancia más despacio."))

    above = share_above(run, detail, ceiling)
    if above is not None:
        pct = round(above * 100)
        if above > 0.3:
            points.append(_point("ojo", f"{pct}% del tiempo por encima de {ceiling} lpm. Si era un rodaje fácil, fue demasiado fuerte: baja el ritmo o alterna un minuto andando."))
        else:
            points.append(_point("bien", f"Intensidad controlada: solo un {pct}% del tiempo por encima de {ceiling} lpm."))

    halves = _halves(detail)
    if halves:
        v1, v2 = _mean(halves[0], 3), _mean(halves[1], 3)
        diff = 1000 / v2 - 1000 / v1
        if v2 < v1 * 0.95:
            points.append(_point("ojo", f"La segunda mitad fue {round(diff)} s/km más lenta: sal más tranquilo."))
        elif v2 > v1 * 1.03:
            points.append(_point("bien", f"Acabaste más rápido de lo que empezaste ({fmt_pace(1000 / v1)} y luego {fmt_pace(1000 / v2)} /km)."))

    halves = _halves(detail, warmup=300)
    if halves:
        ef = [(_mean(h, 3) or 0) / _mean(h, 2) if _mean(h, 2) else None for h in halves]
        if ef[0] and ef[1]:
            drift = (ef[0] - ef[1]) / ef[0]
            if drift > 0.05:
                points.append(_point("info", f"En la segunda mitad el pulso subió para el mismo ritmo (un {round(drift * 100)}%). Suele ser fatiga, calor, poca hidratación o base aeróbica por hacer."))

    cad = ((detail or {}).get("resumen") or {}).get("averageRunCadence")
    if cad and cad < CADENCIA_BAJA:
        points.append(_point("info", f"Cadencia de {round(cad)} pasos por minuto. Probar a subirla un 5% con pasos más cortos suele aliviar la carga en la rodilla."))

    if not points:
        points.append(_point("info", "Sin datos suficientes para comentar esta carrera."))
    nivel = "ojo" if any(p["nivel"] == "ojo" for p in points) else "bien"
    return {"nivel": nivel, "puntos": points, "fuerte": above is not None and above > 0.3}


def advice(plan: dict, acts: list[dict], reviews: dict, diary: dict, today: dt.date, ceiling: int,
           key_of) -> list[dict]:
    """Consejos para hoy, del más urgente al más general. `key_of(run)` da la clave de su comentario."""
    out: list[dict] = []
    runs = sorted((a for a in acts if to_date(a["date"]) <= today), key=lambda a: a.get("start") or a["date"])
    ran = {a["date"] for a in runs}
    plan_runs = [d for d in plan["days"] if d["type"] == "run"]
    yesterday = (today - dt.timedelta(days=1)).isoformat()

    for d in plan_runs:
        if d["date"] == yesterday and yesterday not in ran:
            why = " y fuiste a escalar" if yesterday in (diary.get("escalada") or []) else ""
            out.append(_point("info", f"Ayer tocaban {_km(d['km'])} km{why}. No los recuperes de golpe: sigue el plan desde la próxima sesión."))

    if runs and (today - to_date(runs[-1]["date"])).days > 7:
        out.append(_point("ojo", "Llevas más de una semana sin correr: vuelve con un rodaje corto y muy fácil antes de retomar el plan."))

    hard = sum(bool(reviews.get(key_of(a), {}).get("fuerte")) for a in runs[-3:])
    if hard >= 2:
        out.append(_point("ojo", f"{hard} de tus últimas 3 carreras fueron fuertes. Ahora mismo lo que más te hace mejorar es rodar despacio: menos de {ceiling} lpm."))

    plan_ceiling = plan["meta"]["zonas_fc"]["techo_facil"]
    if abs(plan_ceiling - ceiling) > 3:
        out.append(_point("info", f"El plan aún marca {plan_ceiling} lpm como techo fácil, pero con tus datos actuales de Garmin salen {ceiling}. Ejecuta `mil replan` para actualizarlo, y confirma tu umbral con el test de 30 minutos."))

    for d in plan_runs:
        day = to_date(d["date"])
        if day >= today and d["date"] not in ran:
            when = "Hoy" if day == today else "Mañana" if (day - today).days == 1 else "El " + DIAS_LARGO[day.weekday()]
            out.append(_point("bien", f"{when} toca {d['title'].lower()}: {_km(d['km'])} km en {d['zone'] or 'Z2'}, por debajo de {ceiling} lpm si es fácil."))
            break
    return out
