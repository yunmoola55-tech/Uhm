#!/usr/bin/env python3
"""
make_textures.py - draws the front-face art for the extra cart designs (inspired by the reference photos):
    ace_front.png    gold chrome pod: spade/leaf emblem, vertical "ACE ULTRA PREMIUM", one tall oil window
    fuego_front.png  purple dual-chamber disposable: flavour stickers, flame logo, two oil windows
The transparent WINDOWS here line up exactly with the holes the game cuts through the 3D bodies, so the numbers below
mirror kAceWin / kFuWin0 / kFuWin1 / quad sizes in main.cpp (all in metres).
Usage: python3 tools/make_textures.py <assets-folder>      (needs Pillow)
"""
import sys, os, math
from PIL import Image, ImageDraw, ImageFont

BOLD = ["/usr/share/fonts/truetype/google-fonts/Poppins-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"]


def font(size):
    for p in BOLD:
        try: return ImageFont.truetype(p, size)
        except Exception: pass
    return ImageFont.load_default()


def vgrad(w, h, stops):
    img = Image.new("RGB", (w, h)); px = img.load()
    for y in range(h):
        t = y / (h - 1)
        for i in range(len(stops) - 1):
            t0, c0 = stops[i]; t1, c1 = stops[i + 1]
            if t0 <= t <= t1:
                k = (t - t0) / (t1 - t0 + 1e-9); c = tuple(int(c0[j] + (c1[j] - c0[j]) * k) for j in range(3)); break
        for x in range(w): px[x, y] = c
    return img


def rot_text(img, text, size, fill, angle, center, stroke=0, stroke_fill=None):
    f = font(size); tmp = Image.new("RGBA", (size * len(text) + 40, size * 2), (0, 0, 0, 0)); d = ImageDraw.Draw(tmp)
    d.text((20, size // 2), text, font=f, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)
    tmp = tmp.crop(tmp.getbbox()).rotate(angle, expand=True, resample=Image.BICUBIC)
    img.paste(tmp, (center[0] - tmp.width // 2, center[1] - tmp.height // 2), tmp)


def punch_window(img, win, quad_w, quad_h, bezel):
    """make a transparent rounded window.  win = (cx, cy, hw, hh, radius) in body metres; quad centred on the body."""
    W, H = img.size
    cx, cy, hw, hh, r = win
    px = lambda x: (0.5 + x / quad_w) * W
    py = lambda y: (0.5 - y / quad_h) * H
    box = [px(cx - hw), py(cy + hh), px(cx + hw), py(cy - hh)]
    rad = r / quad_w * W
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([box[0] - bezel, box[1] - bezel, box[2] + bezel, box[3] + bezel], radius=rad + bezel, fill=(24, 20, 14, 255))
    cut = Image.new("L", img.size, 255); ImageDraw.Draw(cut).rounded_rectangle(box, radius=rad, fill=0)
    alpha = img.getchannel("A"); alpha = Image.composite(Image.new("L", img.size, 0), alpha, Image.eval(cut, lambda v: 255 - v))
    img.putalpha(alpha)


def ace(path):
    qw, qh = 0.0221, 0.0551                              # the art quad on the body (body 0.027 x 0.060 minus the rounded rim)
    W = 256; H = int(W * qh / qw)
    img = vgrad(W, H, [(0, (255, 238, 160)), (0.22, (216, 170, 56)), (0.5, (255, 228, 128)), (0.78, (178, 128, 34)), (1, (244, 204, 88))]).convert("RGBA")
    d = ImageDraw.Draw(img)
    for x in (8, W - 9): d.line([(x, 6), (x, H - 6)], fill=(255, 250, 225, 110), width=3)
    rot_text(img, "ACE ULTRA PREMIUM", 27, (40, 28, 8, 255), 90, (64, int(H * 0.60)))
    cx, cy = int(W * 0.62), int(H * 0.74)                # spade with a leaf inside
    d.polygon([(cx, cy - 66), (cx - 50, cy + 6), (cx, cy + 38), (cx + 50, cy + 6)], fill=(24, 18, 8, 255))
    d.ellipse([cx - 50, cy - 26, cx - 2, cy + 34], fill=(24, 18, 8, 255)); d.ellipse([cx + 2, cy - 26, cx + 50, cy + 34], fill=(24, 18, 8, 255))
    d.polygon([(cx - 13, cy + 38), (cx + 13, cy + 38), (cx + 22, cy + 82), (cx - 22, cy + 82)], fill=(24, 18, 8, 255))
    for k in range(7):
        a = -70 + k * 23
        d.line([(cx, cy + 14), (cx + 32 * math.sin(math.radians(a)), cy + 4 - 32 * math.cos(math.radians(a)))], fill=(238, 196, 66, 255), width=5)
    punch_window(img, (0.0050, 0.0075, 0.0042, 0.0150, 0.0018), qw, qh, bezel=5)
    img.save(path)


def fuego(path):
    qw, qh = 0.0316, 0.0666
    W = 256; H = int(W * qh / qw)
    img = vgrad(W, H, [(0, (178, 162, 240)), (0.5, (162, 144, 230)), (1, (142, 124, 216))]).convert("RGBA")
    d = ImageDraw.Draw(img)
    # stickers
    d.rounded_rectangle([14, int(H * 0.40), 130, int(H * 0.40) + 58], radius=10, fill=(250, 250, 250, 255), outline=(40, 20, 90, 255), width=3)
    for i, c in enumerate([(255, 60, 60), (255, 160, 30), (250, 220, 40), (70, 200, 90), (60, 140, 255)]):
        d.rectangle([20 + i * 21, int(H * 0.40) + 6, 20 + i * 21 + 20, int(H * 0.40) + 20], fill=c)
    rot_text(img, "ZKITTLEZ", 21, (200, 30, 40, 255), -4, (72, int(H * 0.40) + 40), stroke=1, stroke_fill=(255, 255, 255, 255))
    d.ellipse([136, int(H * 0.40) - 6, 246, int(H * 0.40) + 72], fill=(60, 130, 235, 255), outline=(255, 255, 255, 255), width=4)
    rot_text(img, "BLUEBERRY", 16, (255, 255, 255, 255), 8, (191, int(H * 0.40) + 24), stroke=1, stroke_fill=(20, 40, 120, 255))
    rot_text(img, "DONUT", 17, (255, 255, 255, 255), 8, (192, int(H * 0.40) + 46), stroke=1, stroke_fill=(20, 40, 120, 255))
    # flame logo
    y0 = int(H * 0.66)
    d.rounded_rectangle([26, y0, W - 27, y0 + 70], radius=12, fill=(120, 20, 20, 255))
    rot_text(img, "FUEGO", 50, (255, 175, 30, 255), 0, (W // 2, y0 + 36), stroke=3, stroke_fill=(190, 20, 10, 255))
    for fx in (56, 98, 150, 198):
        d.polygon([(fx, y0 - 4), (fx - 9, y0 - 20), (fx - 2, y0 - 14), (fx, y0 - 32), (fx + 3, y0 - 14), (fx + 10, y0 - 22)], fill=(255, 120, 20, 255))
    d.text((W // 2 - 60, int(H * 0.90)), "2G  LIVE RESIN", font=font(17), fill=(255, 255, 255, 230))
    punch_window(img, (-0.0085, 0.0215, 0.0070, 0.0095, 0.0025), qw, qh, bezel=5)
    punch_window(img, (0.0085, 0.0215, 0.0070, 0.0095, 0.0025), qw, qh, bezel=5)
    img.save(path)


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "assets"
    os.makedirs(out, exist_ok=True)
    ace(os.path.join(out, "ace_front.png")); fuego(os.path.join(out, "fuego_front.png"))
    print("wrote ace_front.png, fuego_front.png")
