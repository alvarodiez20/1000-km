from pathlib import Path

from mil import routes
from mil.util import read_json, write_json


def test_parse_route_keeps_only_coordinates():
    resp = {"geoPolylineDTO": {"polyline": [{"lat": 40.123456789, "lon": -3.2, "time": 1, "speed": 2.0},
                                            {"lat": None, "lon": -3.2}]}}
    assert routes.parse_route(resp) == [[40.12346, -3.2]]
    assert routes.parse_route({}) == [] and routes.parse_route(None) == []


def test_routes_folder_is_never_committed():
    ignored = (Path(__file__).parent.parent / ".gitignore").read_text().split()
    assert "data/rutas/" in ignored


def _north(m, lat=40.0, lon=-3.0):
    return [lat + m / 111_320, lon]


def test_trim_cuts_both_ends_and_later_passes_without_bridging_the_gap():
    home = _north(0)
    route = [_north(m) for m in (0, 300, 700, 900, 200, 800, 1000)]
    assert routes.trim(route, [home], 500) == [[_north(700), _north(900)], [_north(800), _north(1000)]]


def test_publish_leaves_nothing_near_any_start_or_finish(tmp_path):
    raw, public = tmp_path / "rutas", tmp_path / "rutas-publicas"
    a = [_north(m) for m in range(0, 3001, 50)]
    b = [_north(m) for m in range(1500, -1501, -50)]  # sale de otro sitio y pasa por la primera salida
    write_json(raw / "a.json", a)
    write_json(raw / "b.json", b)
    assert routes.publish(raw, public) == 2
    ends = [a[0], a[-1], b[0], b[-1]]
    for name in ("a.json", "b.json"):
        for segment in read_json(public / name):
            assert all(routes._metres(p, e) >= routes.RECORTE_M for p in segment for e in ends)
    first = read_json(public / "a.json")
    assert routes.publish(raw, public) == 2 and read_json(public / "a.json") == first  # el desvío no cambia


def test_publish_without_originals_keeps_what_is_published(tmp_path):
    write_json(tmp_path / "pub" / "a.json", [[[1, 2], [3, 4]]])
    assert routes.publish(tmp_path / "nada", tmp_path / "pub") == 0
    assert read_json(tmp_path / "pub" / "a.json") == [[[1, 2], [3, 4]]]
