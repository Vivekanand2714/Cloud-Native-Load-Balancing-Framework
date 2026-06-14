from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


WIDTH = 1900
HEIGHT = 2600
BG = "#f7f8fc"
BOX = "#ffffff"
BOX_ALT = "#eaf3ff"
DECISION = "#fff5d6"
END = "#e8f8ea"
TEXT = "#1f2937"
LINE = "#355070"
ACCENT = "#3a86ff"


def load_font(size: int, bold: bool = False) -> ImageFont.ImageFont:
    candidates = [
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/calibrib.ttf" if bold else "C:/Windows/Fonts/calibri.ttf",
        "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
    ]
    for candidate in candidates:
        path = Path(candidate)
        if path.exists():
            return ImageFont.truetype(str(path), size=size)
    return ImageFont.load_default()


TITLE_FONT = load_font(42, bold=True)
SUBTITLE_FONT = load_font(22)
TEXT_FONT = load_font(20)
SMALL_FONT = load_font(18)


def rounded_box(draw: ImageDraw.ImageDraw, xy, fill, outline=LINE, radius=22, width=3):
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)


def centered_text(draw: ImageDraw.ImageDraw, box, text: str, font, fill=TEXT, spacing=6):
    left, top, right, bottom = box
    bbox = draw.multiline_textbbox((0, 0), text, font=font, spacing=spacing, align="center")
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]
    x = left + ((right - left) - text_w) / 2
    y = top + ((bottom - top) - text_h) / 2
    draw.multiline_text((x, y), text, font=font, fill=fill, spacing=spacing, align="center")


def arrow(draw: ImageDraw.ImageDraw, start, end, label: str | None = None, label_offset=(0, 0)):
    draw.line([start, end], fill=LINE, width=4)
    ex, ey = end
    sx, sy = start
    if abs(ex - sx) > abs(ey - sy):
        direction = 1 if ex > sx else -1
        points = [(ex, ey), (ex - 14 * direction, ey - 8), (ex - 14 * direction, ey + 8)]
    else:
        direction = 1 if ey > sy else -1
        points = [(ex, ey), (ex - 8, ey - 14 * direction), (ex + 8, ey - 14 * direction)]
    draw.polygon(points, fill=LINE)
    if label:
        lx = (sx + ex) / 2 + label_offset[0]
        ly = (sy + ey) / 2 + label_offset[1]
        tb = draw.textbbox((0, 0), label, font=SMALL_FONT)
        pad = 8
        rect = (lx + tb[0] - pad, ly + tb[1] - pad, lx + tb[2] + pad, ly + tb[3] + pad)
        draw.rounded_rectangle(rect, radius=10, fill=BG)
        draw.text((lx, ly), label, font=SMALL_FONT, fill=ACCENT)


def diamond_points(cx, cy, w, h):
    return [(cx, cy - h // 2), (cx + w // 2, cy), (cx, cy + h // 2), (cx - w // 2, cy)]


def draw_diamond(draw: ImageDraw.ImageDraw, cx, cy, w, h, text):
    pts = diamond_points(cx, cy, w, h)
    draw.polygon(pts, fill=DECISION, outline=LINE)
    centered_text(draw, (cx - w // 2 + 10, cy - h // 2 + 10, cx + w // 2 - 10, cy + h // 2 - 10), text, SMALL_FONT)


def main():
    image = Image.new("RGB", (WIDTH, HEIGHT), BG)
    draw = ImageDraw.Draw(image)

    draw.text((70, 40), "STAMP-VM Storage Load Balancing Flowchart", font=TITLE_FONT, fill=TEXT)
    draw.text(
        (70, 100),
        "Novel VM-aware balancing using VM, CPU, memory, time, power, and storage signals",
        font=SUBTITLE_FONT,
        fill="#526277",
    )

    boxes = {
        "start": (740, 150, 1160, 230),
        "init": (520, 280, 1380, 390),
        "read": (520, 450, 1380, 560),
        "avail": (660, 640, 1240, 800),
        "metrics": (470, 870, 1430, 1060),
        "select": (520, 1125, 1380, 1235),
        "positive": (660, 1310, 1240, 1470),
        "place": (520, 1540, 1380, 1650),
        "update": (520, 1715, 1380, 1825),
        "more": (660, 1900, 1240, 2060),
        "overload": (470, 2135, 1430, 2245),
        "any_over": (660, 2310, 1240, 2470),
        "end": (740, 2510, 1160, 2585),
    }

    rounded_box(draw, boxes["start"], END, radius=35)
    centered_text(draw, boxes["start"], "Start", TITLE_FONT)

    rounded_box(draw, boxes["init"], BOX_ALT)
    centered_text(draw, boxes["init"], "Initialize VM storage nodes\nVM, CPU, Memory, Power, Storage, Latency, Bandwidth", TEXT_FONT)

    rounded_box(draw, boxes["read"], BOX)
    centered_text(draw, boxes["read"], "Read incoming storage request\nsize, CPU demand, memory demand,\nI/O intensity, deadline, TTL", TEXT_FONT)

    draw_diamond(draw, 950, 720, 580, 160, "Any node available\nwith free VM slot\nand enough storage?")

    rounded_box(draw, boxes["metrics"], BOX_ALT)
    centered_text(
        draw,
        boxes["metrics"],
        "For each candidate node:\nproject VM ratio, CPU, Memory, Power, Storage\nestimate service time\ncompute Temporal, Energy, Headroom, Stability scores",
        TEXT_FONT,
    )

    rounded_box(draw, boxes["select"], BOX)
    centered_text(draw, boxes["select"], "Compute final STAMP-VM score\nand select the best node", TEXT_FONT)

    draw_diamond(draw, 950, 1390, 580, 160, "Best score > 0 ?")

    rounded_box(draw, boxes["place"], BOX_ALT)
    centered_text(draw, boxes["place"], "Place object on selected node", TEXT_FONT)

    rounded_box(draw, boxes["update"], BOX)
    centered_text(draw, boxes["update"], "Update VM count, CPU, Memory,\nPower, Storage, and placement history", TEXT_FONT)

    draw_diamond(draw, 950, 1980, 580, 160, "More requests?")

    rounded_box(draw, boxes["overload"], BOX_ALT)
    centered_text(draw, boxes["overload"], "Identify overloaded nodes\nusing composite pressure threshold", TEXT_FONT)

    draw_diamond(draw, 950, 2390, 580, 160, "Any overloaded nodes?")

    rounded_box(draw, boxes["end"], END, radius=35)
    centered_text(draw, boxes["end"], "End", SUBTITLE_FONT)

    reject_box = (90, 660, 360, 760)
    rounded_box(draw, reject_box, "#ffe5e5")
    centered_text(draw, reject_box, "Reject\nrequest", TEXT_FONT)

    rebalance_box = (80, 2250, 400, 2510)
    rounded_box(draw, rebalance_box, BOX)
    centered_text(
        draw,
        rebalance_box,
        "Rank stored objects\nby migration priority\n\nEvaluate target nodes\n\nIf migration gain > cost:\nmigrate and update states",
        SMALL_FONT,
    )

    arrow(draw, (950, 230), (950, 280))
    arrow(draw, (950, 390), (950, 450))
    arrow(draw, (950, 560), (950, 640))
    arrow(draw, (950, 800), (950, 870), "Yes", (24, -26))
    arrow(draw, (950, 1060), (950, 1125))
    arrow(draw, (950, 1235), (950, 1310))
    arrow(draw, (950, 1470), (950, 1540), "Yes", (24, -26))
    arrow(draw, (950, 1650), (950, 1715))
    arrow(draw, (950, 1825), (950, 1900))
    arrow(draw, (950, 2060), (950, 2135), "No", (24, -26))
    arrow(draw, (950, 2245), (950, 2310))
    arrow(draw, (950, 2470), (950, 2510), "No", (24, -26))

    arrow(draw, (660, 720), (360, 720), "No", (-10, -26))
    arrow(draw, (660, 1390), (360, 1390), "No", (-10, -26))
    arrow(draw, (360, 720), (360, 1390))
    arrow(draw, (360, 1390), (360, 760))

    arrow(draw, (660, 1980), (250, 1980), "Yes", (-10, -26))
    arrow(draw, (250, 1980), (250, 505))
    arrow(draw, (250, 505), (520, 505))

    arrow(draw, (660, 2390), (400, 2390), "Yes", (-10, -26))
    arrow(draw, (400, 2390), (400, 2380))

    draw.text((80, 2575), "Generated locally from the STAMP-VM algorithm flow.", font=SMALL_FONT, fill="#607089")

    output = Path(__file__).with_name("stamp_vm_flowchart.png")
    image.save(output)
    print(output)


if __name__ == "__main__":
    main()
