"""Write docs/textbox.json: what the translation page's Visualize button needs to draw a line as the
game's text box would, from the same code the build uses.

    python tools/export_textbox.py

- glyphs: the patch's own English font (builder/entext.render_glyph, from builder/pixelfont.py's
  hand-drawn letters), each as 16 rows of 16 pixel indices and the advance the game draws with.
- wrap: the advance the build wraps with, where it differs (Ⓐ and Ⓧ count as 12 when wrapping).
- limits: the lines a page may hold, per message, from builder/translate.py's rules. They depend on
  the original Japanese layout, so this needs work/lf2 (python build.py makes it) and runs here,
  not in the Pages workflow. The file holds counts only, nothing taken from the game.

Run it again after changing the font or the wrapping rules.
"""
import json
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "builder"))
os.chdir(ROOT)                  # translate reads work/lf2 relative to the repository

import entext       # noqa: E402
import translate    # noqa: E402

HEART = [            # ♥ keeps the game's own glyph (0x100): drawn here by hand, close to it
    "................",
    "................",
    "................",
    "..ff....ff......",
    ".f44f..f44f.....",
    "f4444ff4444f....",
    "f4444444444f....",
    "f4444444444f....",
    ".f44444444f.....",
    "..f444444f......",
    "...f4444f.......",
    "....f44f........",
    ".....ff.........",
    "................",
    "................",
    "................",
]


def main(dest):
    from PIL import ImageFont
    font = ImageFont.load_default(size=13)
    glyphs = {}
    for ch in list(entext.CHARMAP) + [entext.A_BUTTON, entext.X_BUTTON]:
        px, adv = entext.render_glyph(ch, font)
        glyphs[ch] = {"a": int(adv), "p": ["".join("%x" % v for v in row) for row in px]}
    glyphs["♥"] = {"a": 12, "p": HEART}
    wrap = {entext.A_BUTTON: entext.DEFAULT_ADVANCE, entext.X_BUTTON: entext.DEFAULT_ADVANCE, "♥": entext.DEFAULT_ADVANCE}

    limits = {}
    for fid in translate.BANKS:
        _, rows = translate.load_bank(fid)
        limits[fid] = [translate.LINES.get((fid, k), translate.line_limit(fid, r)) for k, r in enumerate(rows)]
    data = {
        "maxW": translate.MAX_W, "cardBank": translate.CARD_BANK, "cardW": translate.CARD_W, "cardLines": 6,
        "dialogue": list(translate.DIALOGUE), "space": 4, "lineH": 16, "defaultAdvance": entext.DEFAULT_ADVANCE,
        "glyphs": glyphs, "wrap": wrap, "limits": limits,
    }
    with open(dest, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    print("wrote", dest, os.path.getsize(dest), "bytes,", len(glyphs), "glyphs")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join("docs", "textbox.json"))
