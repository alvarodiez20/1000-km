import datetime as dt

from mil import coach, detail, planner, weekly


def test_detail_never_keeps_location_or_names():
    listed = {"startTimeLocal": "2026-12-23 16:10:21", "activityName": "Mi barrio", "fastestSplit_1000": 362.7}
    activity = {"activityName": "Mi barrio", "locationName": "X", "summaryDTO": {
        "distance": 6000.0, "startLatitude": 40.1, "startLongitude": -3.2, "differenceBodyBattery": -9}}
    splits = {"lapDTOs": [{"distance": 1000.0, "startLatitude": 40.1}]}
    series = {"metricDescriptors": [{"key": "directLatitude", "metricsIndex": 0}, {"key": "directHeartRate", "metricsIndex": 1}],
              "activityDetailMetrics": [{"metrics": [40.1, 150.0]}]}
    d = detail.build_detail(listed, activity, splits, None, None, {"temp": 43, "windSpeed": 2, "latitude": 40.1}, series)
    text = str(d).lower()
    for banned in ("latitude", "longitude", "barrio", "bodybattery", "40.1"):
        assert banned not in text
    assert d["series"] == {"hr": [150]}
    assert d["tiempo"]["temp_c"] == 6.1
    assert d["resumen"] == {"distance": 6000.0, "fastestSplit_1000": 362.7}


def test_detail_key_matches_across_sources():
    assert detail.detail_key("2026-12-23 16:10:21") == detail.detail_key("2026-12-23T16:10:48") == "2026-12-23T1610"


def test_coach_flags_a_hard_run_without_prescribing():
    run = {"date": "2026-12-23", "distance_km": 6.0, "hr_zone_s": [0, 100, 500, 400, 0]}
    r = coach.review_run(run, None, [], 160)
    assert r["fuerte"] and r["nivel"] == "ojo"
    assert not any("Tocaba" in p["texto"] for p in r["puntos"])
    runs = [run, {**run, "date": "2026-12-24"}]
    out = coach.advice(runs, {x["date"]: r for x in runs}, dt.date(2026, 12, 25), 160, lambda a: a["date"])
    assert len(out) == 1 and "rodar despacio" in out[0]["texto"]
    assert all(len(p["corto"]) <= 45 for p in r["puntos"] + out)


def test_weekly_guide_builds_towards_each_race(cfg):
    plan = planner.generate_plan(cfg)
    cfg = {**cfg, "carreras": [{"nombre": "Corta", "fecha": dt.date(2027, 2, 14), "km": 12, "desnivel_m": 575},
                               {"nombre": "Larga", "fecha": "2027-05-01", "km": 21, "desnivel_m": 1200}]}
    acts = [{"date": "2026-12-23", "distance_km": 6.0, "duration_s": 2375}]
    weeks = weekly.guide(cfg, plan, acts, dt.date(2026, 12, 25), 160)
    by_monday = {w["lunes"]: w for w in weeks}
    assert weeks[0]["hecho_km"] == 6.0 and weeks[0]["consejos"]
    assert by_monday["2027-02-08"]["carrera"] == "Corta" and by_monday["2027-02-15"]["tipo"] == "recuperar"
    assert by_monday["2027-04-26"]["carrera"] == "Larga"
    longs = [w["larga_km"] for w in weeks if w["tipo"] in ("preparar", "descarga")]
    assert max(longs) == 18
    steps = [b["larga_km"] - a["larga_km"] for a, b in zip(weeks, weeks[1:])
             if a["tipo"] == b["tipo"] == "preparar"]
    assert max(steps) <= 2
    climbs = [w["desnivel_m"] for w in weeks if w["tipo"] == "preparar"]
    assert climbs[0] <= 100 and max(climbs) == 780
