"""¿Voy mejorando? Compara las últimas 4 semanas con las 8 anteriores usando las series de cada carrera.

Se usa el ritmo ajustado a la pendiente (`gap`), se quitan los primeros 5 minutos (el pulso tarda en
subir) y los tramos andando o parado. Son estimaciones: el calor, el frío o el sueño también mueven el pulso.
"""

from __future__ import annotations

import datetime as dt

from .util import to_date

CALENTAMIENTO = 300  # s que no cuentan
ANDANDO = 1.7        # m/s por debajo de los que no se considera correr
RECIENTE, ANTERIOR = 28, 56  # días de cada ventana
MIN_TRAMO = 180      # s mínimos para dar un ritmo o un pulso
MIN_REFERENCIA = 480
MIN_FRANJA = 600     # por debajo, una franja de ritmo dice poco
TIRADA = 2400        # s a partir de los que se mira la deriva
FRANJAS = [(300, 330), (330, 360), (360, 390), (390, 420), (420, 450), (450, 480)]  # s/km


def samples(detail: dict | None) -> list[tuple[float, float, float]]:
    """(duración, pulso, velocidad ajustada a pendiente) de los tramos corridos tras calentar."""
    s = (detail or {}).get("series") or {}
    t = s.get("t") or []
    empty = [None] * len(t)
    hr, v, gap = s.get("hr") or empty, s.get("v") or empty, s.get("gap") or empty
    out = []
    for i in range(1, len(t)):
        if t[i] is None or t[i - 1] is None or t[i] <= CALENTAMIENTO:
            continue
        if hr[i] and v[i] and v[i] >= ANDANDO:
            out.append((max(t[i] - t[i - 1], 0), hr[i], gap[i] or v[i]))
    return out


def _wmean(pairs: list[tuple[float, float]], minimum: float) -> float | None:
    w = sum(d for d, _ in pairs)
    return sum(d * x for d, x in pairs) / w if w >= minimum else None


def at_reference(rows: list, ref: int, rest: int, minimum: float = MIN_REFERENCIA) -> float | None:
    """Velocidad estimada a `ref` pulsaciones: proporcional a la reserva cardiaca usada."""
    return _wmean([(d, v * (ref - rest) / (hr - rest)) for d, hr, v in rows if ref - 20 <= hr <= ref + 10], minimum)


def drift(detail: dict | None) -> float | None:
    """Cuánto rinde menos cada pulsación en la segunda mitad (0,05 = un 5%). Solo en carreras largas."""
    rows = samples(detail)
    total = sum(r[0] for r in rows)
    if total < TIRADA - CALENTAMIENTO:
        return None
    acc, halves = 0.0, ([], [])
    for r in rows:
        acc += r[0]
        halves[acc > total / 2].append(r)
    ef = [_wmean([(d, v / hr) for d, hr, v in h], 1) for h in halves]
    return (ef[0] - ef[1]) / ef[0] if ef[0] and ef[1] else None


def _pace(v: float | None) -> int | None:
    return round(1000 / v) if v else None


def _avg(values: list) -> float | None:
    values = [v for v in values if v is not None]
    return sum(values) / len(values) if values else None


def progress(acts: list[dict], details: dict, today: dt.date, ranges: list, ceiling: int, rest: int, key_of) -> dict:
    windows = {"ahora": (today - dt.timedelta(days=RECIENTE - 1), today)}
    windows["antes"] = (windows["ahora"][0] - dt.timedelta(days=ANTERIOR), windows["ahora"][0] - dt.timedelta(days=1))
    runs = {k: [a for a in acts if lo <= to_date(a["date"]) <= hi] for k, (lo, hi) in windows.items()}
    rows = {k: [r for a in v for r in samples(details.get(key_of(a)))] for k, v in runs.items()}

    points = []
    for a in acts:
        v = at_reference(samples(details.get(key_of(a))), ceiling, rest)
        if v and to_date(a["date"]) <= today:
            points.append({"date": a["date"], "clave": key_of(a), "ritmo": _pace(v)})

    ref = {k: _pace(at_reference(r, ceiling, rest)) for k, r in rows.items()}
    zones = []
    for i, (lo, hi) in enumerate(ranges):
        z = {k: _pace(_wmean([(d, v) for d, hr, v in r if lo <= hr < hi + 1], MIN_TRAMO)) for k, r in rows.items()}
        if any(z.values()):
            zones.append({"zona": i + 1, "desde": lo, "hasta": hi, **z})
    bands = []
    for fast, slow in FRANJAS:
        b = {k: _wmean([(d, hr) for d, hr, v in r if fast <= 1000 / v < slow], MIN_FRANJA) for k, r in rows.items()}
        if any(b.values()):
            bands.append({"desde": fast, "hasta": slow, **{k: v and round(v) for k, v in b.items()}})

    def both(f):
        return {k: f(k) for k in windows}

    def summary(a, key):
        return (details.get(key_of(a)) or {}).get("resumen", {}).get(key)

    signals = []

    def signal(key, name, values, better, margin, why):
        now, before = values["ahora"], values["antes"]
        trend = None
        if now is not None and before is not None:
            trend = "igual" if abs(now - before) < margin else "mejor" if (now - before) * better > 0 else "peor"
        if now is not None or before is not None:
            signals.append({"id": key, "nombre": name, "ahora": now, "antes": before, "tendencia": trend, "porque": why})

    signal("deriva", "Deriva del pulso en tiradas", both(lambda k: (lambda d: None if d is None else round(d * 100, 1))(_avg([drift(details.get(key_of(a))) for a in runs[k]]))), -1, 2,
           "Cuánto sube el pulso para el mismo ritmo en la segunda mitad. Con más fondo, baja.")
    signal("larga", "Carrera más larga", both(lambda k: max((round(a["distance_km"], 1) for a in runs[k]), default=None)), 1, 0.5,
           "Aguantar más distancia con las mismas sensaciones es mejorar.")
    signal("esfuerzo", "Esfuerzo que marcas (0-10)", both(lambda k: (lambda e: None if e is None else round(e / 10, 1))(_avg([summary(a, "directWorkoutRpe") for a in runs[k]]))), -1, 0.5,
           "Lo que respondes en el reloj al terminar. Que lo mismo cueste menos es la señal que notarás antes.")
    signal("cadencia", "Cadencia", both(lambda k: (lambda c: None if c is None else round(c))(_avg([summary(a, "averageRunCadence") for a in runs[k]]))), 1, 3,
           "Pasos por minuto. No es forma física, pero pasos algo más cortos cargan menos la rodilla.")

    return {"techo": ceiling, "ritmo_ref": ref, "puntos": points, "zonas": zones, "franjas": bands, "senales": signals,
            "carreras": {k: len(v) for k, v in runs.items()}}
