"""Private A4 certificates for the Tedim word plan. All decoration is drawn in PDF points."""
from datetime import datetime, timezone
from io import BytesIO
from math import cos, pi, sin
from pathlib import Path
import re
import threading

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

W, H = landscape(A4)
CX = W / 2
INK, PINE, WINE = "#153e35", "#174c3d", "#852236"
GOLD, OCHRE, LIGHT = "#b58a43", "#896025", "#dbc18c"
PAPER, BODY = "#fffdf7", "#273f38"
FONTS = Path("/usr/share/fonts/truetype/noto")
DISPLAY = FONTS / "NotoSerifDisplay-Regular.ttf"
MYANMAR = FONTS / "NotoSerifMyanmar-Bold.ttf"
LOCK = threading.Lock()


def face(path, fallback):
    if not path.is_file():
        return fallback
    if path.stem not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(path.stem, str(path)))
    return path.stem


def text(c, label, x, y, font, size, color=INK, spacing=0):
    width = pdfmetrics.stringWidth(label, font, size) + spacing * (len(label) - 1)
    c.saveState()
    c.setFillColor(HexColor(color))
    run = c.beginText(x - width / 2, y)
    run.setFont(font, size)
    run.setCharSpace(spacing)
    run.textOut(label)
    c.drawText(run)
    c.restoreState()


def stroke(c, color, thickness):
    c.setStrokeColor(HexColor(color))
    c.setLineWidth(thickness)


def box(c, x, y, w, h, color):
    c.setFillColor(HexColor(color))
    c.rect(x, y, w, h, stroke=0, fill=1)


def polygon(c, points, color):
    p = c.beginPath()
    p.moveTo(*points[0])
    for xy in points[1:]:
        p.lineTo(*xy)
    p.close()
    c.setFillColor(HexColor(color))
    c.drawPath(p, fill=1, stroke=0)


def mafala(c):
    """One woven repeat. Preserve the paired red fields, green edges and five saffron threads."""
    width, repeat = 60, H / 3
    c.beginForm("TedimMafala", 0, 0, width, repeat)
    box(c, 0, 0, width, repeat, "#fffdf1")
    for side in (1, -1):
        c.saveState()
        c.translate(0 if side == 1 else width, 0)
        c.scale(side, 1)
        for x, w, ink in [(0,12.5,"#118151"), (0,1.1,"#0b6443"), (11.7,.8,"#0c673e"),
                          (12.5,1.5,"#ffcc32"), (14,10,"#cc1930"), (14,.8,"#a61024"),
                          (23.3,.7,"#ab1327"), (24,1,"#ffca2a"), (25.9,.9,"#17824b")]:
            box(c, x, 0, w, repeat, ink)
        # Fine warp and weft lines keep the two solid fields legible at print size.
        for x, n, ink, shade in [(1.6, 11, "#389265", "#10774a"), (15.2, 9, "#dc3446", "#bb172c")]:
            for i in range(n):
                box(c, x+i*.92, 0, .23, repeat, ink)
            for i in range(70):
                box(c, x-.5, (i+.5)*repeat/70, n*.92, .24, shade)
        c.restoreState()
    # The yellow and red cross threads pick up different tones over each field.
    for y in (.185*repeat, .815*repeat):
        for i in range(-4, 5):
            line = y + 1.65*i - .81
            for x, w, light, dark in [(0,60,"#ffc934","#cf381d"), (0,12.5,"#bfc546","#83442b"),
                                      (47.5,12.5,"#bfc546","#83442b"), (14,10,"#ff9019","#a81122"),
                                      (36,10,"#ff9019","#a81122"), (25,10,"#fff0a4","#e56763")]:
                box(c, x, line, w, 1.67, dark if i%2 else light)
    for pos, ink in [(.31, "#cb172d"), (.50, "#108451"), (.69, "#cb172d")]:
        for i in range(-2, 3):
            y = repeat*pos + i*3.65
            polygon(c, [(26.5,y+2.4),(30,y-.6),(33.5,y+2.4),
                        (33.5,y+.2),(30,y-2.8),(26.5,y+.2)], ink)
    c.endForm()
    for x, direction in [(0, 1), (W, -1)]:
        c.saveState()
        c.translate(x, 0)
        c.scale(direction, 1)
        for _ in range(3):
            c.doForm("TedimMafala")
            c.translate(0, repeat)
        c.restoreState()


def frame(c):
    # Two fine keylines interlock at the corners. The lower curves echo a sound wave.
    x, y = 75, 19
    stroke(c, GOLD, .8)
    c.rect(x, y, W-2*x, H-2*y)
    stroke(c, LIGHT, .4)
    c.rect(x+4, y+4, W-2*x-8, H-2*y-8)
    for dx, dy in [(1,1), (-1,1), (1,-1), (-1,-1)]:
        c.saveState()
        c.translate(x if dx==1 else W-x, y if dy==1 else H-y)
        c.scale(dx, dy)
        stroke(c, GOLD, 1.05)
        c.lines([(0,44,0,0), (0,0,44,0), (0,15,15,15), (15,15,15,0),
                 (4,23,10,23), (10,23,23,10), (23,10,23,4)])
        polygon(c, [(5,9.5),(9.5,14),(14,9.5),(9.5,5)], GOLD)
        c.restoreState()
    for d in (-1, 1):
        c.saveState()
        c.translate(CX, 0)
        c.scale(d, 1)
        for i in range(24):
            f = i/23
            stroke(c, "#d8c196" if i%3==0 else "#e3d2ae", .29)
            c.bezier(0,39+f*16, 75,39+f*16, 98,66-f*27, 170,50-f*9)
            c.bezier(170,50-f*9, 242,34+f*9, 285,15+f*40, CX-x-4,46+f*54)
        c.restoreState()


def wave(c, x, y, color, scale=1):
    c.saveState()
    c.translate(x, y)
    c.scale(scale, scale)
    c.setLineCap(1)
    stroke(c, color, 2.6)
    for i, h in enumerate([4, 10, 18, 9, 14, 6]):
        c.line(-11.25+i*4.5, -h/2, -11.25+i*4.5, h/2)
    c.setFillColor(HexColor("#e7b34e"))
    c.circle(10.8, 9, 2.75, fill=1, stroke=0)
    c.restoreState()


def seal(c, sans):
    c.saveState()
    c.translate(CX, 112)
    # A continuous, lobed rosette frames a circular inscription.
    for r, ink in [(51.8, PAPER), (47.8, "#f2ddaa"), (44, PINE), (30.4, PAPER), (28.4, PINE)]:
        c.setFillColor(HexColor(ink))
        c.circle(0, 0, r, stroke=0, fill=1)
    for phase in [0, pi]:
        p = c.beginPath()
        for i in range(721):
            a = i*pi/360
            r = 47.8 + 3.7*cos(36*a+phase)
            (p.lineTo if i else p.moveTo)(r*cos(a), r*sin(a))
        stroke(c, GOLD, .76)
        c.drawPath(p)
    for r, weight, color in [(49,.45,GOLD),(45.6,1.2,OCHRE),(42.3,.6,LIGHT),(30.1,1,GOLD)]:
        stroke(c, color, weight)
        c.circle(0, 0, r)
    for label, side in [("ZOMI OPEN SPEECH", 1), ("VOICE VOLUNTEER", -1)]:
        for idx, ch in enumerate(label):
            c.saveState()
            c.rotate(side * (len(label)/2-idx-.5)*9)
            text(c, ch, 0, side*36.2-2.1, sans, 6.4, PAPER)
            c.restoreState()
    for x in [-36, 36]:
        polygon(c, [(x-2.6,0),(x,2.6),(x+2.6,0),(x,-2.6)], "#ffcd72")
    wave(c, 0, 7, PAPER, 1.05)
    stroke(c, "#f8d490", 1)
    c.lines([(-21,-11,-11,-4.5),(-11,-4.5,3,-14),(-3,-10,7,-4),(7,-4,21,-12)])
    stroke(c, LIGHT, .6)
    c.lines([(-13,-15,-7,-11),(-7,-11,3,-18),(4,-15,9,-11),(9,-11,14,-15)])
    c.restoreState()


def draw_name(c, name, display):
    # Reserve enough space for Burmese combining marks and long volunteer names.
    parts = re.split(r"([\u1000-\u109f\uaa60-\uaa7f\ua9e0-\ua9ff]+)", name)
    if len(parts) == 1:
        def width(s):
            return pdfmetrics.stringWidth(s, display, 1)

        size = min(47, 588 / max(1, width(name)))
        # Split unusually long names at a space, only if two lines improve legibility.
        if size < 23 and " " in name:
            splits = [(name[:i], name[i+1:]) for i, ch in enumerate(name) if ch == " "]
            first, last = min(splits, key=lambda pair: max(map(width, pair)))
            two_lines = min(28, 588/max(width(first), width(last), 1))
            if two_lines > size*1.15:
                text(c, first, CX, 313, display, two_lines, WINE)
                text(c, last, CX, 281, display, two_lines, WINE)
                return
        text(c, name, CX, 305 - size*.30, display, size, WINE)
        return
    # Odd runs use the Myanmar face. Shape its clusters with HarfBuzz via RAQM.
    fonts = [ImageFont.truetype(str(p), 155, layout_engine=ImageFont.Layout.RAQM) for p in (DISPLAY, MYANMAR)]
    pieces = [(part, fonts[i % 2]) for i, part in enumerate(parts) if part]
    width = int(sum(font.getlength(part) for part, font in pieces)) + 320
    img = Image.new("RGBA", (width, 620))
    draw = ImageDraw.Draw(img)
    x = 160
    for part, font in pieces:
        draw.text((x, 370), part, font=font, fill=WINE, anchor="ls")
        x += font.getlength(part)
    img = img.crop(img.getbbox())
    scale = min(.30, 588/img.width, 58/img.height)
    w, h = img.width*scale, img.height*scale
    c.drawImage(ImageReader(img), CX-w/2, 305-h/2, w, h, mask="auto")


def _draw(award):
    display = face(DISPLAY, "Times-Roman")
    serif = face(FONTS/"NotoSerif-Regular.ttf", "Times-Roman")
    italic = face(FONTS/"NotoSerif-Italic.ttf", "Times-Italic")
    sans = face(FONTS/"NotoSans-Bold.ttf", "Helvetica-Bold")
    out = BytesIO()
    c = Canvas(out, pagesize=(W, H), invariant=1, pageCompression=1)
    issued = datetime.fromtimestamp(award["issued"], timezone.utc)
    c.setDateFormatter(lambda *_: issued.strftime("D:%Y%m%d%H%M%SZ"))
    c.setCreator("Zomi Open Speech")
    c.setTitle("Zomi Open Speech | Certificate of Completion")
    c.setAuthor("Zomi Open Speech")
    box(c, 0, 0, W, H, PAPER)
    mafala(c)
    frame(c)

    # Wordmark and title.
    wave(c, CX-83, 525, PINE, 1.1)
    text(c, "ZOMI OPEN SPEECH", CX+20, 521, sans, 12, PINE, 2.4)
    text(c, "CERTIFICATE", CX, 445, display, 57, INK, 3.4)
    text(c, "OF COMPLETION", CX, 414, sans, 14, OCHRE, 4.2)
    stroke(c, GOLD, .65)
    for d in (-1, 1):
        c.line(CX+d*115,419,CX+d*220,419)
        for i in range(3):
            x = CX+d*(124+i*5.1)
            polygon(c, [(x,422.5),(x-d*3.5,419),(x,415.5),(x+d*2.2,415.5),
                        (x-d*1.3,419),(x+d*2.2,422.5)], GOLD)

    text(c, "Presented to", CX, 361, italic, 15, BODY)
    draw_name(c, award["name"], display)
    stroke(c, LIGHT, .75)
    for d in [-1, 1]:
        c.line(CX+d*10,261,CX+d*194,261)
    polygon(c, [(CX-6,261),(CX,264.6),(CX+6,261),(CX,257.4)], GOLD)
    count = award["words"]
    citation = (f"For recording all {count:,} sentences in the Tedim (Zomi) word plan."
                if count > 1 else "For completing the Tedim (Zomi) word plan with one recording.")
    text(c, citation, CX, 224, serif, 15, BODY)
    text(c, "Your voice helps future generations learn and speak Tedim.", CX, 198, italic, 13, PINE)

    seal(c, sans)
    for x, label, value in [(CX-180, "ISSUE DATE", issued.strftime("%d %B %Y")),
                             (CX+180, "CERTIFICATE ID", award["serial"])]:
        text(c, label, x, 126, sans, 8.5, OCHRE, 1.7)
        text(c, value, x, 101, serif, 13)
        stroke(c, GOLD, .55)
        c.line(x-80, 91, x+80, 91)
    c.showPage()
    c.save()
    return out.getvalue()


def render(award):
    # Registered PDF fonts are shared across requests.
    with LOCK:
        return _draw(award)
