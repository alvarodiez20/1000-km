import datetime as dt

from mil import progreso


def run(speed, hr, seconds=3000):
    t = list(range(0, seconds + 1, 10))
    return {"series": {"t": t, "hr": [hr] * len(t), "v": [speed] * len(t), "gap": [speed] * len(t)}}


def test_reference_pace_uses_only_running_after_warmup():
    d = run(2.5, 150)
    d["series"]["v"][40] = 1.0  # andando
    rows = progreso.samples(d)
    assert rows[0][0] == 10 and len(rows) == (3000 - 300) // 10 - 1
    assert progreso.at_reference(rows, 150, 70) == 2.5
    assert progreso.at_reference(progreso.samples(run(2.5, 195)), 150, 70) is None


def test_monthly_test_needs_a_flat_run_close_to_the_ceiling():
    d = run(2.5, 156)
    d["series"]["dist"] = [2.5 * t for t in d["series"]["t"]]
    flat = {"distance_km": 7.5, "elev_gain_m": 20}
    assert progreso.monthly_test(flat, d, 160) == {"km": 4.5, "lpm": 156}
    assert progreso.monthly_test({**flat, "elev_gain_m": 200}, d, 160) is None
    assert progreso.monthly_test(flat, run(2.5, 170), 160) is None
    short = run(2.5, 156, 1500)
    short["series"]["dist"] = [2.5 * t for t in short["series"]["t"]]
    assert progreso.monthly_test(flat, short, 160) is None


def test_progress_sees_faster_pace_at_the_same_pulse():
    acts = [{"date": "2026-10-20", "distance_km": 7.0}, {"date": "2026-12-20", "distance_km": 8.0}]
    details = {"2026-10-20": run(2.4, 155), "2026-12-20": run(2.7, 155)}
    p = progreso.progress(acts, details, dt.date(2026, 12, 27), [(0, 151), (152, 160)], 160, 70, lambda a: a["date"])
    assert p["ritmo_ref"]["ahora"] < p["ritmo_ref"]["antes"]
    assert [z["zona"] for z in p["zonas"]] == [2]
    assert {s["id"]: s["tendencia"] for s in p["senales"]}["larga"] == "mejor"
    assert len(p["puntos"]) == 2 and p["carreras"] == {"ahora": 1, "antes": 1}
    assert [m["mes"] for m in p["meses"]] == ["2026-10", "2026-12"] and p["desde"] == "2026-11-30"
