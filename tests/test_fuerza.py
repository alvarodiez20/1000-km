import datetime as dt
import json
import pathlib
import re

from mil import fuerza, planner, weekly

SITE = pathlib.Path(__file__).resolve().parents[1] / "site"
HTML = (SITE / "index.html").read_text(encoding="utf-8")


def test_every_exercise_has_a_drawing():
    assert set(fuerza.DIBUJOS) == set(fuerza.EJERCICIOS)
    assert {e for _, rows in fuerza.RUTINAS.values() for e, _ in rows} == set(fuerza.EJERCICIOS)
    for routine in fuerza.catalogo().values():
        for x in routine["ejercicios"]:
            assert all((SITE / f).is_file() for f in x["fotos"]), x["id"]


def test_every_exercise_is_explained():
    block = HTML[HTML.index("const MUSCULOS"):HTML.index("const quieto")]
    known = set(re.findall(r"^  (\w+):", block, re.M))
    for e in fuerza.EJERCICIOS.values():
        assert e["para"] and e["ojo"] and len(e["pasos"]) == 3
        assert e["musculos"] and set(e["musculos"]) <= known


def test_every_muscle_is_on_the_body_map():
    body = json.loads((SITE / "cuerpo.json").read_text(encoding="utf-8"))
    groups = set(body["delante"]["musculos"]) | set(body["detras"]["musculos"])
    block = HTML[HTML.index("const MUSCULOS"):HTML.index("const quieto")]
    assert set(re.findall(r'^  \w+: \["[^"]+", "(\w+)"', block, re.M)) <= groups


def test_week_lists_what_to_do_and_marks_what_is_done(cfg):
    plan = planner.generate_plan(cfg)
    cfg = {**cfg, "carreras": [{"nombre": "Corta", "fecha": "2027-02-14", "km": 12, "desnivel_m": 575}]}
    acts = [{"date": d, "distance_km": km, "duration_s": 1800} for d, km in
            (("2026-12-22", 5.4), ("2026-12-23", 6.1), ("2026-12-25", 10.6))]
    now, *rest = weekly.guide(cfg, plan, acts, dt.date(2026, 12, 25), 160)
    todo = {x["que"]: x for x in now["hacer"]}
    assert set(todo) == {"larga", "suaves", "fuerza"}
    assert todo["larga"]["hecho"] and todo["suaves"]["hecho"] and "hecho" not in todo["fuerza"]
    assert todo["fuerza"]["rutina"] == "A"
    assert all(w["hacer"] for w in rest)
    race = next(w for w in rest if w["tipo"] == "carrera")
    assert race["hacer"][0]["que"] == "carrera"
