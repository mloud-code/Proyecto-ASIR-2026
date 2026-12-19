import glob
import os
import fitz
from PIL import Image, ImageDraw, ImageFilter, ImageFont

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(BASE_DIR)
REPORTS_DIR = os.path.join(PROJECT_DIR, "reports")
OUT_PATH = os.path.join(PROJECT_DIR, "docs_img", "Muestra_Informes_Auditoría_Diagnóstico.jpg")

pdf1 = sorted(glob.glob(os.path.join(REPORTS_DIR, "CastInnova_Reporte_1_*.pdf")))[-1]
pdf3 = sorted(glob.glob(os.path.join(REPORTS_DIR, "CastInnova_Reporte_3_*.pdf")))[-1]

def render_page(pdf_path, dpi=220):
    doc = fitz.open(pdf_path)
    pix = doc[0].get_pixmap(dpi=dpi, alpha=False)
    doc.close()
    return Image.frombytes("RGB", [pix.width, pix.height], pix.samples)

img1 = render_page(pdf1)
img3 = render_page(pdf3)

w, h = img1.size
img3 = img3.resize((w, h), Image.Resampling.LANCZOS)

pad_x, pad_top, pad_bottom, gap = 90, 220, 80, 90
canvas_w = pad_x * 2 + w * 2 + gap
canvas_h = pad_top + h + pad_bottom
canvas = Image.new("RGB", (canvas_w, canvas_h), (244, 246, 249))

def paste_with_shadow(base, card, pos):
    shadow = Image.new("RGBA", (card.width + 40, card.height + 40), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow)
    sdraw.rectangle([20, 24, card.width + 20, card.height + 24], fill=(15, 23, 42, 45))
    shadow = shadow.filter(ImageFilter.GaussianBlur(14))
    base.paste(shadow, (pos[0] - 20, pos[1] - 20), shadow)
    bordered = Image.new("RGB", (card.width + 4, card.height + 4), (203, 213, 225))
    bordered.paste(card, (2, 2))
    base.paste(bordered, (pos[0] - 2, pos[1] - 2))

paste_with_shadow(canvas, img1, (pad_x, pad_top))
paste_with_shadow(canvas, img3, (pad_x + w + gap, pad_top))

draw = ImageDraw.Draw(canvas)
try:
    font_title = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", 62)
    font_sub = ImageFont.truetype(r"C:\Windows\Fonts\segoeui.ttf", 38)
except OSError:
    font_title = ImageFont.load_default()
    font_sub = ImageFont.load_default()

title = "Muestra de Informes de Auditoría y Diagnóstico — CastInnova Informática"
subtitle = "Reportes reales generados para el Nodo 1 (Dron Agrícola) y el Nodo 3 (Portátil Corporativo)"

tw = draw.textbbox((0, 0), title, font=font_title)[2]
sw = draw.textbbox((0, 0), subtitle, font=font_sub)[2]
draw.text(((canvas_w - tw) // 2, 50), title, fill=(15, 23, 42), font=font_title)
draw.text(((canvas_w - sw) // 2, 132), subtitle, fill=(71, 85, 105), font=font_sub)

os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
canvas.save(OUT_PATH, "JPEG", quality=95, subsampling=0)
print("OK ->", OUT_PATH)
