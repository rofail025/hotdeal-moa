"""핫딜통 OG 이미지(1200x630) 생성 스크립트.

카카오톡·페이스북·X·슬랙 등에서 링크를 공유할 때 뜨는 썸네일.
로고(web/public/logo.png) + 사이트 이름 + 한 줄 소개로 구성합니다.

    python3 scripts/make-og-image.py
"""
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import os

W, H = 1200, 630
PUB = os.path.join(os.path.dirname(__file__), "..", "public")
LOGO = os.path.join(PUB, "logo.png")
OUT = os.path.join(PUB, "og-image.png")

FONT = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.otf"
def f(size):
    return ImageFont.truetype(FONT, size)

# ── 배경: 흰색 → 아주 옅은 웜톤 그라데이션 ─────────────────────
img = Image.new("RGB", (W, H), "#ffffff")
top, bot = (255, 255, 255), (255, 246, 239)
px = img.load()
for y in range(H):
    t = y / (H - 1)
    px_row = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
    for x in range(W):
        px[x, y] = px_row

# ── 로고 뒤 은은한 복숭아빛 글로우 ─────────────────────────────
mask = Image.new("L", (W, H), 0)
ImageDraw.Draw(mask).ellipse([40, 90, 520, 570], fill=255)
mask = mask.filter(ImageFilter.GaussianBlur(130)).point(lambda v: int(v * 0.75))
img = Image.composite(Image.new("RGB", (W, H), (255, 214, 186)), img, mask)
img = img.convert("RGB")
draw = ImageDraw.Draw(img, "RGBA")

# ── 로고 ──────────────────────────────────────────────────────
logo_size = 320
logo = Image.open(LOGO).convert("RGBA").resize((logo_size, logo_size), Image.LANCZOS)
LOGO_X = 148
img.paste(logo, (LOGO_X, (H - logo_size) // 2 - 6), logo)

# ── 오른쪽 텍스트 ─────────────────────────────────────────────
X = 520
DISPLAY = f(120)
TAG = f(42)
SMALL = f(25)
BADGE = f(23)

def text(pos, s, font, fill, stroke=0):
    draw.text(pos, s, font=font, fill=fill, stroke_width=stroke, stroke_fill=fill)

# 배지
badge_text = "실시간 핫딜 모음"
bw = draw.textlength(badge_text, font=BADGE)
pad_x, pad_y = 18, 10
by = 118
draw.rounded_rectangle(
    [X, by, X + bw + pad_x * 2, by + 23 + pad_y * 2],
    radius=22,
    fill=(255, 240, 230, 255),
    outline=(255, 200, 170, 255),
    width=2,
)
text((X + pad_x, by + pad_y - 1), badge_text, BADGE, (198, 82, 18))

# 사이트 이름 — 굵게 보이도록 stroke 로 살을 준다
text((X - 4, 176), "핫딜통", DISPLAY, (15, 23, 42), stroke=2)

# 한 줄 소개
text((X, 350), "여기저기 갈 필요 없이", TAG, (51, 65, 85), stroke=1)
text((X, 406), "핫딜을 한 번에!", TAG, (234, 88, 12), stroke=1)

# 출처 목록
text((X, 486), "뽐뿌 · 루리웹 · 클리앙 · 아카라이브 · 개드립", SMALL, (100, 116, 139))
text((X, 522), "어미새 · 맘이베베 · 디시인사이드 · 모요 요금제", SMALL, (100, 116, 139))

# ── 하단 포인트 라인 ─────────────────────────────────────────
draw.rectangle([0, H - 8, W, H], fill=(234, 88, 12))

img.save(OUT, "PNG", optimize=True)
print("saved", OUT, img.size, os.path.getsize(OUT), "bytes")
