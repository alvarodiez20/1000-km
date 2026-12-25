"""Exporta el plan a CSV y a iCalendar (.ics) para importarlo en Google Calendar, Apple Calendar, etc."""

from __future__ import annotations

import csv
import datetime as dt
from pathlib import Path


def to_csv(plan: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    cols = ["date", "weekday", "week", "phase_name", "week_kind", "type", "title", "km", "duration_min", "zone", "description", "cum_plan_km"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for d in plan["days"]:
            w.writerow(d)


def _esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _fold(line: str) -> str:
    raw = line.encode("utf-8")
    if len(raw) <= 74:
        return line
    out, cur = [], b""
    for ch in line:
        b = ch.encode("utf-8")
        if len(cur) + len(b) > (74 if not out else 73):
            out.append(cur.decode("utf-8"))
            cur = b
        else:
            cur += b
    out.append(cur.decode("utf-8"))
    return "\r\n ".join(out)


def to_ics(name: str, weeks: list[dict], races: list[dict], path: Path) -> int:
    """Calendario con las carreras y una nota por semana (el lunes). Nada asignado a días sueltos."""
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", f"PRODID:-//{name}//ES", "CALSCALE:GREGORIAN", f"X-WR-CALNAME:{_esc(name)}"]
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    events = []
    for w in weeks:
        km = f"{w['km_min']}-{w['km_max']} km" if "km_min" in w else w["carrera"]
        desc = w["foco"] + (f" Salida larga orientativa: {w['larga_km']} km." if w["larga_km"] else "")
        events.append((w["lunes"], "semana", f"Semana {w['semana']}: {km} orientativos" if "km_min" in w else f"Semana de {km}", desc))
    for r in races:
        climb = f", {r['desnivel_m']} m de subida" if r.get("desnivel_m") else ""
        events.append((r["fecha"], "carrera", f"Carrera: {r['nombre']} {r['km']} km", f"{r.get('lugar', '')}. {r['km']} km{climb}."))
    for date, kind, summary, desc in sorted(events):
        day = dt.date.fromisoformat(date)
        lines += [
            "BEGIN:VEVENT",
            f"UID:{date}-{kind}@{name.lower().replace(' ', '-')}",
            f"DTSTAMP:{stamp}",
            f"DTSTART;VALUE=DATE:{day.strftime('%Y%m%d')}",
            f"DTEND;VALUE=DATE:{(day + dt.timedelta(days=1)).strftime('%Y%m%d')}",
            f"SUMMARY:{_esc(summary)}",
            f"DESCRIPTION:{_esc(desc)}",
            "TRANSP:TRANSPARENT",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\r\n".join(_fold(l) for l in lines) + "\r\n", encoding="utf-8")
    return len(events)
