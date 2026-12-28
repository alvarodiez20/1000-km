"""Almacén JSON de actividades, bienestar y perfil. Idempotente: fusiona por id o fecha."""

from __future__ import annotations

from pathlib import Path

import yaml

from .util import read_json, to_date, write_json

ROOT = Path(".")

CABECERA_DIARIO = """# Lo que no registra el reloj. Se puede editar a mano (también desde la web de GitHub).
# El panel y este fichero son públicos: no apuntes aquí motivos médicos ni datos personales.
#   escalada y entreno (fuerza): un día por línea, "- AAAA-MM-DD". También se marcan desde el panel.
#   paron: periodos sin deporte, con "desde" y "hasta" (ambos incluidos)
"""


def paths(root: Path | None = None) -> dict[str, Path]:
    r = Path(root) if root else ROOT
    return {
        "activities": r / "data" / "activities.json",
        "wellness": r / "data" / "wellness.json",
        "profile": r / "data" / "profile.json",
        "plan": r / "plan" / "plan.json",
        "diary": r / "data" / "diario.yaml",
        "summary": r / "data" / "summary.json",
        "details": r / "data" / "detalle",
        "routes": r / "data" / "rutas",
        "public_routes": r / "data" / "rutas-publicas",
    }


def load_activities(root=None) -> list[dict]:
    return read_json(paths(root)["activities"], []) or []


def merge_activities(new: list[dict], root=None) -> tuple[int, int]:
    """Devuelve (añadidas, actualizadas)."""
    cur = {a["id"]: a for a in load_activities(root)}
    # La misma carrera puede llegar por Garmin y por intervals.icu con ids distintos: se reconoce
    # por la hora de inicio (al minuto) y una distancia parecida, y se conserva el id que ya había.
    by_start = {a.get("start", "")[:16]: a["id"] for a in cur.values() if a.get("start")}
    added = updated = 0
    for a in new:
        twin = by_start.get(a.get("start", "")[:16]) if a["id"] not in cur and a.get("start") else None
        if twin and abs(cur[twin]["distance_km"] - a["distance_km"]) <= max(0.3, 0.05 * a["distance_km"]):
            a = {**a, "id": twin, "source": cur[twin].get("source", a.get("source"))}
        if a["id"] in cur:
            if cur[a["id"]] != a:
                cur[a["id"]] = {**cur[a["id"]], **{k: v for k, v in a.items() if v is not None}}
                updated += 1
        else:
            cur[a["id"]] = a
            added += 1
    write_json(paths(root)["activities"], sorted(cur.values(), key=lambda a: (a["date"], a.get("start", ""))))
    return added, updated


def load_wellness(root=None) -> dict[str, dict]:
    return read_json(paths(root)["wellness"], {}) or {}


def merge_wellness(new: dict[str, dict], root=None) -> int:
    cur = load_wellness(root)
    n = 0
    for day, rec in new.items():
        clean = {k: v for k, v in rec.items() if v is not None}
        if not clean:
            continue
        cur[day] = {**cur.get(day, {}), **clean}
        n += 1
    write_json(paths(root)["wellness"], dict(sorted(cur.items())))
    return n


def load_profile(root=None) -> dict:
    return read_json(paths(root)["profile"], {}) or {}


def update_profile(fields: dict, root=None) -> dict:
    prof = load_profile(root)
    for k, v in fields.items():
        if v is None:
            continue
        if isinstance(v, dict) and isinstance(prof.get(k), dict):
            prof[k] = {**prof[k], **v}
        else:
            prof[k] = v
    write_json(paths(root)["profile"], prof)
    return prof


def load_diary(root=None) -> dict:
    """Días de escalada, entrenos de fuerza y parones, con las fechas como texto AAAA-MM-DD. Falla si hay una fecha mal escrita."""
    p = paths(root)["diary"]
    raw = (yaml.safe_load(p.read_text(encoding="utf-8")) if p.exists() else None) or {}
    iso = lambda d: to_date(d).isoformat()
    return {
        "escalada": sorted({iso(d) for d in raw.get("escalada") or []}),
        "entreno": sorted({iso(d) for d in raw.get("entreno") or []}),
        "paron": [{"desde": iso(x["desde"]), "hasta": iso(x["hasta"])} for x in raw.get("paron") or []],
    }


def set_climbing(days: list[str], root=None, remove: bool = False) -> int:
    """Apunta (o quita) días de escalada. Devuelve cuántos han cambiado."""
    diary = load_diary(root)
    cur = set(diary["escalada"])
    new = {to_date(d).isoformat() for d in days}
    out = cur - new if remove else cur | new
    diary["escalada"] = sorted(out)
    p = paths(root)["diary"]
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(CABECERA_DIARIO + yaml.safe_dump(diary, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return len(cur ^ out)
