import datetime as dt

from mil import coach, detail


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


def test_coach_flags_a_hard_easy_run():
    run = {"date": "2026-12-23", "distance_km": 6.0, "hr_zone_s": [0, 100, 500, 400, 0]}
    r = coach.review_run(run, None, [], {"km": 4.0}, 160)
    assert r["fuerte"] and r["nivel"] == "ojo"
    assert any("Tocaban 4,0 km" in p["texto"] for p in r["puntos"])


def test_coach_advice_after_skipped_run_and_climbing():
    plan = {"meta": {"zonas_fc": {"techo_facil": 160}}, "days": [
        {"date": "2026-12-24", "type": "run", "km": 4.5, "title": "Rodaje", "zone": "Z2"},
        {"date": "2026-12-27", "type": "run", "km": 5.5, "title": "Tirada larga", "zone": "Z2"}]}
    out = coach.advice(plan, [{"date": "2026-12-23"}], {}, {"escalada": ["2026-12-24"]}, dt.date(2026, 12, 25), 160,
                       lambda a: a["date"])
    assert "escalar" in out[0]["texto"]
    assert out[-1]["texto"].startswith("El domingo toca tirada larga")
