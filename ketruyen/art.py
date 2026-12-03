"""Tranh minh họa kiểu "bóng đổ" (silhouette) vẽ hoàn toàn bằng code.
Mỗi cảnh là một ảnh vuông S x S; khi dựng video sẽ cắt khung ngang 16:9 hoặc dọc 9:16 và lia máy chậm (Ken Burns).
Không dùng ảnh ngoài -> không lo bản quyền. Có thể thay bằng ảnh AI/ảnh public domain đặt tên theo motif trong thư mục assets/.
"""
import math
import random
import zlib
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

S = 2400


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def gradient(top, bottom, size=S):
    t = np.linspace(0, 1, size)[:, None, None]
    arr = np.array(top)[None, None, :] * (1 - t) + np.array(bottom)[None, None, :] * t
    arr = np.repeat(arr, size, axis=1)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def glow(img, xy, r, color, strength=0.8):
    layer = Image.new("RGB", img.size, (0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse([xy[0] - r, xy[1] - r, xy[0] + r, xy[1] + r], fill=color)
    layer = layer.filter(ImageFilter.GaussianBlur(r * 0.9))
    a = np.asarray(img).astype(np.float32) + np.asarray(layer).astype(np.float32) * strength
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def ridge(rng, y_base, amp, step, jag=0.5):
    pts = [(-50, S + 50)]
    x = -50
    y = y_base
    while x < S + 100:
        y = y_base + rng.uniform(-amp, amp) * jag + (y - y_base) * 0.5
        pts.append((x, y))
        x += rng.uniform(step * 0.5, step * 1.5)
    pts.append((S + 100, S + 50))
    return pts


def mountains(img, rng, pal, layers=3, top=900, snow=True):
    d = ImageDraw.Draw(img)
    for k in range(layers):
        col = lerp(pal["sky_bottom"], pal["ink"], (k + 1) / (layers + 0.5))
        y = top + k * 260
        pts = [(-50, S + 50)]
        x = -50
        while x < S + 100:
            peak = y - rng.uniform(80, 420) * (1 - k * 0.2)
            pts.append((x, y + rng.uniform(0, 80)))
            x += rng.uniform(150, 350)
            pts.append((x, peak))
            if snow and k == 0:
                d.polygon([(x - 60, peak + 90), (x, peak), (x + 60, peak + 90)], fill=lerp(col, (230, 235, 245), 0.5))
            x += rng.uniform(150, 350)
        pts.append((S + 100, S + 50))
        d.polygon(pts, fill=col)
    return img


def snow_ground(img, y, pal, rng):
    d = ImageDraw.Draw(img)
    base = lerp(pal["accent"], (200, 210, 225), 0.5)
    pts = [(-50, S + 50)] + [(x, y + 40 * math.sin(x / 300) + rng.uniform(-8, 8)) for x in range(-50, S + 100, 60)] + [(S + 100, S + 50)]
    d.polygon(pts, fill=lerp(base, pal["ink"], 0.55))
    return img


def buildings(img, rng, pal, y_ground, count=14, hmin=300, hmax=900, windows=True, col=None):
    d = ImageDraw.Draw(img)
    col = col or pal["ink"]
    x = -40
    while x < S:
        w = rng.uniform(140, 300)
        h = rng.uniform(hmin, hmax)
        d.rectangle([x, y_ground - h, x + w, y_ground], fill=col)
        if rng.random() < 0.5:  # mái nhọn / ống khói
            d.polygon([(x, y_ground - h), (x + w / 2, y_ground - h - 80), (x + w, y_ground - h)], fill=col)
        if rng.random() < 0.3:
            d.rectangle([x + w * 0.7, y_ground - h - 120, x + w * 0.8, y_ground - h], fill=col)
        if windows:
            for wy in np.arange(y_ground - h + 40, y_ground - 60, 70):
                for wx in np.arange(x + 25, x + w - 30, 55):
                    if rng.random() < 0.35:
                        d.rectangle([wx, wy, wx + 22, wy + 32], fill=lerp(pal["accent"], (255, 230, 150), 0.3))
        x += w + rng.uniform(0, 30)
    return img


def figure(d, x, y, h, col, pack=True, lean=0.0):
    hr = h * 0.11
    d.ellipse([x - hr, y - h, x + hr, y - h + 2 * hr], fill=col)
    d.line([(x, y - h + 2 * hr), (x + lean * h, y - h * 0.45)], fill=col, width=int(h * 0.12))
    d.line([(x + lean * h, y - h * 0.45), (x - h * 0.12, y)], fill=col, width=int(h * 0.09))
    d.line([(x + lean * h, y - h * 0.45), (x + h * 0.14, y)], fill=col, width=int(h * 0.09))
    if pack:
        d.rounded_rectangle([x - h * 0.2, y - h * 0.82, x - h * 0.02, y - h * 0.48], radius=h * 0.04, fill=col)
    d.line([(x + h * 0.25, y - h * 0.9), (x + h * 0.3, y)], fill=col, width=max(3, int(h * 0.025)))  # gậy


def tent(d, cx, cy, w, col, cut=False, cutcol=(10, 10, 10)):
    """Lều chữ A nhìn chéo: mặt trước tam giác + mái kéo dài ra sau."""
    h = w * 0.5
    back = (cx + w * 0.45, cy - h * 0.15)
    d.polygon([(cx, cy - h), (back[0], back[1] - h * 0.85), (back[0] + w * 0.05, back[1]), (cx + w * 0.3, cy)], fill=lerp(col, (0, 0, 0), 0.25))
    d.polygon([(cx - w * 0.3, cy), (cx, cy - h), (cx + w * 0.3, cy)], fill=col)
    d.line([(cx, cy - h), (back[0], back[1] - h * 0.85)], fill=lerp(col, (255, 255, 255), 0.25), width=6)
    if cut:
        d.line([(cx + w * 0.12, cy - h * 0.75), (cx + w * 0.22, cy - h * 0.15)], fill=cutcol, width=16)
        d.line([(cx + w * 0.3, cy - h * 0.7), (cx + w * 0.36, cy - h * 0.2)], fill=cutcol, width=12)


def tree(d, x, y, h, col, rng):
    d.rectangle([x - h * 0.03, y - h * 0.5, x + h * 0.03, y], fill=col)
    for k in range(7):
        yy = y - h * 0.25 - k * h * 0.11
        ww = h * (0.32 - k * 0.04)
        d.polygon([(x - ww, yy), (x, yy - h * 0.22), (x + ww, yy)], fill=col)


def moon(img, pal, xy=(1650, 650), r=150):
    img = glow(img, xy, r * 3, lerp(pal["accent"], (255, 255, 255), 0.3), 0.35)
    d = ImageDraw.Draw(img)
    d.ellipse([xy[0] - r, xy[1] - r, xy[0] + r, xy[1] + r], fill=lerp(pal["accent"], (255, 255, 255), 0.6))
    return img


def stars(img, rng, n=250, ymax=1400):
    d = ImageDraw.Draw(img)
    for _ in range(n):
        x, y = rng.uniform(0, S), rng.uniform(0, ymax)
        r = rng.choice([1.5, 2, 3])
        b = int(rng.uniform(120, 255))
        d.ellipse([x - r, y - r, x + r, y + r], fill=(b, b, min(255, b + 20)))
    return img


# ---------------- các cảnh ----------------

def m_harbor_city(img, rng, pal):
    img = glow(img, (800, 900), 500, pal["accent"], 0.35)
    d = ImageDraw.Draw(img)
    buildings(img, rng, pal, 1750, hmin=250, hmax=700, col=lerp(pal["ink"], pal["sky_bottom"], 0.45), windows=False)
    img = img.filter(ImageFilter.GaussianBlur(3))
    buildings(img, rng, pal, 1850, hmin=300, hmax=800)
    d = ImageDraw.Draw(img)
    # đường ray tàu điện trên cao
    d.rectangle([-10, 1560, S + 10, 1600], fill=pal["ink"])
    for x in range(0, S, 220):
        d.rectangle([x, 1600, x + 26, 1900], fill=pal["ink"])
    # mặt nước + cột buồm
    d.rectangle([0, 1900, S, S], fill=lerp(pal["ink"], pal["sky_bottom"], 0.25))
    for x in (300, 1900, 2150):
        d.line([(x, 1900), (x, 1300)], fill=pal["ink"], width=14)
        d.line([(x - 120, 1450), (x + 120, 1450)], fill=pal["ink"], width=8)
    for y in range(1930, S, 40):
        d.line([(rng.uniform(0, S), y), (rng.uniform(0, S), y)], fill=lerp(pal["accent"], pal["ink"], 0.6), width=3)
    return img


def m_tank(img, rng, pal):
    img = glow(img, (1200, 700), 600, pal["accent"], 0.3)
    buildings(img, rng, pal, 1950, hmin=200, hmax=500, col=lerp(pal["ink"], pal["sky_bottom"], 0.4), windows=False)
    d = ImageDraw.Draw(img)
    col = (70, 45, 28)
    d.rectangle([700, 700, 1700, 1950], fill=col)
    d.ellipse([700, 620, 1700, 780], fill=lerp(col, (120, 80, 50), 0.5))
    for y in range(800, 1950, 140):
        d.line([(700, y), (1700, y)], fill=(45, 28, 18), width=6)
        for x in range(730, 1700, 60):
            d.ellipse([x - 6, y - 14, x + 6, y - 2], fill=(110, 75, 45))
    for x in [rng.uniform(760, 1650) for _ in range(14)]:  # vệt rỉ mật
        y0 = rng.uniform(800, 1500)
        d.line([(x, y0), (x + rng.uniform(-5, 5), y0 + rng.uniform(150, 450))], fill=(30, 15, 5), width=int(rng.uniform(8, 18)))
    d.rectangle([0, 1950, S, S], fill=pal["ink"])
    buildings(img, rng, pal, 2050, count=6, hmin=150, hmax=350)
    return img


def m_sun_winter(img, rng, pal):
    img = glow(img, (1200, 800), 420, (255, 230, 170), 0.7)
    d = ImageDraw.Draw(img)
    d.ellipse([1080, 680, 1320, 920], fill=(255, 238, 200))
    buildings(img, rng, pal, 1900, hmin=300, hmax=800)
    d = ImageDraw.Draw(img)
    for x in range(-40, S, 200):  # tuyết trên mái
        d.rectangle([x, 1880, x + 180, 1900], fill=(200, 200, 205))
    d.rectangle([0, 1900, S, S], fill=lerp(pal["ink"], (180, 180, 190), 0.25))
    return img


def m_wave(img, rng, pal):
    img = glow(img, (1700, 500), 600, pal["accent"], 0.25)
    buildings(img, rng, pal, 2050, hmin=250, hmax=750)
    d = ImageDraw.Draw(img)
    brown = (38, 20, 8)
    pts = [(-50, S + 50)]
    for x in range(-50, 1700, 30):  # sóng cao dần từ phải sang trái, đỉnh cong
        h = 1900 - 1350 * (1 - x / 1700) ** 0.6 + 40 * math.sin(x / 70)
        pts.append((x, h))
    pts += [(1750, 1950), (S + 100, 2050), (S + 100, S + 50)]
    d.polygon(pts, fill=brown)
    # ngọn sóng cuộn
    for i in range(80):
        x = rng.uniform(0, 1700)
        h = 1900 - 1350 * (1 - x / 1700) ** 0.6
        d.arc([x - 70, h - 10, x + 70, h + 50], 200, 340, fill=(130, 75, 30), width=7)
    for k in range(40):  # giọt mật bắn
        x, y = rng.uniform(200, 1800), rng.uniform(400, 1500)
        r = rng.uniform(8, 22)
        d.ellipse([x - r, y - r, x + r, y + r], fill=brown)
    for x in (1200, 1800):  # trụ tàu điện bị bẻ cong
        d.line([(x, 2100), (x + 60, 1700), (x + 220, 1500)], fill=pal["ink"], width=26)
    return img


def m_street_flooded(img, rng, pal):
    buildings(img, rng, pal, 1700, hmin=500, hmax=1000)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 1650, S, S], fill=(45, 25, 10))
    for y in range(1680, S, 35):
        d.line([(rng.uniform(0, S), y), (rng.uniform(0, S), y)], fill=(80, 45, 20), width=4)
    for x in (400, 1950):  # cột đèn
        d.line([(x, 1650), (x, 1050)], fill=pal["ink"], width=20)
        d.ellipse([x - 40, 1010, x + 40, 1090], fill=(255, 210, 140))
    d.ellipse([1050, 1700, 1450, 2100], outline=pal["ink"], width=24)  # bánh xe ngựa
    for a in range(0, 360, 30):
        d.line([(1250, 1900), (1250 + 190 * math.cos(math.radians(a)), 1900 + 190 * math.sin(math.radians(a)))], fill=pal["ink"], width=10)
    d.rectangle([0, 1980, S, S], fill=(45, 25, 10))
    img = glow(img, (400, 1050), 180, (255, 200, 120), 0.5)
    img = glow(img, (1950, 1050), 180, (255, 200, 120), 0.5)
    return img


def m_courthouse(img, rng, pal):
    img = glow(img, (1200, 900), 600, pal["accent"], 0.3)
    d = ImageDraw.Draw(img)
    col = pal["ink"]
    d.polygon([(500, 900), (1200, 550), (1900, 900)], fill=col)
    d.rectangle([500, 900, 1900, 980], fill=col)
    for x in range(560, 1900, 170):
        d.rectangle([x, 1000, x + 70, 1700], fill=col)
    for k in range(4):
        d.rectangle([430 - k * 40, 1700 + k * 60, 1970 + k * 40, 1760 + k * 60], fill=col)
    d.rectangle([0, 1940, S, S], fill=col)
    # cán cân công lý
    cx, cy = 1200, 760
    d.line([(cx, cy - 120), (cx, cy + 60)], fill=pal["accent"], width=10)
    d.line([(cx - 150, cy - 90), (cx + 150, cy - 90)], fill=pal["accent"], width=8)
    for sx in (-150, 150):
        d.arc([cx + sx - 60, cy - 60, cx + sx + 60, cy + 20], 0, 180, fill=pal["accent"], width=8)
    return img


def m_mountain_night(img, rng, pal):
    stars(img, rng)
    img = moon(img, pal)
    mountains(img, rng, pal, layers=3, top=1100)
    snow_ground(img, 1950, pal, rng)
    return img


def m_hikers(img, rng, pal):
    stars(img, rng, 120)
    mountains(img, rng, pal, layers=2, top=1000)
    d = ImageDraw.Draw(img)
    snow_ground(img, 1500, pal, rng)
    d = ImageDraw.Draw(img)
    for i in range(9):
        x = 350 + i * 210
        y = 1900 - i * 35 + rng.uniform(-10, 10)
        figure(d, x, y, 300 - i * 8, pal["ink"], lean=0.05)
    figure(d, 150, 2050, 260, lerp(pal["ink"], pal["sky_bottom"], 0.5), lean=-0.05)  # người quay về
    return img


def m_tent(img, rng, pal):
    stars(img, rng)
    img = moon(img, pal, (600, 600), 120)
    mountains(img, rng, pal, layers=2, top=1200)
    snow_ground(img, 1700, pal, rng)
    d = ImageDraw.Draw(img)
    tent(d, 1300, 1820, 700, lerp(pal["ink"], (60, 60, 70), 0.5))
    img = glow(img, (1300, 1700), 220, (255, 170, 90), 0.35)
    return img


def m_tent_cut(img, rng, pal):
    mountains(img, rng, pal, layers=2, top=1000)
    snow_ground(img, 1300, pal, rng)
    d = ImageDraw.Draw(img)
    tent(d, 700, 1500, 650, lerp(pal["ink"], (80, 80, 90), 0.45), cut=True, cutcol=(0, 0, 0))
    x, y = 900, 1560
    for i in range(26):  # dấu chân xuống dốc
        x += 55 + rng.uniform(-10, 10)
        y += 32
        off = 18 if i % 2 else -18
        d.ellipse([x - 14, y + off - 24, x + 14, y + off + 24], fill=lerp(pal["ink"], (90, 100, 120), 0.4))
    tree(d, 2250, 2300, 600, pal["ink"], rng)
    return img


def m_cedar_fire(img, rng, pal):
    stars(img, rng, 150)
    d = ImageDraw.Draw(img)
    for x in [rng.uniform(0, S) for _ in range(10)]:
        tree(d, x, 2000, rng.uniform(700, 1100), lerp(pal["ink"], pal["sky_bottom"], 0.35), rng)
    img = img.filter(ImageFilter.GaussianBlur(4))
    snow_ground(img, 1900, pal, rng)
    d = ImageDraw.Draw(img)
    # cây tuyết tùng lớn
    d.rectangle([1050, 600, 1250, 2000], fill=pal["ink"])
    for k in range(9):
        y = 700 + k * 130
        d.line([(1150, y), (1150 - rng.uniform(300, 600), y - 120)], fill=pal["ink"], width=40)
        d.line([(1150, y + 40), (1150 + rng.uniform(300, 600), y - 80)], fill=pal["ink"], width=40)
    img = glow(img, (1500, 1980), 200, (255, 120, 40), 0.9)
    d = ImageDraw.Draw(img)
    for _ in range(12):
        x = 1500 + rng.uniform(-60, 60)
        d.line([(x, 2000), (x + rng.uniform(-30, 30), 1960)], fill=(40, 20, 10), width=12)
    return img


def m_ravine(img, rng, pal):
    stars(img, rng, 80, 600)
    d = ImageDraw.Draw(img)
    left = [(-50, 0), (900, 0)] + [(900 - k * 3 + rng.uniform(-60, 60), y) for k, y in enumerate(range(0, S, 120))] + [(-50, S)]
    right = [(S + 50, 0), (1500, 0)] + [(1500 + k * 3 + rng.uniform(-60, 60), y) for k, y in enumerate(range(0, S, 120))] + [(S + 50, S)]
    d.polygon(left, fill=pal["ink"])
    d.polygon(right, fill=pal["ink"])
    for _ in range(30):
        x = rng.uniform(950, 1450)
        y = rng.uniform(800, 2200)
        d.ellipse([x - 40, y - 15, x + 40, y + 15], fill=lerp(pal["ink"], (200, 210, 225), 0.35))
    d.rectangle([0, 2150, S, S], fill=lerp(pal["ink"], (200, 210, 225), 0.4))
    return img


def m_snow_slab(img, rng, pal):
    d = ImageDraw.Draw(img)
    slope = [(-50, 600), (S + 50, 2000), (S + 50, S + 50), (-50, S + 50)]
    d.polygon(slope, fill=lerp(pal["accent"], pal["ink"], 0.45))
    d.polygon([(200, 700), (1300, 1340), (1300, 1460), (200, 820)], fill=lerp(pal["accent"], (255, 255, 255), 0.35))  # mảng tuyết
    d.line([(1300, 1340), (1300, 1460)], fill=pal["ink"], width=10)
    pts = [(200, 820)]
    for i in range(1, 30):  # vết nứt
        pts.append((200 + i * 38, 820 + i * 22 + rng.uniform(-14, 14)))
    d.line(pts, fill=(0, 0, 0), width=8)
    tent(d, 1600, 1700, 450, pal["ink"])
    for i in range(6):  # gió
        y = 300 + i * 90
        d.arc([300 + i * 120, y, 1500 + i * 120, y + 200], 190, 330, fill=lerp(pal["accent"], (255, 255, 255), 0.2), width=4)
    return img


def dancer(d, x, y, h, col, phase):
    """Người nhảy múa: tay giơ cao, chân co."""
    hr = h * 0.1
    d.ellipse([x - hr, y - h, x + hr, y - h + 2 * hr], fill=col)
    d.line([(x, y - h + 2 * hr), (x, y - h * 0.45)], fill=col, width=int(h * 0.13))
    a = 0.35 if phase % 2 else -0.35
    d.line([(x, y - h * 0.75), (x - h * 0.3, y - h * (1.0 + a * 0.3))], fill=col, width=int(h * 0.07))
    d.line([(x, y - h * 0.75), (x + h * 0.3, y - h * (1.0 - a * 0.3))], fill=col, width=int(h * 0.07))
    d.line([(x, y - h * 0.45), (x - h * 0.2, y - h * 0.15), (x - h * 0.1, y)], fill=col, width=int(h * 0.08))
    d.line([(x, y - h * 0.45), (x + h * 0.25, y - h * 0.25 + a * h * 0.1)], fill=col, width=int(h * 0.08))
    d.polygon([(x - h * 0.12, y - h * 0.5), (x + h * 0.12, y - h * 0.5), (x + h * 0.2, y - h * 0.25), (x - h * 0.2, y - h * 0.25)], fill=col)


def old_town(img, rng, pal, y_ground):
    d = ImageDraw.Draw(img)
    col = lerp(pal["ink"], pal["sky_bottom"], 0.3)
    x = -40
    while x < S:
        w = rng.uniform(220, 360)
        h = rng.uniform(350, 650)
        d.rectangle([x, y_ground - h, x + w, y_ground], fill=col)
        d.polygon([(x - 20, y_ground - h), (x + w / 2, y_ground - h - w * 0.7), (x + w + 20, y_ground - h)], fill=col)
        for k in range(int(h // 160)):
            wx = x + w * rng.uniform(0.25, 0.6)
            wy = y_ground - h + 60 + k * 150
            if rng.random() < 0.6:
                d.rectangle([wx, wy, wx + 40, wy + 60], fill=lerp(pal["accent"], (255, 220, 150), 0.4))
        x += w + rng.uniform(5, 30)
    # tháp nhà thờ
    d.rectangle([1650, y_ground - 1250, 1800, y_ground], fill=col)
    d.polygon([(1630, y_ground - 1250), (1725, y_ground - 1600), (1820, y_ground - 1250)], fill=col)
    return img


def m_dancers(img, rng, pal):
    img = glow(img, (1200, 900), 700, (255, 200, 120), 0.35)
    old_town(img, rng, pal, 1750)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 1750, S, S], fill=pal["ink"])
    for i in range(14):
        x = 150 + i * 160 + rng.uniform(-40, 40)
        y = 1850 + rng.uniform(0, 300)
        dancer(d, x, y, rng.uniform(260, 380), pal["ink"] if y > 1900 else lerp(pal["ink"], (0, 0, 0), 0.3), i)
    return glow(img, (1200, 2000), 400, (255, 170, 90), 0.15)


def m_lone_dancer(img, rng, pal):
    img = glow(img, (1200, 1300), 500, (255, 200, 130), 0.5)
    old_town(img, rng, pal, 1700)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 1700, S, S], fill=pal["ink"])
    dancer(d, 1200, 2050, 650, (0, 0, 0), 1)
    for x in (500, 800, 1600, 1900):  # người đứng xem
        figure(d, x, 1950, 380, lerp(pal["ink"], pal["sky_bottom"], 0.2), pack=False)
    return img


def m_farmhouse(img, rng, pal):
    stars(img, rng, 150)
    img = moon(img, pal, (1800, 500), 110)
    d = ImageDraw.Draw(img)
    for x in [rng.uniform(0, 700) for _ in range(9)]:  # rừng phía sau
        tree(d, x, 1500, rng.uniform(500, 800), lerp(pal["ink"], pal["sky_bottom"], 0.3), rng)
    snow_ground(img, 1450, pal, rng)
    d = ImageDraw.Draw(img)
    col = pal["ink"]
    d.rectangle([1000, 1050, 2100, 1650], fill=col)
    d.polygon([(950, 1060), (1550, 650), (2150, 1060)], fill=col)
    d.rectangle([1250, 1250, 1330, 1340], fill=(200, 150, 70))  # 1 ô cửa sáng mờ
    d.rectangle([1600, 700, 1660, 900], fill=col)  # ống khói
    for k in range(5):
        d.ellipse([1600 + k * 25, 600 - k * 70, 1700 + k * 30, 680 - k * 60], fill=lerp(pal["sky_bottom"], (180, 180, 190), 0.25))
    x, y = 300, 1520
    for i in range(22):  # dấu chân từ rừng đi tới nhà, không có chiều về
        x += 38 + rng.uniform(-6, 6)
        y += 14
        off = 14 if i % 2 else -14
        d.ellipse([x - 12, y + off - 20, x + 12, y + off + 20], fill=lerp(pal["ink"], (90, 100, 120), 0.4))
    return glow(img, (1290, 1295), 120, (255, 170, 80), 0.35)


def m_attic(img, rng, pal):
    d = ImageDraw.Draw(img)
    col = pal["ink"]
    d.polygon([(0, 0), (1200, 0), (0, 1300)], fill=col)
    d.polygon([(S, 0), (1200, 0), (S, 1300)], fill=col)
    for k in range(8):  # xà gỗ
        y = 200 + k * 260
        d.line([(0, 1300 - y * 1.0 + 200), (S, 1300 - y + 200)], fill=lerp(col, pal["sky_bottom"], 0.15), width=10)
    d.rectangle([0, 1900, S, S], fill=col)
    for i in range(0, 6):
        d.line([(i * 450, 1900), (i * 450 + 200, S)], fill=lerp(col, pal["sky_bottom"], 0.2), width=6)
    img = glow(img, (1200, 700), 200, (220, 230, 255), 0.6)  # ánh sáng lọt qua mái
    d = ImageDraw.Draw(img)
    figure(d, 1700, 1900, 600, (0, 0, 0), pack=False)  # bóng người đứng trong tối
    return img


def m_ship(img, rng, pal):
    img = glow(img, (1200, 800), 700, lerp(pal["accent"], (255, 255, 255), 0.3), 0.3)
    d = ImageDraw.Draw(img)
    sea = lerp(pal["ink"], pal["sky_bottom"], 0.35)
    d.rectangle([0, 1650, S, S], fill=sea)
    col = pal["ink"]
    d.polygon([(600, 1550), (1900, 1550), (1750, 1750), (750, 1750)], fill=col)  # thân tàu
    for x, h in ((950, 1000), (1450, 1100)):  # 2 cột buồm
        d.line([(x, 1550), (x, 1550 - h)], fill=col, width=18)
        for k in range(3):
            y = 1550 - h + 120 + k * 260
            torn = rng.random() < 0.6
            d.polygon([(x - 260, y), (x + 260, y), (x + 230, y + 200), (x - 230 + (120 if torn else 0), y + 200)], fill=lerp(col, pal["sky_bottom"], 0.25))
    d.line([(600, 1560), (300, 1300)], fill=col, width=12)  # mũi tàu
    for y in range(1680, S, 45):
        d.line([(rng.uniform(0, S), y), (rng.uniform(0, S), y)], fill=lerp(pal["accent"], sea, 0.6), width=3)
    fog = Image.new("RGB", img.size, (0, 0, 0))
    fd = ImageDraw.Draw(fog)
    for _ in range(25):
        x, y = rng.uniform(0, S), rng.uniform(1300, 1900)
        fd.ellipse([x - 400, y - 80, x + 400, y + 80], fill=(70, 75, 90))
    fog = fog.filter(ImageFilter.GaussianBlur(60))
    a = np.asarray(img).astype(np.float32) + np.asarray(fog).astype(np.float32) * 0.6
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def m_cabin(img, rng, pal):
    d = ImageDraw.Draw(img)
    col = pal["ink"]
    d.rectangle([0, 1600, S, S], fill=lerp(col, (60, 40, 25), 0.5))  # sàn gỗ
    d.rectangle([500, 1300, 1900, 1380], fill=(50, 32, 20))  # mặt bàn
    d.rectangle([560, 1380, 620, 1900], fill=(40, 25, 15))
    d.rectangle([1780, 1380, 1840, 1900], fill=(40, 25, 15))
    d.rectangle([800, 1240, 1150, 1300], fill=(200, 185, 150))  # cuốn nhật ký
    d.line([(975, 1240), (975, 1300)], fill=(120, 100, 80), width=4)
    d.rectangle([1400, 1150, 1460, 1300], fill=(70, 50, 30))  # nến
    img = glow(img, (1430, 1120), 260, (255, 180, 90), 0.8)
    d = ImageDraw.Draw(img)
    d.ellipse([1415, 1090, 1445, 1150], fill=(255, 220, 150))
    d.ellipse([1200, 600, 1500, 900], outline=lerp(pal["accent"], col, 0.4), width=20)  # ô cửa tròn
    return img


def m_sky_flash(img, rng, pal):
    img = glow(img, (1500, 700), 900, (255, 210, 150), 0.9)
    img = glow(img, (1500, 700), 250, (255, 255, 230), 1.0)
    d = ImageDraw.Draw(img)
    d.line([(2400, 100), (1500, 700)], fill=(255, 250, 230), width=30)  # vệt thiên thạch
    for x in [rng.uniform(0, S) for _ in range(40)]:
        tree(d, x, 2100, rng.uniform(300, 600), pal["ink"], rng)
    d.rectangle([0, 2050, S, S], fill=pal["ink"])
    return img


def m_fallen_forest(img, rng, pal):
    d = ImageDraw.Draw(img)
    d.rectangle([0, 1100, S, S], fill=lerp(pal["ink"], pal["sky_bottom"], 0.3))
    cx, cy = 1200, 1000
    for _ in range(260):  # cây đổ rạp tỏa ra từ tâm vụ nổ
        a = rng.uniform(0.05, math.pi - 0.05)
        r = rng.uniform(250, 1700)
        x, y = cx + r * math.cos(a), cy + r * math.sin(a) * 0.8
        L = rng.uniform(80, 200)
        d.line([(x, y), (x + L * math.cos(a), y + L * math.sin(a) * 0.8)], fill=pal["ink"], width=int(rng.uniform(6, 14)))
    for x in (1150, 1250):  # vài thân cây trụi đứng ở tâm
        d.line([(x, 1000), (x, 650)], fill=pal["ink"], width=18)
    return img


def m_lighthouse(img, rng, pal):
    stars(img, rng, 120, 900)
    d = ImageDraw.Draw(img)
    # vách đá + hải đăng
    d.polygon([(900, 1500), (1100, 1250), (1700, 1200), (2000, 1500), (2000, S), (900, S)], fill=pal["ink"])
    d.polygon([(1380, 1220), (1420, 650), (1560, 650), (1600, 1220)], fill=lerp(pal["ink"], (200, 200, 210), 0.35))
    d.rectangle([1395, 560, 1585, 660], fill=pal["ink"])
    d.polygon([(1380, 560), (1490, 470), (1600, 560)], fill=pal["ink"])
    d.rectangle([1440, 580, 1540, 640], fill=lerp(pal["sky_bottom"], (0, 0, 0), 0.3))  # đèn tắt
    d.rectangle([1150, 1100, 1350, 1220], fill=pal["ink"])  # nhà người gác
    d.polygon([(1130, 1100), (1250, 1020), (1370, 1100)], fill=pal["ink"])
    sea = lerp(pal["ink"], pal["sky_bottom"], 0.4)
    d.rectangle([0, 1500, 900, S], fill=sea)
    d.rectangle([2000, 1500, S, S], fill=sea)
    for k in range(30):  # sóng dữ
        x, y = rng.uniform(0, S), rng.uniform(1480, S)
        d.arc([x - 160, y - 40, x + 160, y + 60], 200, 340, fill=lerp(pal["accent"], (255, 255, 255), 0.4), width=6)
    return img


def m_carved_tree(img, rng, pal):
    d = ImageDraw.Draw(img)
    for x in [rng.uniform(0, S) for _ in range(12)]:
        tree(d, x, 1900, rng.uniform(800, 1300), lerp(pal["ink"], pal["sky_bottom"], 0.35), rng)
    img = img.filter(ImageFilter.GaussianBlur(5))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 1850, S, S], fill=pal["ink"])
    d.rectangle([850, 0, 1550, 2000], fill=(52, 38, 26))  # thân cây lớn
    for k in range(40):
        x = rng.uniform(870, 1530)
        d.line([(x, 0), (x + rng.uniform(-20, 20), 2000)], fill=(40, 28, 18), width=6)
    d.rounded_rectangle([960, 950, 1440, 1150], radius=20, fill=(160, 130, 90))  # vết đẽo
    try:
        f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", 120)
        d.text((1200, 1050), "CRO", font=f, anchor="mm", fill=(60, 40, 25))
    except OSError:
        pass
    return glow(img, (1200, 1050), 350, (255, 200, 120), 0.25)


def m_volcano(img, rng, pal):
    img = glow(img, (1200, 900), 700, (255, 110, 40), 0.7)
    d = ImageDraw.Draw(img)
    d.polygon([(200, 2000), (1000, 900), (1400, 900), (2200, 2000)], fill=pal["ink"])
    for k in range(30):  # cột tro
        x = 1200 + rng.uniform(-150, 150) * (1 + k / 10)
        y = 850 - k * 30
        r = 120 + k * 12
        d.ellipse([x - r, y - r * 0.6, x + r, y + r * 0.6], fill=lerp((60, 50, 45), pal["sky_top"], k / 40))
    d.line([(1150, 950), (1050, 1500), (1100, 1900)], fill=(255, 120, 30), width=18)  # dung nham
    d.rectangle([0, 1980, S, S], fill=pal["ink"])
    return img


def m_snow_summer(img, rng, pal):
    img = glow(img, (1200, 700), 400, (230, 230, 240), 0.3)
    d = ImageDraw.Draw(img)
    for x in range(-50, S, 260):  # ruộng ngô héo phủ tuyết
        for k in range(4):
            xx = x + k * 60
            d.line([(xx, 2000), (xx + rng.uniform(-30, 30), 1600)], fill=pal["ink"], width=10)
            d.line([(xx, 1750), (xx - 80, 1820)], fill=pal["ink"], width=6)
    snow_ground(img, 1950, pal, rng)
    d = ImageDraw.Draw(img)
    d.rectangle([800, 1350, 1300, 1650], fill=pal["ink"])  # nông trại
    d.polygon([(760, 1360), (1050, 1150), (1340, 1360)], fill=pal["ink"])
    d.polygon([(760, 1360), (1050, 1150), (1340, 1360), (1300, 1380), (800, 1380)], outline=(220, 225, 235), width=18)
    return img


def m_lake_valley(img, rng, pal):
    stars(img, rng, 200, 1000)
    img = moon(img, pal, (700, 500), 100)
    mountains(img, rng, pal, layers=2, top=1100, snow=False)
    d = ImageDraw.Draw(img)
    d.ellipse([500, 1450, 1900, 1800], fill=(90, 40, 30))  # hồ chuyển màu đỏ
    fog = Image.new("RGB", img.size, (0, 0, 0))
    fd = ImageDraw.Draw(fog)
    for _ in range(30):  # khí CO2 tràn xuống thung lũng
        x, y = rng.uniform(300, S), rng.uniform(1650, 2300)
        fd.ellipse([x - 350, y - 70, x + 350, y + 70], fill=(80, 85, 90))
    fog = fog.filter(ImageFilter.GaussianBlur(50))
    d.rectangle([0, 1850, S, S], fill=pal["ink"])
    for x in (1700, 1950, 2150):  # túp lều làng
        d.polygon([(x - 90, 2000), (x, 1880), (x + 90, 2000)], fill=lerp(pal["ink"], pal["sky_bottom"], 0.3))
    a = np.asarray(img).astype(np.float32) + np.asarray(fog).astype(np.float32) * 0.7
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def plane(d, x, y, w, col):
    d.polygon([(x - w / 2, y), (x + w / 2, y - w * 0.04), (x + w / 2, y + w * 0.04)], fill=col)  # thân
    d.polygon([(x - w * 0.05, y), (x + w * 0.12, y - w * 0.45), (x + w * 0.2, y - w * 0.45), (x + w * 0.12, y)], fill=col)
    d.polygon([(x - w * 0.05, y), (x + w * 0.12, y + w * 0.45), (x + w * 0.2, y + w * 0.45), (x + w * 0.12, y)], fill=col)
    d.polygon([(x + w * 0.4, y), (x + w * 0.48, y - w * 0.18), (x + w * 0.52, y - w * 0.18), (x + w * 0.5, y)], fill=col)


def m_planes(img, rng, pal):
    img = glow(img, (1700, 1300), 600, (255, 170, 90), 0.4)
    d = ImageDraw.Draw(img)
    sea = lerp(pal["ink"], pal["sky_bottom"], 0.35)
    d.rectangle([0, 1500, S, S], fill=sea)
    for y in range(1530, S, 45):
        d.line([(rng.uniform(0, S), y), (rng.uniform(0, S), y)], fill=lerp(pal["accent"], sea, 0.6), width=3)
    for i, (x, y) in enumerate([(700, 700), (1000, 850), (1300, 650), (1600, 800), (1900, 700)]):
        plane(d, x, y, 280, pal["ink"])
    return img


def m_smog_city(img, rng, pal):
    buildings(img, rng, pal, 1900, hmin=400, hmax=1000)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 1900, S, S], fill=pal["ink"])
    for x in (500, 1300, 2000):
        d.line([(x, 1900), (x, 1400)], fill=pal["ink"], width=18)
        d.ellipse([x - 35, 1360, x + 35, 1430], fill=(255, 220, 140))
    smog = Image.new("RGB", img.size, (0, 0, 0))
    sd = ImageDraw.Draw(smog)
    for _ in range(60):
        x, y = rng.uniform(0, S), rng.uniform(300, S)
        sd.ellipse([x - 500, y - 150, x + 500, y + 150], fill=(120, 110, 70))
    smog = smog.filter(ImageFilter.GaussianBlur(80))
    a = np.asarray(img).astype(np.float32) * 0.55 + np.asarray(smog).astype(np.float32) * 0.9
    img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    for x in (500, 1300, 2000):
        img = glow(img, (x, 1395), 140, (255, 200, 120), 0.4)
    return img


def m_ship_ice(img, rng, pal):
    stars(img, rng, 120, 1000)
    d = ImageDraw.Draw(img)
    ice = lerp(pal["accent"], (230, 235, 245), 0.4)
    d.rectangle([0, 1600, S, S], fill=ice)
    for k in range(25):  # tảng băng
        x, y = rng.uniform(0, S), rng.uniform(1620, S)
        w = rng.uniform(100, 300)
        d.polygon([(x - w, y), (x, y - w * 0.4), (x + w, y)], fill=lerp(ice, (255, 255, 255), 0.3))
    col = pal["ink"]
    d.polygon([(700, 1500), (1800, 1500), (1680, 1680), (800, 1680)], fill=col)
    d.rectangle([1050, 1250, 1450, 1500], fill=col)  # cabin tàu hơi nước
    d.rectangle([1200, 950, 1280, 1250], fill=col)  # ống khói
    for x in (850, 1650):
        d.line([(x, 1500), (x, 900)], fill=col, width=14)
    return img


def m_radium_room(img, rng, pal):
    d = ImageDraw.Draw(img)
    col = pal["ink"]
    d.rectangle([0, 0, S, S], fill=lerp(col, (20, 30, 25), 0.5))
    d.rectangle([300, 1400, 2100, 1480], fill=(50, 40, 30))  # bàn dài
    for x in (400, 2000):
        d.rectangle([x, 1480, x + 50, 2100], fill=(40, 30, 20))
    for i in range(4):  # các cô gái ngồi vẽ
        x = 550 + i * 420
        d.ellipse([x - 70, 1050, x + 70, 1190], fill=col)
        d.polygon([(x - 140, 1400), (x - 90, 1190), (x + 90, 1190), (x + 140, 1400)], fill=col)
    for _ in range(40):  # mặt đồng hồ phát sáng
        x, y = rng.uniform(380, 2050), rng.uniform(1360, 1395)
        img = glow(img, (x, y), 30, (120, 255, 140), 0.5) if _ % 4 == 0 else img
        d = ImageDraw.Draw(img)
        d.ellipse([x - 16, y - 8, x + 16, y + 8], fill=(150, 255, 170))
    return glow(img, (1200, 1380), 600, (80, 255, 120), 0.3)


def m_aurora(img, rng, pal):
    stars(img, rng, 250, 1400)
    band = Image.new("RGB", img.size, (0, 0, 0))
    bd = ImageDraw.Draw(band)
    for k in range(5):
        col = [(60, 255, 140), (255, 60, 90), (90, 200, 255)][k % 3]
        pts = [(x, 500 + k * 120 + 180 * math.sin(x / 400 + k)) for x in range(-50, S + 100, 40)]
        bd.line(pts, fill=col, width=90)
    band = band.filter(ImageFilter.GaussianBlur(70))
    a = np.asarray(img).astype(np.float32) + np.asarray(band).astype(np.float32) * 0.7
    img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    for x in range(100, S, 500):  # cột điện báo
        d.line([(x, 1900), (x, 1450)], fill=pal["ink"], width=16)
        d.line([(x - 60, 1480), (x + 60, 1480)], fill=pal["ink"], width=10)
    d.line([(0, 1490), (S, 1490)], fill=pal["ink"], width=4)
    mountains(img, rng, pal, layers=1, top=1750, snow=False)
    return img


def m_emu_field(img, rng, pal):
    img = glow(img, (1800, 700), 500, (255, 220, 150), 0.5)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 1500, S, S], fill=lerp(pal["accent"], pal["ink"], 0.5))
    for k in range(120):  # lúa mì
        x = rng.uniform(0, S)
        d.line([(x, 2400), (x + rng.uniform(-20, 20), 1550 + rng.uniform(0, 300))], fill=lerp(pal["accent"], (255, 230, 150), 0.3), width=5)
    for k in range(14):  # đà điểu emu
        x, y = rng.uniform(100, 2300), rng.uniform(1600, 2200)
        h = rng.uniform(250, 380) * (y / 2000)
        d.ellipse([x - h * 0.35, y - h * 0.55, x + h * 0.35, y - h * 0.2], fill=pal["ink"])
        d.line([(x + h * 0.2, y - h * 0.45), (x + h * 0.3, y - h)], fill=pal["ink"], width=int(h * 0.06))
        d.ellipse([x + h * 0.24, y - h * 1.06, x + h * 0.38, y - h * 0.95], fill=pal["ink"])
        d.line([(x - h * 0.05, y - h * 0.22), (x - h * 0.1, y)], fill=pal["ink"], width=int(h * 0.04))
        d.line([(x + h * 0.05, y - h * 0.22), (x + h * 0.12, y)], fill=pal["ink"], width=int(h * 0.04))
    return img


def m_tower(img, rng, pal):
    img = moon(img, pal, (1800, 500), 110)
    d = ImageDraw.Draw(img)
    col = pal["ink"]
    d.rectangle([700, 800, 1700, 2000], fill=col)
    for x in range(700, 1700, 100):  # lỗ châu mai
        d.rectangle([x, 740, x + 60, 800], fill=col)
    for cx in (700, 1700):
        d.rectangle([cx - 130, 600, cx + 130, 2000], fill=col)
        for x in range(cx - 130, cx + 130, 70):
            d.rectangle([x, 550, x + 40, 600], fill=col)
    d.rectangle([1150, 1100, 1250, 1250], fill=(200, 150, 70))
    d.rectangle([0, 2000, S, S], fill=col)
    return glow(img, (1200, 1175), 120, (255, 170, 80), 0.4)


MOTIFS = {k[2:]: v for k, v in globals().items() if k.startswith("m_")}


def render_scene(motif, pal, seed=0, assets_dir=None):
    """Trả về ảnh vuông S x S cho cảnh. Nếu có assets/<motif>.jpg|png thì dùng ảnh đó."""
    if assets_dir:
        for ext in ("jpg", "jpeg", "png", "webp"):
            p = Path(assets_dir) / f"{motif}.{ext}"
            if p.exists():
                im = Image.open(p).convert("RGB")
                side = min(im.size)
                im = im.crop(((im.width - side) // 2, (im.height - side) // 2, (im.width + side) // 2, (im.height + side) // 2))
                return im.resize((S, S), Image.LANCZOS)
    rng = random.Random(zlib.crc32(motif.encode()) + seed)
    img = gradient(pal["sky_top"], pal["sky_bottom"])
    fn = MOTIFS.get(motif, m_mountain_night)
    img = fn(img, rng, pal)
    return img
