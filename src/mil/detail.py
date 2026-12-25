"""Detalle de cada carrera tal como lo enseña Garmin Connect: resumen, parciales, zonas y gráficas.

Un fichero por carrera en data/detalle/, con la hora de inicio como nombre: así sirve igual si la
carrera llegó antes por intervals.icu con otro id. Todo lo que se guarda sale de listas cerradas de
campos: nunca coordenadas GPS, lugar, nombre de la actividad ni Body Battery (dato de salud).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .sources.garmin import _num, _safe, parse_hr_zones
from .util import write_json

RESUMEN = (
    "distance", "duration", "movingDuration", "elapsedDuration",
    "averageSpeed", "averageMovingSpeed", "maxSpeed", "avgGradeAdjustedSpeed",
    "averageHR", "maxHR", "minHR", "recoveryHeartRate",
    "averageRunCadence", "maxRunCadence", "strideLength", "verticalOscillation", "verticalRatio",
    "groundContactTime", "averagePower", "maxPower", "normalizedPower", "totalWork",
    "elevationGain", "elevationLoss", "minElevation", "maxElevation",
    "calories", "bmrCalories", "steps", "waterEstimated",
    "trainingEffect", "anaerobicTrainingEffect", "trainingEffectLabel", "activityTrainingLoad",
    "moderateIntensityMinutes", "vigorousIntensityMinutes", "directWorkoutFeel", "directWorkoutRpe",
)
MEJORES = ("fastestSplit_1000", "fastestSplit_1609", "fastestSplit_5000")
PARCIAL = (
    "distance", "duration", "averageSpeed", "avgGradeAdjustedSpeed", "averageHR", "maxHR",
    "averageRunCadence", "averagePower", "groundContactTime", "strideLength",
    "verticalOscillation", "verticalRatio", "elevationGain", "elevationLoss", "calories",
)
# clave de Garmin -> (nombre corto de la serie, decimales)
SERIES = {
    "sumDistance": ("dist", 0), "sumDuration": ("t", 0), "directHeartRate": ("hr", 0),
    "directSpeed": ("v", 3), "directGradeAdjustedSpeed": ("gap", 3), "directElevation": ("ele", 1),
    "directDoubleCadence": ("cad", 0), "directPower": ("pot", 0), "directStrideLength": ("zancada", 1),
    "directGroundContactTime": ("contacto", 0), "directVerticalOscillation": ("osc", 1),
    "directVerticalRatio": ("ratio", 1),
}


def detail_key(start: str) -> str:
    """'2026-12-23T16:10:21' -> '2026-12-23T1610' (al minuto, como reconoce gemelas el almacén)."""
    return str(start or "").replace(" ", "T")[:16].replace(":", "")


def _pick(src: Any, keys: tuple[str, ...]) -> dict:
    src = src if isinstance(src, dict) else {}
    return {k: src[k] for k in keys if isinstance(src.get(k), (int, float, str))}


def parse_series(resp: Any) -> dict[str, list]:
    if not isinstance(resp, dict):
        return {}
    idx = {m.get("key"): m.get("metricsIndex") for m in resp.get("metricDescriptors") or []}
    rows = [r.get("metrics") or [] for r in resp.get("activityDetailMetrics") or []]
    out: dict[str, list] = {}
    for key, (name, nd) in SERIES.items():
        i = idx.get(key)
        if i is None:
            continue
        col = [_num(r[i]) if i < len(r) else None for r in rows]
        if any(v for v in col):
            out[name] = [None if v is None else (round(v, nd) if nd else int(round(v))) for v in col]
    return out


def parse_weather(w: Any) -> dict | None:
    """Garmin da la temperatura en Fahrenheit y el viento en millas por hora."""
    if not isinstance(w, dict) or _num(w.get("temp")) is None:
        return None
    celsius = lambda f: None if _num(f) is None else round((float(f) - 32) * 5 / 9, 1)
    wind = _num(w.get("windSpeed"))
    return {
        "temp_c": celsius(w.get("temp")),
        "sensacion_c": celsius(w.get("apparentTemp")),
        "humedad": _num(w.get("relativeHumidity")),
        "viento_kmh": None if wind is None else round(wind * 1.609),
        "cielo": (w.get("weatherTypeDTO") or {}).get("desc"),
    }


def parse_power_zones(resp: Any) -> list[dict] | None:
    out = [{"z": z.get("zoneNumber"), "s": _num(z.get("secsInZone")), "desde": _num(z.get("zoneLowBoundary"))}
           for z in resp or [] if isinstance(z, dict) and z.get("zoneNumber")]
    return out if any(z["s"] for z in out) else None


def build_detail(listed: dict, activity: dict, splits: Any, hr_zones: Any, power_zones: Any,
                 weather: Any, series: Any) -> dict:
    summary = _pick((activity or {}).get("summaryDTO"), RESUMEN)
    summary.update(_pick(listed, MEJORES))
    laps = [_pick(lap, PARCIAL) for lap in (splits or {}).get("lapDTOs") or []]
    hrz = parse_hr_zones(hr_zones)
    floors = {z.get("zoneNumber"): _num(z.get("zoneLowBoundary")) for z in hr_zones or [] if isinstance(z, dict)}
    return {
        "resumen": summary,
        "parciales": laps,
        "zonas_fc": [{"z": i + 1, "s": s, "desde": floors.get(i + 1)} for i, s in enumerate(hrz)] if hrz else None,
        "zonas_potencia": parse_power_zones(power_zones),
        "tiempo": parse_weather(weather),
        "series": parse_series(series),
    }


def fetch_missing(client, acts: list[dict], dest: Path, log: list[str] | None = None) -> int:
    """Descarga el detalle de las carreras de `acts` que aún no tengan fichero. Devuelve cuántas."""
    pending = {detail_key(a["start"]): a for a in acts
               if a.get("start") and a.get("source") != "manual"
               and not (dest / f"{detail_key(a['start'])}.json").exists()}
    if not pending:
        return 0
    days = sorted(a["date"] for a in pending.values())
    listed = _safe(client.get_activities_by_date, days[0], days[-1], log=log) or []
    done = 0
    for item in listed:
        key = detail_key(item.get("startTimeLocal"))
        if key not in pending:
            continue
        aid = str(item.get("activityId"))
        activity = _safe(client.get_activity, aid, log=log)
        series = _safe(client.get_activity_details, aid, maxchart=300, maxpoly=0, log=log)
        if not activity or not series:
            continue  # incompleta: se reintenta en la próxima sincronización
        detail = build_detail(
            item, activity,
            _safe(client.get_activity_splits, aid, log=log),
            _safe(client.get_activity_hr_in_timezones, aid, log=log),
            _safe(client.get_activity_power_in_timezones, aid, log=log),
            _safe(client.get_activity_weather, aid, log=log),
            series,
        )
        write_json(dest / f"{key}.json", detail)
        pending.pop(key)
        done += 1
    return done
