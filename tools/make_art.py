"""The picture behind the Sounds mode tile and Track Edit icon: our matte platinum, the faded peach display, a wave."""
import os
import sys

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_skin as s  # noqa: E402

im = s.panel().crop((100, 190, 100 + 540, 190 + 220))
canvas = Image.new("RGBA", (540, 220))
canvas.alpha_composite(im)
s.display(canvas, (40, 24, 500, 196), 10, 18)
wave = s.wave_strip(440, 130)
canvas.alpha_composite(wave.crop((0, 130 * 0, 440, 130)), (50, 45))
canvas.convert("RGB").save(os.path.join(s.PROJ, "build", "tile_art.png"))
