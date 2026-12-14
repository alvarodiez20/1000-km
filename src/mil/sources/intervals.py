"""Sincronización desde intervals.icu (vía oficial Garmin -> intervals.icu).

Por qué existe: la librería no oficial de Garmin solo funciona desde una IP residencial, así que
obliga a tener un ordenador encendido. intervals.icu recibe actividades y bienestar de Garmin por
su integración oficial y tiene una API abierta con clave personal que sí funciona desde GitHub
Actions. Así la sincronización corre sola en la nube.

Credenciales: variables de entorno INTERVALS_ATHLETE_ID e INTERVALS_API_KEY (en GitHub, como
secretos del repositorio). La API usa autenticación básica con usuario "API_KEY".

Igual que con Garmin: nunca se guardan coordenadas GPS ni nombres de actividad, y las funciones de
extracción son defensivas. `mil sync --fuente intervals --probe` guarda respuestas crudas (sin GPS)
en data/_probe/ para ajustar el extractor si algo no cuadra.
"""

from __future__ import annotations

import base64
import datetime as dt
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from .garmin import _num, find_key

BASE = "https://intervals.icu/api/v1"
PAUSA_S = 0.3
TIPOS_CARRERA = {"run", "virtualrun", "trailrun", "treadmillrun", "indoorrun", "trackrun"}


class IntervalsError(RuntimeError):
    pass


# ---------------------------------------------------------------- cliente HTTP


class Client:
    def __init__(self, athlete_id: str, api_key: str, base: str = BASE):
        self.athlete = athlete_id.strip()
        token = base64.b64encode(f"API_KEY:{api_key.strip()}".encode()).decode()
        self.headers = {"Authorization": f"Basic {token}", "Accept": "application/json", "User-Agent": "mil-1000km"}
        self.base = base

    def get(self, path: str, **params) -> Any:
        q = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None})
        url = f"{self.base}{path}" + (f"?{q}" if q else "")
        req = urllib.request.Request(url, headers=self.headers)
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                out = json.loads(r.read().decode("utf-8") or "null")
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise IntervalsError("intervals.icu rechazó las credenciales (401/403). Revisa INTERVALS_ATHLETE_ID e INTERVALS_API_KEY.") from e
            if e.code == 429:
                raise IntervalsError("intervals.icu devolvió 429 (límite de uso). Se reintentará en la próxima ejecución.") from e
            raise
        time.sleep(PAUSA_S)
        return out

    def activities(self, oldest: str, newest: str) -> list[dict]:
        return self.get(f"/athlete/{self.athlete}/activities", oldest=oldest, newest=newest) or []

    def streams(self, activity_id: str) -> Any:
        return self.get(f"/activity/{activity_id}/streams", types="time,heartrate")

    def wellness(self, oldest: str, newest: str) -> list[dict]:
        return self.get(f"/athlete/{self.athlete}/wellness", oldest=oldest, newest=newest) or []

    def athlete_info(self) -> dict:
        return self.get(f"/athlete/{self.athlete}") or {}


def connect() -> Client:
    aid, key = os.environ.get("INTERVALS_ATHLETE_ID"), os.environ.get("INTERVALS_API_KEY")
    if not aid or not key:
        raise IntervalsError("Faltan INTERVALS_ATHLETE_ID o INTERVALS_API_KEY en el entorno.")
    return Client(aid, key)


# ---------------------------------------------------------------- extracción


def _is_run(a: dict) -> bool:
    t = str(a.get("type") or "").lower().replace("_", "").replace(" ", "")
    return t in TIPOS_CARRERA or t.endswith("run")


# intervals.icu llama a los tipos "Run", "TrailRun"...; el resto del proyecto (Garmin y
# tipos_actividad de config.yaml) usa las claves de Garmin. Sin traducir, una carrera que llega
# por intervals.icu queda como "run" y no cuenta para los 1000 km.
_TIPO_GARMIN = {"run": "running", "trailrun": "trail_running", "virtualrun": "virtual_run",
                "treadmillrun": "treadmill_running", "trackrun": "track_running", "indoorrun": "indoor_running"}


def garmin_type(a: dict) -> str:
    t = str(a.get("type") or "Run").lower().replace("_", "").replace(" ", "")
    if t == "run" and a.get("trainer"):
        return "treadmill_running"
    return _TIPO_GARMIN.get(t, "running")


def normalize_activity(a: dict) -> dict | None:
    """Actividad de intervals.icu al esquema propio. None si no es carrera o es demasiado corta."""
    if not _is_run(a):
        return None
    dist_m = _num(a.get("distance")) or _num(a.get("icu_distance")) or 0.0
    if dist_m < 100:
        return None
    dur = _num(a.get("moving_time")) or _num(a.get("elapsed_time")) or 0.0
    start = str(a.get("start_date_local") or "")[:19]
    km = dist_m / 1000.0
    return {
        "id": f"intervals:{a.get('id')}",
        "source": "intervals",
        "date": start[:10],
        "start": start.replace(" ", "T"),
        "type": garmin_type(a),
        "distance_km": round(km, 3),
        "duration_s": round(dur, 1),
        "pace_s_km": round(dur / km, 1) if km > 0 and dur else None,
        "avg_hr": _num(a.get("average_heartrate")),
        "max_hr": _num(a.get("max_heartrate")),
        "elev_gain_m": _num(a.get("total_elevation_gain")),
        "calories": _num(a.get("calories")),
        "training_effect": None,
        "anaerobic_te": None,
        "vo2max": None,
        "hr_zone_s": None,
    }


def _stream(resp: Any, name: str) -> list | None:
    if isinstance(resp, dict):
        resp = resp.get("streams") or [dict(type=k, data=v) for k, v in resp.items() if isinstance(v, list)]
    for s in resp or []:
        if isinstance(s, dict) and str(s.get("type")).lower() == name:
            return s.get("data")
    return None


def zones_from_stream(resp: Any, floors: list[int]) -> list[float] | None:
    """Segundos en Z1..Z5 (con tus zonas, `floors` = límites inferiores) a partir del stream de FC."""
    hr = _stream(resp, "heartrate")
    if not hr:
        return None
    tm = _stream(resp, "time")
    out = [0.0] * 5
    for i, v in enumerate(hr):
        if v is None or v <= 0:
            continue
        if tm and i + 1 < len(tm) and tm[i + 1] is not None and tm[i] is not None:
            dtv = min(max(float(tm[i + 1]) - float(tm[i]), 0.0), 10.0)  # huecos por pausa: como mucho 10 s
        else:
            dtv = 1.0
        z = sum(1 for f in floors[1:] if v >= f)
        out[z] += dtv
    return [round(x, 1) for x in out] if sum(out) > 0 else None


def zones_from_icu(a: dict) -> list[float] | None:
    """Plan B: tiempos por zona que calcula intervals.icu con SUS zonas, agrupados en 5."""
    zt = a.get("icu_hr_zone_times")
    if not isinstance(zt, list) or not zt:
        return None
    zt = [float(x or 0) for x in zt]
    if len(zt) < 5:
        zt += [0.0] * (5 - len(zt))
    out = zt[:4] + [sum(zt[4:])]
    return out if sum(out) > 0 else None


def parse_wellness(rec: dict) -> dict:
    sleep = _num(rec.get("sleepSecs"))
    return {
        "rhr": _num(rec.get("restingHR")),
        "hrv_last_night": _num(rec.get("hrv")),
        "sleep_h": round(sleep / 3600, 2) if sleep else None,
        "sleep_score": _num(rec.get("sleepScore")),
    }


def parse_profile(athlete: dict, wellness: list[dict]) -> dict:
    out: dict[str, Any] = {}
    run = None
    for s in athlete.get("sportSettings") or []:
        if any("run" in str(t).lower() for t in s.get("types") or []):
            run = s
            break
    if run:
        out["fc_umbral"] = _num(run.get("lthr"))
        out["fc_max"] = _num(run.get("max_hr"))
    for rec in sorted(wellness, key=lambda r: str(r.get("id")), reverse=True):
        v = _num(rec.get("vo2max"))
        if v:
            out["vo2max"] = v
            break
    if out.get("fc_max") is None:
        out["fc_max"] = _num(find_key(athlete, ["max_hr"]))
    for k in ("vo2max", "fc_umbral", "fc_max"):
        if out.get(k) is not None:
            out[k] = round(out[k])
    return {k: v for k, v in out.items() if v is not None}


# ---------------------------------------------------------------- sincronización


def sync(client, days: int, floors: list[int], with_zones: bool = True, probe_dir: Path | None = None,
         known_ids: set[str] | None = None, today: dt.date | None = None) -> dict:
    today = today or dt.date.today()
    start = today - dt.timedelta(days=days)
    log: list[str] = []
    known_ids = known_ids or set()

    raw = client.activities(start.isoformat(), today.isoformat())
    activities = []
    for a in raw:
        n = normalize_activity(a)
        if not n:
            continue
        if with_zones and n["id"] not in known_ids:
            z = None
            try:
                s = client.streams(str(a.get("id")))
                z = zones_from_stream(s, floors)
                if probe_dir and not activities:
                    _dump(probe_dir, {"streams_sample": {"keys": [x.get("type") for x in s] if isinstance(s, list) else list(s or {})}})
            except IntervalsError:
                raise
            except Exception as e:  # noqa: BLE001
                log.append(f"streams: {type(e).__name__}")
            n["hr_zone_s"] = z or zones_from_icu(a)
        activities.append(n)

    # 30 días de bienestar: los avisos de recuperación comparan 7 contra 28 días
    w_raw = []
    try:
        w_raw = client.wellness((today - dt.timedelta(days=max(days, 30))).isoformat(), today.isoformat())
    except IntervalsError:
        raise
    except Exception as e:  # noqa: BLE001
        log.append(f"wellness: {type(e).__name__}")
    wellness = {str(r.get("id"))[:10]: parse_wellness(r) for r in w_raw if r.get("id")}

    athlete = {}
    try:
        athlete = client.athlete_info()
    except IntervalsError:
        raise
    except Exception as e:  # noqa: BLE001
        log.append(f"athlete: {type(e).__name__}")
    profile = parse_profile(athlete, w_raw)
    if probe_dir:
        _dump(probe_dir, {"activities_sample": raw[:2], "wellness_sample": w_raw[-2:],
                          "athlete_sport_settings": athlete.get("sportSettings")})
    raw_counts = {"actividades": len(raw), "carreras": len(activities), "días de bienestar": len(w_raw),
                  "ajustes de deporte": len(athlete.get("sportSettings") or [])}
    return {"activities": activities, "wellness": wellness, "profile": profile, "log": log, "raw": raw_counts}


def _dump(d: Path, payload: dict) -> None:
    from .garmin import _scrub

    d.mkdir(parents=True, exist_ok=True)
    for k, v in payload.items():
        txt = json.dumps(v, ensure_ascii=False, indent=2, default=str)
        txt = _scrub(txt)
        import re
        txt = re.sub(r'("(?:name|start_latlng|end_latlng|latlng|polyline|map)"\s*:\s*)("[^"]*"|\[[^\]]*\])', r'\1null', txt)
        (d / f"intervals_{k}.json").write_text(txt, encoding="utf-8")
