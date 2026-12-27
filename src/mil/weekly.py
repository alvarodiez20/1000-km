"""Guía por semanas, sin asignar nada a días concretos, y las carreras apuntadas en config.yaml.

Cada semana da un margen de kilómetros y una salida larga orientativa. Si hay una carrera por
delante, la salida larga crece poco a poco hacia ella, con descarga antes y después.
"""

from __future__ import annotations

import datetime as dt

from .fuerza import rutina_de_fase
from .planner import fase
from .util import fmt_hms, monday_of, to_date

PASO_LARGA = 1.5  # km que puede crecer la salida larga de una semana a la siguiente
PASO_SUBIDA = 75  # y metros de subida
CRECIMIENTO = 1.15  # y el volumen de referencia


def races(cfg: dict) -> list[dict]:
    out = [{**c, "fecha": to_date(c["fecha"]).isoformat()} for c in cfg.get("carreras") or []]
    return sorted(out, key=lambda c: c["fecha"])


def _peak(race: dict) -> float:
    return float(race["km"] if race["km"] <= 15 else round(race["km"] * 0.85))


def guide(cfg: dict, plan: dict, acts: list[dict], today: dt.date, ceiling: int, ahead: int = 4) -> list[dict]:
    """Semanas desde la actual hasta la última carrera (o `ahead` semanas si no quedan carreras)."""
    now = monday_of(today)
    pending = [r for r in races(cfg) if to_date(r["fecha"]) >= now]
    recent = [a for a in acts if today - dt.timedelta(days=30) <= to_date(a["date"]) <= today]
    long_km = max((a["distance_km"] for a in recent), default=5.0)
    climb = max((a.get("elev_gain_m") or 0 for a in recent), default=0)
    plan_long: dict[str, float] = {}
    for d in plan["days"]:
        if d["type"] == "run":
            m = monday_of(to_date(d["date"])).isoformat()
            plan_long[m] = max(plan_long.get(m, 0.0), d["km"])
    last_monday = monday_of(to_date(pending[-1]["fecha"])) + dt.timedelta(weeks=1) if pending else now + dt.timedelta(weeks=ahead - 1)

    out: list[dict] = []
    ref = None
    for w in plan["weeks"]:
        monday = to_date(w["monday"])
        if not now <= monday <= last_monday:
            continue
        sunday = monday + dt.timedelta(days=6)
        race = next((r for r in pending if to_date(r["fecha"]) >= monday), None)
        here = race if race and to_date(race["fecha"]) <= sunday else None
        just_raced = any(monday - dt.timedelta(days=7) <= to_date(r["fecha"]) < monday for r in pending)
        to_go = (monday_of(to_date(race["fecha"])) - monday).days // 7 if race else None
        easy_week = w["kind"] == "descarga"
        week = {"lunes": w["monday"], "semana": w["week"], "carrera": here["nombre"] if here else None, "larga_km": None, "desnivel_m": None}
        km = w["km"]

        if here:
            kind, km = "carrera", None
            focus = f"Semana de {here['nombre']}: poco y suave antes, para llegar con las piernas frescas."
        elif just_raced:
            kind, km = "recuperar", w["km"] * 0.6
            focus = "Recuperación: camina, rueda muy suave si te apetece y nada de apretar."
        elif race and to_go == 1:
            kind, km = "afinar", (ref or w["km"]) * 0.7
            week["larga_km"] = round(min(long_km, _peak(race)) * 0.6)
            focus = f"Baja el volumen: {race['nombre']} es la semana que viene."
        elif race:
            kind = "descarga" if easy_week else "preparar"
            steps = max(to_go - 1, 1)  # semanas hasta la de más volumen, dos antes de la carrera
            long_km = min(long_km + PASO_LARGA, long_km + (_peak(race) - long_km) / steps)
            week["larga_km"] = round(long_km * (0.75 if easy_week else 1.0))
            km = max(w["km"], week["larga_km"] * 1.8)
            if ref is not None:
                km = min(km, ref * CRECIMIENTO)
            km *= 0.85 if easy_week else 1.0
            if race.get("desnivel_m"):
                top = race["desnivel_m"] * 0.65
                climb = min(climb + PASO_SUBIDA, climb + (top - climb) / steps)
                week["desnivel_m"] = int(round(climb * (0.75 if easy_week else 1.0), -1))
            left = "1 semana" if to_go == 1 else f"{to_go} semanas"
            focus = f"{'Semana de descarga. ' if easy_week else ''}{left.capitalize()} para {race['nombre']}."
        else:
            kind = "descarga" if easy_week else "base"
            week["larga_km"] = round(plan_long.get(w["monday"], 0)) or None
            focus = "Semana de descarga." if easy_week else "Sumar kilómetros sin prisa."

        if km is not None:
            week["km_min"], week["km_max"] = round(km * 0.85), round(km * 1.1)
            if kind in ("preparar", "base"):
                ref = km
        week.update(tipo=kind, foco=focus)
        week["hacer"] = _todo(week, here, ceiling, rutina_de_fase(fase(w["week"])[0]))
        out.append(week)

    if out and out[0]["lunes"] == now.isoformat():
        first = out[0]
        done = [a for a in acts if now <= to_date(a["date"]) <= today]
        first["hecho_km"] = round(sum(a["distance_km"] for a in done), 1)
        first["hecho_tiempo"] = fmt_hms(sum(a.get("duration_s") or 0 for a in done))
        _mark_done(first, [a["distance_km"] for a in done])
        first["techo"] = ceiling
        first["consejos"] = _tips(pending, ceiling)
    return out


def _span(lo: int, hi: int) -> str:
    return f"{lo}-{hi}" if hi > lo else str(lo)


def _todo(week: dict, race: dict | None, ceiling: int, routine: str) -> list[dict]:
    """Lo que toca en la semana, sin días: salida larga (o carrera), rodajes suaves y fuerza."""
    kind, long_km = week["tipo"], week["larga_km"] or 0
    out: list[dict] = []
    if kind == "carrera":
        out.append({"que": "carrera", "valor": f"{race['km']} km", "texto": race["nombre"]})
        out.append({"que": "suaves", "n": 2, "valor": "1-2 x 3-5 km", "texto": "muy suaves, antes de la carrera"})
    else:
        if long_km:
            climb = f"+{week['desnivel_m']} m de subida" if week["desnivel_m"] else "a ritmo de charla"
            out.append({"que": "larga", "km": long_km, "valor": f"{long_km} km", "texto": climb})
        n = 2 if long_km and ((week["km_min"] + week["km_max"]) / 2 - long_km) / 2 <= 0.7 * long_km else 3
        lo = max(3, round((week["km_min"] - long_km) / n))
        hi = max(lo, round((week["km_max"] - long_km) / n))
        if kind == "recuperar":
            note = "muy suaves, o caminar"
        elif kind == "preparar" and week["desnivel_m"]:
            note = f"menos de {ceiling} lpm, una con cuestas"
        else:
            note = f"menos de {ceiling} lpm"
        out.append({"que": "suaves", "n": n, "valor": f"{n} x {_span(lo, hi)} km", "texto": note})
    if kind in ("carrera", "recuperar"):
        value, note = "0-1", "ligera, sin agujetas"
    elif kind in ("descarga", "afinar"):
        value, note = "1-2", "con la mitad de series"
    else:
        value, note = "2", "unos 25 min cada una"
    out.append({"que": "fuerza", "rutina": routine, "media": value != "2", "sesiones": 2 if value == "2" else 1, "valor": f"{value} x fuerza {routine}", "texto": note})
    return out


def _mark_done(week: dict, kms: list[float]) -> None:
    """Marca lo ya cumplido de la semana en curso. La fuerza no llega desde el reloj: no se marca."""
    kms = sorted(kms, reverse=True)
    for item in week["hacer"]:
        if item["que"] == "larga":
            item["hecho"] = bool(kms) and kms[0] >= 0.9 * item["km"]
            if item["hecho"]:
                kms = kms[1:]
        elif item["que"] == "suaves":
            item["hecho"] = len(kms) >= item["n"]
    if week.get("km_max") and week["hecho_km"] >= week["km_max"]:
        week["aviso"] = "Ya tienes los kilómetros de la semana: no hace falta sumar más."


def _tips(pending: list[dict], ceiling: int) -> list[str]:
    tips = ["Sal los días que te apetezca; el orden da igual, pero deja algún día entre salidas fuertes.",
            f"Suave es poder hablar mientras corres: menos de {ceiling} lpm.",
            "Evita la fuerza de piernas la víspera de la salida larga."]
    if any((r.get("desnivel_m") or 0) >= 300 for r in pending):
        tips.append("Tus carreras son de monte: sube andando rápido cuando pique y practica las bajadas.")
    return tips
