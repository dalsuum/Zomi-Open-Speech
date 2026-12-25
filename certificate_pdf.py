"""A single landscape A4 certificate. No remote resources or volunteer IDs."""
from datetime import datetime, timezone
from io import BytesIO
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
INK, JADE, BRASS = "#113f39", "#166456", "#ad7132"
PAPER, PALE, RUST = "#fffcf3", "#f8e8c3", "#b0543b"
FONTS = Path("/usr/share/fonts/truetype/noto")
SERIF = FONTS / "NotoSerif-Regular.ttf"
MYANMAR = FONTS / "NotoSerifMyanmar-Bold.ttf"
LOCK = threading.Lock()


def draw_name(c, name):
    parts = re.split(r"([\u1000-\u109f\uaa60-\uaa7f\ua9e0-\ua9ff]+)", name)
    if len(parts) == 1:
        font = "AwardSerif" if SERIF.is_file() else "Times-Bold"
        size = min(41, 631 / max(1, pdfmetrics.stringWidth(name, font, 1)))
        c.setFillColor(HexColor(JADE))
        c.setFont(font, size)
        c.drawCentredString(CX, 304 - size * .32, name)
        return
    # Odd runs use the Myanmar face. Shape its clusters with HarfBuzz via RAQM.
    fonts = [ImageFont.truetype(str(p), 135, layout_engine=ImageFont.Layout.RAQM) for p in (SERIF, MYANMAR)]
    pieces = [(part, fonts[i % 2]) for i, part in enumerate(parts) if part]
    width = int(sum(font.getlength(part) for part, font in pieces)) + 300
    img = Image.new("RGBA", (width, 580))
    draw = ImageDraw.Draw(img)
    x = 150
    for part, font in pieces:
        draw.text((x, 330), part, font=font, fill=JADE, anchor="ls")
        x += font.getlength(part)
    img = img.crop(img.getbbox())
    scale = min(.31, 632/img.width, 63/img.height)
    w, h = img.width*scale, img.height*scale
    c.drawImage(ImageReader(img), CX-w/2, 305-h/2, w, h, mask="auto")


def _draw(award):
    if SERIF.is_file() and "AwardSerif" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("AwardSerif", str(SERIF)))
    out = BytesIO()
    c = Canvas(out, pagesize=(W, H), invariant=1, pageCompression=1)
    issued = datetime.fromtimestamp(award["issued"], timezone.utc)
    c.setDateFormatter(lambda *_: issued.strftime("D:%Y%m%d%H%M%SZ"))
    c.setCreator("Zomi Open Speech")
    c.setTitle("Zomi Open Speech | Certificate of Completion")
    c.setAuthor("Zomi Open Speech")

    def text(s, x, y, size, font="Helvetica", color=INK):
        c.setFillColor(HexColor(color))
        if font == "Times-Roman" and SERIF.is_file():
            font = "AwardSerif"
        c.setFont(font, size)
        c.drawCentredString(x, y, s)

    def line(x1, x2, y, color=BRASS, weight=.75):
        c.setStrokeColor(HexColor(color))
        c.setLineWidth(weight)
        c.line(x1, y, x2, y)

    def diamond(x, y, r, color):
        c.setFillColor(HexColor(color))
        p = c.beginPath()
        p.moveTo(x, y+r)
        for pt in ((x+r,y), (x,y-r), (x-r,y)):
            p.lineTo(*pt)
        p.close()
        c.drawPath(p, fill=1, stroke=0)

    c.setFillColor(HexColor(PAPER))
    c.rect(0,0,W,H,fill=1,stroke=0)
    # The border echoes a woven band, with alternating nested diamonds.
    for x in [0, W-25]:
        for offset, width, color in [(0,25,INK),(2,1,BRASS),(22,1,BRASS),(5,15,"#21564b")]:
            c.setFillColor(HexColor(color))
            c.rect(x+offset,0,width,H,fill=1,stroke=0)
        for i in range(-15,16):
            y = H/2 + 20*i
            diamond(x+12.5,y,8,PALE if i%2 else "#dea157")
            diamond(x+12.5,y,5,RUST if i%2 else INK)
            diamond(x+12.5,y,2,PALE)
    for y in [27,H-27]:
        line(46,CX-16,y)
        line(CX+16,W-46,y)
        for dx in [-10,0,10]:
            diamond(CX+dx,y,5 if not dx else 2.2,BRASS)
    for x in [46,W-46]:
        for y in [27,H-27]:
            diamond(x,y,3.5,BRASS)

    # The project's rounded waveform mark, drawn in vector paths.
    c.setFillColor(HexColor(INK))
    c.roundRect(CX-17,495,34,34,10,stroke=0,fill=1)
    c.setLineCap(1)
    c.setStrokeColor(HexColor(PAPER))
    c.setLineWidth(2.4)
    for i,h in enumerate([4,10,16,8,13,5]):
        x=CX-10+i*4
        c.line(x,510-h/2,x,510+h/2)
    c.setFillColor(HexColor("#f5af54"))
    c.circle(CX+8,521,3,stroke=0,fill=1)
    text("Z O M I   O P E N   S P E E C H",CX,473,11,"Helvetica-Bold")
    text("Certificate of Completion",CX,403,48,"Times-Roman")
    text("P R E S E N T E D   T O",CX,362,9,"Helvetica-Bold",BRASS)
    draw_name(c,award["name"])
    line(CX-202,CX+202,260,"#d7ba85")
    count=award["words"]
    phrase = f"all {count:,} sentences" if count!=1 else "the one sentence"
    text(f"For recording {phrase} in the Tedim (Zomi) word plan.",CX,223,15,"Times-Roman")
    text("Your voice helps future generations learn and speak Tedim.",CX,196,14,"Times-Italic","#4e6e60")
    text(issued.strftime("%d %B %Y"),229,118,14,"Times-Roman")
    text(award["serial"],W-229,118,12,"Helvetica-Bold")
    for x,label in [(229,"I S S U E   D A T E"),(W-229,"C E R T I F I C A T E   I D")]:
        line(x-95,x+95,107)
        text(label,x,87,8,"Helvetica-Bold",BRASS)
    # A seal made of small lozenges and a mountain profile.
    c.saveState()
    c.translate(CX,110)
    for i in range(32):
        diamond(0,39,3.5,BRASS)
        c.rotate(11.25)
    for r,color in [(36,INK),(33,PALE),(32,INK)]:
        c.setFillColor(HexColor(color))
        c.circle(0,0,r,stroke=0,fill=1)
    c.setFillColor(HexColor("#eeb56b"))
    c.circle(6,14,4,stroke=0,fill=1)
    c.setStrokeColor(HexColor(PALE))
    c.setLineWidth(1.45)
    for pts in [[(-22,-3),(-9,12),(5,-3)],[(-6,-8),(13,8),(22,-3)]]:
        path=c.beginPath()
        path.moveTo(*pts[0])
        for point in pts[1:]:
            path.lineTo(*point)
        c.drawPath(path)
    text("Z O S",0,-20,9,"Helvetica-Bold",PALE)
    c.restoreState()
    c.showPage()
    c.save()
    return out.getvalue()


def render(award):
    # Registered PDF fonts are shared across requests.
    with LOCK:
        return _draw(award)
