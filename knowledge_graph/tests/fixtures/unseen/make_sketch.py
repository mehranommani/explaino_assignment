"""Draws the invented process sketch SKETCH-01 (a photographed whiteboard, in effect): uv run python make_sketch.py"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

STEPS = ["1  Truck arrives\nat the gate", "2  Driver scans\nthe slot code at\nthe terminal",
         "3  Coordinator\nassigns a\ndock door", "4  Load / unload\nat the door", "5  Release\nat the gate"]


def main() -> None:
    img = Image.new("RGB", (1500, 640), "#f4f1e8")
    d = ImageDraw.Draw(img)
    title, text, small = (ImageFont.load_default(size=s) for s in (38, 25, 24))
    d.text((40, 30), "Leipzig yard - gate check-in", fill="#202020", font=title)
    for i, step in enumerate(STEPS):
        x = 40 + i * 290
        d.rounded_rectangle((x, 160, x + 250, 330), radius=14, outline="#1f4e79", width=4, fill="#dce9f5")
        d.multiline_text((x + 14, 190), step, fill="#101010", font=text, spacing=8)
        if i < len(STEPS) - 1:
            d.line((x + 252, 245, x + 288, 245), fill="#1f4e79", width=5)
            d.polygon([(x + 288, 245), (x + 274, 235), (x + 274, 255)], fill="#1f4e79")
    d.text((40, 400), "Check-in at the terminal: at the latest 30 min before the slot", fill="#8a1c1c", font=small)
    d.text((40, 440), "Check-in closes 15 min after the slot starts - later = late arrival, wait for the next gap", fill="#8a1c1c", font=small)
    d.text((40, 500), "Door 2 is only for pharma goods (2-8 C). All other goods use door 1.", fill="#404040", font=small)
    d.text((40, 540), "Yard Coordinator: Marta W.", fill="#404040", font=small)
    img.save(Path(__file__).with_name("SKETCH-01_leipzig_gate_sketch.png"))


if __name__ == "__main__":
    main()
