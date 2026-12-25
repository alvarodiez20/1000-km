"""Recorrido GPS de cada carrera, recortado antes de publicarlo.

Un recorrido enseña desde dónde sales a correr, y el repositorio y la web son públicos. Por eso hay dos copias:
- data/rutas/: el recorrido completo. Git la ignora; nunca sale de tu ordenador.
- data/rutas-publicas/: sin ningún punto a menos de RECORTE_M de una salida o llegada (de cualquier
  carrera, también si se vuelve a pasar por allí a mitad). Es la única que se sube y la única que se pinta.
"""

from __future__ import annotations

import math
import random
from pathlib import Path
from typing import Any

from .detail import detail_key
from .sources.garmin import _num, _safe
from .util import read_json, write_json

RECORTE_M = 500
# Si los cortes quedaran en un círculo centrado en tu puerta, el centro se podría calcular. Por eso el círculo
# se desplaza hasta DESVIO_M en una dirección secreta (guardada en data/rutas/) y crece lo mismo.
DESVIO_M = 150


def parse_route(resp: Any) -> list[list[float]]:
    """[[lat, lon], ...] de la respuesta de detalle de Garmin; nada más."""
    line = ((resp or {}).get("geoPolylineDTO") or {}).get("polyline") if isinstance(resp, dict) else None
    out = []
    for p in line or []:
        lat, lon = _num(p.get("lat")), _num(p.get("lon"))
        if lat is not None and lon is not None:
            out.append([round(lat, 5), round(lon, 5)])
    return out


def fetch_missing(client, acts: list[dict], dest: Path, log: list[str] | None = None) -> int:
    """Descarga el recorrido de las carreras de `acts` que aún no tengan fichero. Devuelve cuántos.

    Una carrera sin GPS (cinta) se guarda con la lista vacía para no volver a pedirla.
    """
    pending = {detail_key(a["start"]): a for a in acts
               if a.get("start") and a.get("source") != "manual"
               and not (dest / f"{detail_key(a['start'])}.json").exists()}
    if not pending:
        return 0
    days = sorted(a["date"] for a in pending.values())
    done = 0
    for item in _safe(client.get_activities_by_date, days[0], days[-1], log=log) or []:
        key = detail_key(item.get("startTimeLocal"))
        if key not in pending:
            continue
        resp = _safe(client.get_activity_details, str(item.get("activityId")), maxchart=100, maxpoly=2000, log=log)
        if not resp:
            continue
        points = parse_route(resp)
        write_json(dest / f"{key}.json", points)
        pending.pop(key)
        done += bool(points)
    return done


def _metres(a, b) -> float:
    """Distancia aproximada entre dos [lat, lon] cercanos."""
    dy = (a[0] - b[0]) * 111_320
    dx = (a[1] - b[1]) * 111_320 * math.cos(math.radians((a[0] + b[0]) / 2))
    return math.hypot(dx, dy)


def _shift(point, north_m: float, east_m: float) -> list[float]:
    return [point[0] + north_m / 111_320, point[1] + east_m / (111_320 * math.cos(math.radians(point[0])))]


def trim(route: list, centers: list, radius: float) -> list[list]:
    """Tramos del recorrido que quedan fuera de todos los círculos. Sin líneas que crucen un hueco."""
    segments, cur = [], []
    for p in route:
        if any(_metres(p, c) < radius for c in centers):
            segments.append(cur)
            cur = []
        else:
            cur.append(p)
    return [s for s in [*segments, cur] if len(s) > 1]


def _offset(raw: Path) -> tuple[float, float]:
    path = raw / "desvio"
    saved = read_json(path)
    if not saved:
        rnd = random.SystemRandom()
        angle, length = rnd.uniform(0, 2 * math.pi), rnd.uniform(DESVIO_M / 3, DESVIO_M)
        saved = [length * math.cos(angle), length * math.sin(angle)]
        write_json(path, saved)
    return saved[0], saved[1]


def publish(raw: Path, public: Path) -> int:
    """Rehace las copias recortadas a partir de los recorridos completos. Devuelve cuántas tienen algo que pintar.

    Se rehacen todas: una salida desde un sitio nuevo obliga a recortar también las anteriores.
    """
    routes = {f.name: read_json(f) for f in sorted(raw.glob("*.json"))}
    ends = [p for r in routes.values() if r for p in (r[0], r[-1])]
    if not ends:
        return 0  # sin originales (p. ej. en GitHub Actions) no se toca lo ya publicado
    north, east = _offset(raw)
    centers = [_shift(p, north, east) for p in ends]
    done = 0
    for name, route in routes.items():
        segments = trim(route or [], centers, RECORTE_M + DESVIO_M)
        write_json(public / name, segments)
        done += bool(segments)
    return done
