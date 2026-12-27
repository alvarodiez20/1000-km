"""Genera site/ejercicios/ a partir del paquete npm @bryllim/workout-guide (dibujos CC BY-SA 4.0).

Uso: npm pack @bryllim/workout-guide && tar xzf bryllim-workout-guide-*.tgz
     python scripts/importar_dibujos.py package      (necesita Pillow)

Recorta cada ejercicio a la zona que ocupan sus tres dibujos, lo reduce y lo guarda en WebP.
"""

from __future__ import annotations

import json
import pathlib
import sys

from PIL import Image

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "src"))
from mil.fuerza import DIBUJOS  # noqa: E402

LADO = 440
OUT = pathlib.Path(__file__).resolve().parents[1] / "site" / "ejercicios"


def main(package: pathlib.Path) -> None:
    OUT.mkdir(exist_ok=True)
    manifest = json.loads((package / "manifest.json").read_text(encoding="utf-8"))
    items = manifest if isinstance(manifest, list) else manifest["exercises"]
    by_slug = {x["slug"]: x for x in items}
    credits = []
    for slug, order in sorted(set(DIBUJOS.values())):
        frames = [Image.open(package / "assets" / slug / f"frame-{n}.png").convert("RGBA") for n in order]
        boxes = [f.getchannel("A").point(lambda a: 255 if a > 20 else 0).getbbox() for f in frames]
        x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
        x1, y1 = max(b[2] for b in boxes), max(b[3] for b in boxes)
        for i, f in enumerate(frames):
            crop = f.crop((max(x0 - 8, 0), max(y0 - 8, 0), min(x1 + 8, f.width), min(y1 + 8, f.height)))
            crop.thumbnail((LADO, LADO))
            crop.save(OUT / f"{slug}-{i}.webp", "WEBP", quality=80, method=6)
        sources = sorted({fr["attribution"].get("source", {}).get("url", "") for fr in by_slug[slug]["frames"]} - {""})
        credits.append(f"- {slug}" + (f" (a partir de {', '.join(sources)})" if sources else ""))
    (OUT / "LICENSE.txt").write_text(
        "Ilustraciones de ejercicios: Workout Guide, de Bryl Lim (https://bryllim.com), con arte adaptado de\n"
        "Everkinetic (https://github.com/everkinetic/data).\n"
        "Licencia: Creative Commons Atribución-CompartirIgual 4.0, https://creativecommons.org/licenses/by-sa/4.0/\n"
        "Cambios: recortadas, reducidas y convertidas a WebP. Estas copias se comparten con la misma licencia.\n\n"
        + "\n".join(credits) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]))
