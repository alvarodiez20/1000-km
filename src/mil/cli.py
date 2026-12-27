"""Interfaz de línea de comandos: `mil`."""

from __future__ import annotations

import argparse
import datetime as dt
import os
import shutil
import statistics
import sys
from pathlib import Path

import yaml

from . import analysis, coach, detail, exports, fuerza, progreso, routes, store, weekly
from . import zones as Z
from .planner import generate_plan, resolve_profile
from .replan import replan as do_replan
from .util import fmt_pace, parse_mmss, read_json, to_date, write_json

SITE_SRC = Path(__file__).resolve().parents[2] / "site"


def load_cfg(root: Path) -> dict:
    p = root / "config.yaml"
    if not p.exists():
        sys.exit("No encuentro config.yaml. Ejecuta `mil` desde la raíz del repositorio (o usa --raiz).")
    return yaml.safe_load(p.read_text(encoding="utf-8"))


def heart_zones(cfg: dict, root: Path) -> tuple[Z.HRZones, int]:
    """Zonas de FC y pulso en reposo."""
    eff = resolve_profile(cfg, store.load_profile(root))
    return Z.hr_zones(eff["fc_max"], eff["fc_reposo"], eff["fc_umbral"], eff["edad"]), eff["fc_reposo"] or 60


def easy_ceiling(cfg: dict, root: Path) -> int:
    return heart_zones(cfg, root)[0].easy_ceiling


def write_plan_files(plan: dict, root: Path, cfg: dict) -> None:
    P = store.paths(root)
    write_json(P["plan"], plan)
    exports.to_csv(plan, root / "plan" / "plan.csv")
    weeks = weekly.guide(cfg, plan, store.load_activities(root), dt.date.today(), easy_ceiling(cfg, root))
    n = exports.to_ics(plan["meta"]["proyecto"], weeks, weekly.races(cfg), root / "plan" / "mil-km.ics")
    print(f"Plan escrito: plan/plan.json, plan/plan.csv y plan/mil-km.ics ({n} eventos).")


def print_plan_header(plan: dict) -> None:
    m = plan["meta"]
    z = m["zonas_fc"]
    print(f"Total del plan: {m['total_plan_km']} km (objetivo {m['objetivo_km']:g}). Crecimiento por bloque: {m['crecimiento_por_bloque'] * 100:.1f}%.")
    if m.get("margen_semanas"):
        print(f"Plan completo el {m['fin_plan']}; margen de {m['margen_semanas']} semanas hasta el {m['fin']}.")
    print(f"VDOT {m['vdot']} ({m['vdot_src']}). Zonas de FC por {z['metodo']}{' (PROVISIONAL)' if z['provisional'] else ''}; techo de rodaje fácil {z['techo_facil']} lpm.")
    if m.get("aviso"):
        print("AVISO:", m["aviso"])


# ---------------------------------------------------------------- comandos


def cmd_plan(a, root: Path, cfg: dict) -> None:
    existing = read_json(store.paths(root)["plan"])
    if existing and existing["meta"].get("replan") and not a.forzar:
        sys.exit("Ya hay un replan guardado. Usa --forzar para regenerar el plan desde cero (se pierde el replan).")
    plan = generate_plan(cfg, store.load_profile(root))
    write_plan_files(plan, root, cfg)
    print_plan_header(plan)


def cmd_zonas(a, root: Path, cfg: dict) -> None:
    eff = resolve_profile(cfg, store.load_profile(root))
    z = Z.hr_zones(eff["fc_max"], eff["fc_reposo"], eff["fc_umbral"], eff["edad"])
    print(f"Zonas de FC por {z.method}{' (PROVISIONAL: faltan datos)' if z.provisional else ''}:")
    for i in range(1, 6):
        print("  ", z.label(i))
    print(f"VDOT {eff['vdot']} ({eff['vdot_src']}). Ritmos:")
    names = {"E": "Fácil", "T": "Umbral", "I": "Intervalos", "R": "Rectas"}
    for k, (f, s) in Z.pace_table(eff["vdot"]).items():
        print(f"   {names[k]:<11} {fmt_pace(f)} a {fmt_pace(s)} /km")


def cmd_garmin_login(a, root: Path, cfg: dict) -> None:
    from .sources import garmin
    garmin.login_interactive()


def _fetch_garmin(a, root: Path, cfg: dict, known: set[str], probe) -> dict:
    from .sources import garmin
    try:
        client = garmin.connect()
    except Exception as e:  # noqa: BLE001
        sys.exit(f"No se pudo iniciar sesión con los tokens guardados ({type(e).__name__}). Ejecuta `mil garmin-login` una vez desde tu ordenador. Si ves 429, espera unas horas.")
    valid = set(cfg.get("tipos_actividad") or garmin.TIPOS_DEFECTO)
    try:
        res = garmin.sync(client, a.dias, valid, with_zones=not a.sin_zonas, probe_dir=probe, known_ids=known)
        return {**res, "client": client}
    except RuntimeError as e:
        sys.exit(str(e))


def _fetch_intervals(a, root: Path, cfg: dict, known: set[str], probe) -> dict:
    from .sources import intervals
    eff = resolve_profile(cfg, store.load_profile(root))
    floors = Z.hr_zones(eff["fc_max"], eff["fc_reposo"], eff["fc_umbral"], eff["edad"]).floors
    try:
        return intervals.sync(intervals.connect(), a.dias, floors, with_zones=not a.sin_zonas, probe_dir=probe, known_ids=known)
    except intervals.IntervalsError as e:
        sys.exit(str(e))


def cmd_sync(a, root: Path, cfg: dict) -> None:
    known = {x["id"] for x in store.load_activities(root)}
    probe = root / "data" / "_probe" if a.probe else None
    fetch = _fetch_intervals if a.fuente == "intervals" else _fetch_garmin
    res = fetch(a, root, cfg, known, probe)
    added, updated = store.merge_activities(res["activities"], root)
    nw = store.merge_wellness(res["wellness"], root)
    rhr = [v["rhr"] for _, v in sorted(store.load_wellness(root).items())[-14:] if v.get("rhr")]
    fields = dict(res["profile"])
    if a.fuente == "intervals":
        # intervals.icu rellena FC máxima y umbral con estimaciones propias si nadie las configuró:
        # solo se usan para huecos, nunca para pisar lo que ya vino de Garmin o de un test.
        prev = store.load_profile(root)
        fields = {k: v for k, v in fields.items() if prev.get(k) is None}
    if rhr:
        fields["fc_reposo"] = round(statistics.median(rhr))
    fields["last_sync"] = dt.datetime.now().replace(microsecond=0).isoformat()
    fields["last_sync_src"] = a.fuente
    store.update_profile(fields, root)
    if res.get("client"):
        since = (dt.date.today() - dt.timedelta(days=a.dias)).isoformat()
        recent = [x for x in store.load_activities(root) if x["date"] >= since]
        try:
            n = detail.fetch_missing(res["client"], recent, store.paths(root)["details"], log=res["log"])
            print(f"Detalle descargado de {n} carreras.")
            routes.fetch_missing(res["client"], recent, store.paths(root)["routes"], log=res["log"])
            routes.publish(store.paths(root)["routes"], store.paths(root)["public_routes"])
        except RuntimeError as e:
            print(f"Detalle pendiente: {e}")
    nombre = "intervals.icu" if a.fuente == "intervals" else "Garmin"
    print(f"{nombre}: {added} carreras nuevas, {updated} actualizadas, {nw} días de bienestar. Perfil: {sorted(res['profile'])}.")
    if res.get("raw"):
        print("Recibido de la API:", ", ".join(f"{v} {k}" for k, v in res["raw"].items()))
    if res["log"]:
        print("Métricas no disponibles (normal si tu reloj no las genera):", "; ".join(sorted(set(res["log"]))))
    if a.probe:
        print("Respuestas crudas (sin GPS) en data/_probe/. No las subas a un repositorio público.")
    cmd_resumen(a, root, cfg)


def cmd_test(a, root: Path, cfg: dict) -> None:
    prof = store.load_profile(root)
    tests = dict(prof.get("tests") or {})
    if a.tipo == "5k":
        s = parse_mmss(a.tiempo)
        if not s:
            sys.exit("Indica el tiempo con --tiempo mm:ss")
        tests["5k_s"] = s
        tests["5k_fecha"] = (a.fecha or dt.date.today().isoformat())
        print(f"VDOT con tu 5K: {Z.vdot_from_race(5000, s):.1f}")
    else:
        if not a.fc:
            sys.exit("Indica la FC media de los últimos 20 min con --fc N")
        tests["lthr"] = int(a.fc)
        tests["lthr_fecha"] = (a.fecha or dt.date.today().isoformat())
        print(f"LTHR = {a.fc} lpm: zonas actualizadas.")
    store.update_profile({"tests": tests}, root)
    print("Ejecuta `mil replan` para recalcular ritmos y zonas de las semanas que quedan.")


def manual_activity(km: float, fecha: str, tiempo: str | None = None, hora: str | None = None,
                    tipo: str = "running") -> dict:
    """Carrera hecha sin el reloj. El id depende de fecha y distancia: repetir el comando no la duplica."""
    dt.date.fromisoformat(fecha)  # valida el formato
    if km <= 0:
        raise ValueError("La distancia debe ser mayor que 0")
    secs = parse_mmss(tiempo)
    act = {"id": f"manual:{fecha}:{km:g}", "date": fecha, "type": tipo, "source": "manual",
           "distance_km": float(km), "duration_s": secs, "pace_s_km": round(secs / km, 1) if secs else None,
           "avg_hr": None, "hr_zone_s": None}
    if hora:
        act["start"] = f"{fecha}T{hora}:00"
    return act


def cmd_manual(a, root: Path, cfg: dict) -> None:
    fecha = a.fecha or (dt.date.today() - dt.timedelta(days=1)).isoformat()
    try:
        act = manual_activity(a.km, fecha, a.tiempo, a.hora)
    except ValueError as e:
        sys.exit(str(e))
    added, updated = store.merge_activities([act], root)
    estado = "añadida" if added else ("actualizada" if updated else "ya estaba")
    ritmo = f", {fmt_pace(act['pace_s_km'])} /km" if act["pace_s_km"] else ""
    print(f"Carrera manual {estado}: {fecha}, {a.km:g} km{ritmo}.")
    cmd_resumen(a, root, cfg)


def cmd_escalada(a, root: Path, cfg: dict) -> None:
    days = a.fechas or [dt.date.today().isoformat()]
    try:
        n = store.set_climbing(days, root, remove=a.quitar)
    except ValueError as e:
        sys.exit(f"Fecha no válida (usa AAAA-MM-DD): {e}")
    print(f"Escalada: {n} días {'quitados' if a.quitar else 'apuntados'} en data/diario.yaml.")


def cmd_replan(a, root: Path, cfg: dict) -> None:
    old =read_json(store.paths(root)["plan"])
    if not old:
        sys.exit("Primero genera el plan con `mil plan`.")
    plan = do_replan(cfg, old, store.load_activities(root), store.load_profile(root), dt.date.today())
    write_plan_files(plan, root, cfg)
    print_plan_header(plan)
    r = plan["meta"]["replan"]
    print(f"Replan desde {r['desde']}: llevas {r['km_hechos']} km, faltan {r['km_restantes']} km; base semanal {r['km_semana_base']} km.")


def build_summary(root: Path, cfg: dict, private: bool, today: dt.date | None = None) -> dict:
    plan = read_json(store.paths(root)["plan"])
    if not plan:
        sys.exit("Primero genera el plan con `mil plan`.")
    include = private or bool(cfg.get("publicar_bienestar"))
    s = analysis.summarize(cfg, plan, store.load_activities(root), store.load_wellness(root), store.load_profile(root),
                           today or dt.date.today(), include_wellness=include, diary=store.load_diary(root))
    write_json(store.paths(root)["summary"], s)
    return s


def cmd_resumen(a, root: Path, cfg: dict) -> None:
    s = build_summary(root, cfg, private=getattr(a, "privado", False))
    print(f"Hecho {s['hecho_km']} / {s['objetivo_km']:g} km. Plan hasta hoy {s['plan_hasta_hoy_km']} km ({s['delta_km']:+.1f}). {s['estado']['texto']}")
    if s["proyeccion_km"] is not None:
        print(f"Proyección al ritmo de las últimas 4 semanas: {s['proyeccion_km']:.0f} km.")
    for al in s["alertas"]:
        print("!", al["texto"])


def cmd_detalles(a, root: Path, cfg: dict) -> None:
    from .sources import garmin
    log: list[str] = []
    try:
        client, acts = garmin.connect(), store.load_activities(root)
        n = detail.fetch_missing(client, acts, store.paths(root)["details"], log=log)
        routes.fetch_missing(client, acts, store.paths(root)["routes"], log=log)
        m = routes.publish(store.paths(root)["routes"], store.paths(root)["public_routes"])
    except RuntimeError as e:
        sys.exit(str(e))
    print(f"Detalle descargado de {n} carreras. Recorridos recortados con algo que enseñar: {m}.")
    if log:
        print("No disponible:", "; ".join(sorted(set(log))))


def panel_runs(root: Path, cfg: dict, today: dt.date) -> tuple[list[dict], dict, dict]:
    """Todas las carreras para el panel (la más reciente primero), sus ficheros de detalle y el resto de datos propios."""
    plan = read_json(store.paths(root)["plan"])
    types = set(cfg.get("tipos_actividad") or [])
    acts = sorted((x for x in store.load_activities(root) if not types or x["type"] in types),
                  key=lambda x: x.get("start") or x["date"])
    zones, rest = heart_zones(cfg, root)
    ceiling = zones.easy_ceiling
    key_of = lambda x: detail.detail_key(x.get("start") or x["date"])

    runs, details, reviews = [], {}, {}
    for i, x in enumerate(acts):
        key = key_of(x)
        det = read_json(store.paths(root)["details"] / f"{key}.json") if x.get("start") else None
        reviews[key] = coach.review_run(x, det, acts[:i], ceiling)
        if det:
            details[key] = det
        runs.append({"clave": key, "date": x["date"], "start": x.get("start"), "type": x["type"], "source": x.get("source"),
                     "km": round(x["distance_km"], 2), "duracion_s": x.get("duration_s"), "pace_s_km": x.get("pace_s_km"),
                     "avg_hr": x.get("avg_hr"), "max_hr": x.get("max_hr"), "elev_gain_m": x.get("elev_gain_m"),
                     "calories": x.get("calories"), "vo2max": x.get("vo2max"), "detalle": bool(det), "coach": reviews[key]})
    extra = {"coach": coach.advice(acts, reviews, today, ceiling, key_of),
             "guia": weekly.guide(cfg, plan, acts, today, ceiling),
             "objetivos": weekly.races(cfg),
             "fuerza": fuerza.catalogo(),
             "progreso": progreso.progress(acts, details, today, zones.ranges(), ceiling, rest, key_of)}
    return runs[::-1], details, extra


def cmd_build(a, root: Path, cfg: dict) -> None:
    s = build_summary(root, cfg, private=a.privado)
    out = root / "docs"
    out.mkdir(exist_ok=True)
    for name in ("index.html", "cuerpo.json", "cuerpo-LICENSE.txt"):
        shutil.copy(SITE_SRC / name, out / name)
    shutil.copytree(SITE_SRC / "ejercicios", out / "ejercicios", dirs_exist_ok=True)
    runs, details, extra = panel_runs(root, cfg, dt.date.today())
    shutil.rmtree(out / "detalle", ignore_errors=True)
    for key, det in details.items():
        # Siempre la copia recortada, también en local: lo que ves es lo que se publica.
        route = read_json(store.paths(root)["public_routes"] / f"{key}.json")
        write_json(out / "detalle" / f"{key}.json", {**det, "ruta": route} if route else det)
    write_json(out / "summary.json", {**s, "carreras": runs, **extra})
    print(f"Panel en {out}/ (con bienestar: {s['con_bienestar']}). Ábrelo con: python -m http.server -d docs 8000")


def cmd_demo(a, root: Path, cfg: dict) -> None:
    from .demo import build_demo
    out = build_demo(root, cfg, SITE_SRC, dt.date.fromisoformat(a.hoy))
    print(f"Demo con datos sintéticos en {out}/ (no toca tus datos reales).")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(prog="mil", description="MIL: 1000 km en un año con tu Garmin")
    ap.add_argument("--raiz", default=".", help="raíz del repositorio (por defecto, el directorio actual)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("plan", help="genera plan/plan.json, .csv y .ics")
    p.add_argument("--forzar", action="store_true")
    p.set_defaults(fn=cmd_plan)
    sub.add_parser("zonas", help="muestra zonas de FC y ritmos actuales").set_defaults(fn=cmd_zonas)
    sub.add_parser("garmin-login", help="primer inicio de sesión con Garmin (una vez)").set_defaults(fn=cmd_garmin_login)
    p = sub.add_parser("sync", help="descarga carreras y métricas de Garmin o de intervals.icu")
    p.add_argument("--fuente", choices=["garmin", "intervals"], default=os.environ.get("MIL_FUENTE", "garmin"),
                   help="garmin: librería no oficial, solo desde tu ordenador. intervals: API de intervals.icu, sirve en GitHub Actions")
    p.add_argument("--dias", type=int, default=14, help="días hacia atrás (usa 60 o más la primera vez)")
    p.add_argument("--probe", action="store_true", help="guarda las respuestas crudas (sin GPS) en data/_probe/")
    p.add_argument("--sin-zonas", action="store_true", help="no pide el tiempo en zonas de FC (menos llamadas)")
    p.add_argument("--privado", action="store_true")
    p.set_defaults(fn=cmd_sync)
    p = sub.add_parser("test", help="registra un test (5K o 30 min) para recalibrar")
    p.add_argument("--tipo", choices=["5k", "30min"], required=True)
    p.add_argument("--tiempo")
    p.add_argument("--fc", type=int)
    p.add_argument("--fecha")
    p.set_defaults(fn=cmd_test)
    p = sub.add_parser("manual", help="añade una carrera hecha sin el reloj")
    p.add_argument("--km", type=float, required=True)
    p.add_argument("--fecha", help="AAAA-MM-DD (por defecto, ayer)")
    p.add_argument("--tiempo", help="duración h:mm:ss o mm:ss (opcional; da el ritmo)")
    p.add_argument("--hora", help="hh:mm de inicio (opcional; evita duplicados si luego la subes a Garmin)")
    p.set_defaults(fn=cmd_manual)
    p = sub.add_parser("escalada", help="apunta días de escalada en el calendario")
    p.add_argument("fechas", nargs="*", help="AAAA-MM-DD, una o varias (por defecto, hoy)")
    p.add_argument("--quitar", action="store_true", help="borra esos días")
    p.set_defaults(fn=cmd_escalada)
    sub.add_parser("detalles", help="descarga de Garmin el detalle de las carreras que aún no lo tengan").set_defaults(fn=cmd_detalles)
    sub.add_parser("replan", help="redistribuye los km que faltan en las semanas que quedan").set_defaults(fn=cmd_replan)
    p = sub.add_parser("resumen", help="calcula data/summary.json y muestra el estado")
    p.add_argument("--privado", action="store_true")
    p.set_defaults(fn=cmd_resumen)
    p = sub.add_parser("build", help="construye el panel estático en docs/")
    p.add_argument("--privado", action="store_true", help="incluye sueño, VFC y FC en reposo (no lo publiques)")
    p.set_defaults(fn=cmd_build)
    p = sub.add_parser("demo", help="panel de ejemplo con datos sintéticos en docs-demo/")
    p.add_argument("--hoy", default="2027-06-15")
    p.set_defaults(fn=cmd_demo)

    a = ap.parse_args(argv)
    root = Path(a.raiz).resolve()
    store.ROOT = root
    a.fn(a, root, load_cfg(root))


if __name__ == "__main__":
    main()
