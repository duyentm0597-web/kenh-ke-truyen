"""Dựng video từ 1 file truyện JSON: giọng đọc -> nhạc nền -> khung hình (Ken Burns + hạt + phụ đề) -> MP4."""
import json
import re
import math
import subprocess
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

from . import art, music
from .presets import CHANNEL, PRESETS
from .phrases import split_phrases
from .tts import SR, synth_line
from .vnnorm import normalize

FONT_SUB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_TITLE = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
FONT_BODY = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FORMATS = {"doc": (1080, 1920), "ngang": (1920, 1080)}
FPS = 24
TITLE_SEC = 2.0
END_SEC = 4.5
XFADE = 0.8


# ---------------- âm thanh ----------------

def read_wav(p):
    with wave.open(str(p)) as wf:
        x = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    return x


def write_wav(p, x):
    x = np.clip(x, -1, 1)
    with wave.open(str(p), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes((x * 32767).astype(np.int16).tobytes())


def build_audio(story, preset, work, backend):
    if backend == "edge":
        try:
            return build_audio_whole(story, preset, work)
        except Exception as e:  # mất mạng / lỗi dịch vụ -> đọc từng câu
            print("Đọc liền cả truyện bị lỗi, chuyển sang đọc từng câu:", e, flush=True)
    return build_audio_lines(story, preset, work, backend)


def _mix(voice, preset, work):
    voice = voice / (np.abs(voice).max() + 1e-9) * 0.85
    total = len(voice) / SR
    bg = music.GENERATORS[preset["music"]](total + 0.1)[: len(voice)]
    env = np.abs(voice)
    k = int(0.3 * SR)
    env = np.convolve(env, np.ones(k) / k, mode="same")
    duck = 1 - 0.55 * np.clip(env / 0.05, 0, 1)
    gain = 10 ** (preset["music_db"] / 20) * 2.2
    mix = voice + bg * duck * gain
    mix = mix / (np.abs(mix).max() + 1e-9) * 0.95
    out = work / "mix.wav"
    write_wav(out, mix)
    return out, total


def build_audio_whole(story, preset, work):
    """Đọc CẢ truyện trong một lần gọi giọng đọc, để giọng chạy liền mạch như người kể chuyện.
    Mốc thời gian từng câu lấy từ thông tin ranh giới từ (WordBoundary) của dịch vụ giọng đọc."""
    from .tts import edge_whole
    flat = [(si, text) for si, sc in enumerate(story["scenes"]) for text in sc["lines"]]
    raw, words = edge_whole([t for _, t in flat], preset, work / "story_raw.mp3")
    wav = work / "story.wav"
    # tách đều: tính lại thời lượng sau hiệu ứng (hiệu ứng không đổi tốc độ)
    filters = [preset["fx"]] if preset.get("fx") else []
    filters.append("highpass=f=70")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-ac", "1", "-ar", str(SR),
                    "-af", ",".join(filters), str(wav)], check=True)
    speech = read_wav(wav)
    # gán từng từ vào từng câu theo thứ tự
    tok_counts = [len(re.findall(r"\w+", normalize(t))) for _, t in flat]
    starts, ends = [None] * len(flat), [None] * len(flat)
    li, used = 0, 0
    for off, dur, wtext in words:
        n = max(1, len(re.findall(r"\w+", wtext)))
        while li < len(flat) and used >= tok_counts[li]:
            li, used = li + 1, 0
        if li >= len(flat):
            break
        if starts[li] is None:
            starts[li] = off
        ends[li] = off + dur
        used += n
    dur_all = len(speech) / SR
    if any(x is None for x in starts):  # không khớp -> chia theo số ký tự
        tot = sum(len(t) for _, t in flat)
        acc = 0.0
        for i, (_, t) in enumerate(flat):
            starts[i] = dur_all * acc / tot
            acc += len(t)
            ends[i] = dur_all * acc / tot
    lines, scenes = [], []
    for i, (si, t) in enumerate(flat):
        lines.append({"text": t, "start": TITLE_SEC + starts[i], "end": TITLE_SEC + ends[i]})
        if not scenes or scenes[-1]["si"] != si:
            if scenes:
                scenes[-1]["end"] = TITLE_SEC + starts[i]
            scenes.append({"si": si, "motif": story["scenes"][si]["motif"],
                           "start": TITLE_SEC + (starts[i] if scenes else -TITLE_SEC)})
    voice = np.concatenate([np.zeros(int(TITLE_SEC * SR)), speech, np.zeros(int(END_SEC * SR))])
    out, total = _mix(voice, preset, work)
    scenes[-1]["end"] = total
    return out, total, lines, scenes


def build_audio_lines(story, preset, work, backend):
    """Đọc từng câu, ghép lại với khoảng lặng; trả về timeline câu & cảnh."""
    lines, scenes, chunks = [], [], []
    t = TITLE_SEC
    chunks.append(np.zeros(int(TITLE_SEC * SR)))
    for si, sc in enumerate(story["scenes"]):
        s0 = t
        for li, text in enumerate(sc["lines"]):
            phrases = [(text, 0.0)] if preset.get("whole_sentence", True) else split_phrases(text)
            for pi, (ph, ph_pause) in enumerate(phrases):
                wav = work / f"s{si:02d}_l{li:02d}_p{pi:02d}.wav"
                dur = synth_line(ph, wav, preset, backend)
                chunks.append(read_wav(wav))
                lines.append({"text": ph, "start": t, "end": t + dur})
                t += dur
                pause = ph_pause * preset.get("pause_scale", 1.0)
                if pi == len(phrases) - 1:
                    last_line = li == len(sc["lines"]) - 1
                    pause = max(pause, preset["pause_after_scene"] if last_line else preset["pause_after_line"])
                chunks.append(np.zeros(int(pause * SR)))
                t += pause
        scenes.append({"motif": sc["motif"], "start": s0, "end": t})
    chunks.append(np.zeros(int(END_SEC * SR)))
    voice = np.concatenate(chunks)
    out, total = _mix(voice, preset, work)
    scenes[-1]["end"] = total
    return out, total, lines, scenes


# ---------------- hình ảnh ----------------

def wrap(draw, text, font, max_w):
    words, rows, cur = text.split(), [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if draw.textlength(test, font=font) <= max_w:
            cur = test
        else:
            rows.append(cur)
            cur = w
    if cur:
        rows.append(cur)
    return rows


def split_chunks(text, max_words):
    """Chia câu dài thành cụm ngắn cho phụ đề dọc, ưu tiên ngắt ở dấu phẩy."""
    parts, out = [p.strip() for p in text.replace("...", "…").split(",")], []
    for i, p in enumerate(parts):
        p = p + ("," if i < len(parts) - 1 else "")
        ws = p.split()
        if not ws or p == ",":
            continue
        n = max(1, math.ceil(len(ws) / max_words))
        size = math.ceil(len(ws) / n)
        out += [" ".join(ws[j:j + size]) for j in range(0, len(ws), size)]
    return [o for o in out if o]


def make_vignette(w, h):
    y, x = np.mgrid[0:h, 0:w]
    d = np.sqrt(((x - w / 2) / (w / 2)) ** 2 + ((y - h / 2) / (h / 2)) ** 2)
    v = np.clip(1 - 0.55 * np.clip(d - 0.55, 0, 1) ** 1.3, 0, 1)
    return v[:, :, None].astype(np.float32)


class Particles:
    def __init__(self, kind, w, h, n=140, seed=3):
        rng = np.random.default_rng(seed)
        self.kind, self.w, self.h = kind, w, h
        self.x = rng.uniform(0, w, n)
        self.y = rng.uniform(0, h, n)
        self.r = rng.uniform(1.5, 5, n) * (w / 1080)
        self.vy = rng.uniform(30, 110, n) if kind == "snow" else rng.uniform(-12, 12, n)
        self.vx = rng.uniform(-25, 25, n)
        self.ph = rng.uniform(0, 6, n)
        self.a = rng.uniform(80, 220, n)

    def draw(self, img, t):
        d = ImageDraw.Draw(img, "RGBA")
        xs = (self.x + self.vx * t + 30 * np.sin(t * 0.7 + self.ph)) % self.w
        ys = (self.y + self.vy * t) % self.h
        col = (235, 240, 255) if self.kind == "snow" else (255, 220, 160)
        for x, y, r, a in zip(xs, ys, self.r, self.a):
            if self.kind == "dust":
                a = a * 0.5 * (0.5 + 0.5 * math.sin(t + x))
            d.ellipse([x - r, y - r, x + r, y + r], fill=col + (int(a),))


def kenburns_frame(scene_img, w, h, p, idx, focus_y):
    """Cắt khung (w:h) từ ảnh vuông, zoom/lia chậm theo tiến độ p (0..1)."""
    S = scene_img.width
    aspect = w / h
    base_w = S if aspect >= 1 else S * aspect
    base_h = base_w / aspect
    if base_h > S:
        base_h, base_w = S, S * aspect
    zoom_in = idx % 2 == 0
    z = 1.0 + 0.12 * (p if zoom_in else 1 - p)
    cw, ch = base_w / z, base_h / z
    pan = (p - 0.5) * (1 if idx % 3 else -1) * 0.25
    cx = S / 2 + pan * (S - cw) * 0.8
    cy = min(max(S * focus_y, ch / 2), S - ch / 2)
    cx = min(max(cx, cw / 2), S - cw / 2)
    box = (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2)
    return scene_img.resize((w, h), Image.BILINEAR, box=box)


def render_format(story, preset, fmt, audio, total, lines, scenes, out_path, assets_dir=None):
    w, h = FORMATS[fmt]
    vertical = h > w
    pal = preset["palette"]
    unit = w / 1080 if vertical else h / 1080
    f_sub = ImageFont.truetype(FONT_SUB, int((64 if vertical else 50) * unit))
    f_title = ImageFont.truetype(FONT_TITLE, int((92 if vertical else 84) * unit))
    f_small = ImageFont.truetype(FONT_BODY, int(38 * unit))
    f_src = ImageFont.truetype(FONT_BODY, int(30 * unit))
    f_tiny = ImageFont.truetype(FONT_BODY, int(22 * unit))
    f_btn = ImageFont.truetype(FONT_SUB, int(52 * unit))
    logo_path = Path(assets_dir or "assets") / "logo.png"
    logo = Image.open(logo_path).convert("RGBA") if logo_path.exists() else None

    # vẽ sẵn ảnh cảnh (mỗi motif 1 lần), thu nhỏ vừa đủ để lia máy mượt
    cache = {}
    imgs = []
    for sc in scenes:
        if sc["motif"] not in cache:
            im = art.render_scene(sc["motif"], pal, assets_dir=assets_dir)
            target = int(max(w, h) * 1.25)
            cache[sc["motif"]] = im.resize((target, target), Image.LANCZOS)
        imgs.append(cache[sc["motif"]])

    # phụ đề: chia thành các cụm có mốc thời gian (theo tỉ lệ số ký tự)
    cues = []
    for ln in lines:
        chunks = split_chunks(ln["text"], 7 if vertical else 14)
        total_chars = sum(len(c) for c in chunks)
        t = ln["start"]
        for c in chunks:
            d = (ln["end"] - ln["start"]) * len(c) / total_chars
            cues.append((t, t + d, c))
            t += d

    vign = make_vignette(w, h)
    parts = Particles(pal["particles"], w, h)
    focus_y = 0.5 if vertical else 0.6

    # Video dọc: tranh vuông đặt giữa, nền phía sau là chính tranh đó phóng to + làm mờ
    sq = w
    sq_y = int(h * 0.40 - sq / 2)
    bgs = {}
    if vertical:
        for m, im in cache.items():
            b = im.resize((h, h), Image.BILINEAR).crop(((h - w) // 2, 0, (h - w) // 2 + w, h))
            b = b.filter(ImageFilter.GaussianBlur(40))
            bgs[m] = Image.fromarray((np.asarray(b) * 0.45).astype(np.uint8))

    def shot(i, p):
        if not vertical:
            return kenburns_frame(imgs[i], w, h, p, i, focus_y)
        f = bgs[scenes[i]["motif"]].copy()
        f.paste(kenburns_frame(imgs[i], sq, sq, p, i, 0.5), (0, sq_y))
        return f

    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(FPS),
           "-i", "-", "-i", str(audio), "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-tune", "film", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", str(out_path)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    nframes = int(total * FPS)
    ci = 0
    for fi in range(nframes):
        t = fi / FPS
        si = next(i for i, sc in enumerate(scenes) if t < sc["end"] or i == len(scenes) - 1)
        sc = scenes[si]
        p = (t - sc["start"]) / max(0.1, sc["end"] - sc["start"])
        frame = shot(si, min(1, max(0, p)))
        # chuyển cảnh mờ dần
        if si + 1 < len(scenes) and t > sc["end"] - XFADE:
            nxt = shot(si + 1, 0)
            frame = Image.blend(frame, nxt, (t - (sc["end"] - XFADE)) / XFADE)
        parts.draw(frame, t)

        arr = np.asarray(frame).astype(np.float32) * vign
        frame = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
        d = ImageDraw.Draw(frame, "RGBA")

        # màn tiêu đề
        if t < TITLE_SEC + 0.6:
            a = min(1, (TITLE_SEC + 0.6 - t) / 0.6) * min(1, t / 0.5)
            d.rectangle([0, 0, w, h], fill=(0, 0, 0, int(120 * a)))
            rows = wrap(d, story["title"].upper(), f_title, w * 0.85)
            lh = f_title.size * 1.2
            y0 = h * 0.42 - len(rows) * lh / 2
            for i, r in enumerate(rows):
                d.text((w / 2, y0 + i * lh), r, font=f_title, anchor="mm", fill=pal["text"] + (int(255 * a),),
                       stroke_width=int(3 * unit), stroke_fill=(0, 0, 0, int(200 * a)))
            yb = y0 + len(rows) * lh + 20 * unit
            d.line([(w / 2 - 120 * unit, yb), (w / 2 + 120 * unit, yb)], fill=pal["accent"] + (int(255 * a),), width=int(4 * unit))
            d.text((w / 2, yb + 50 * unit), story.get("subtitle", ""), font=f_small, anchor="mm", fill=pal["accent"] + (int(255 * a),))
            d.text((w / 2, yb + 105 * unit), "BÍ ẨN CÓ THẬT", font=f_src, anchor="mm", fill=(220, 220, 220, int(200 * a)))

        # màn kết: logo kênh + nút Follow TikTok
        if t > total - END_SEC:
            te = t - (total - END_SEC)
            a = min(1, te / 0.6)
            d.rectangle([0, 0, w, h], fill=(0, 0, 0, int(190 * a)))
            if logo is not None:
                pop = min(1, te / 0.5)
                pop = 1 + 0.15 * math.sin(pop * math.pi) if te < 0.5 else 1
                L = int(min(w, h) * (0.42 if vertical else 0.38) * pop * min(1, 0.6 + te))
                lg = logo.resize((L, L), Image.LANCZOS)
                cy_logo = int(h * (0.36 if vertical else 0.33))
                frame.paste(lg, (w // 2 - L // 2, cy_logo - L // 2), lg)
                d = ImageDraw.Draw(frame, "RGBA")
                ybase = cy_logo + L // 2
            else:
                ybase = int(h * 0.4)
            if te > 0.6:
                b = min(1, (te - 0.6) / 0.4)
                d.text((w / 2, ybase + 60 * unit), CHANNEL["tiktok"], font=f_small, anchor="mm", fill=(255, 255, 255, int(255 * b)))
                # nút Follow nhịp đập
                pulse = 1 + 0.06 * math.sin(te * 6)
                bw, bh = 420 * unit * pulse, 110 * unit * pulse
                by = ybase + 190 * unit
                d.rounded_rectangle([w / 2 - bw / 2, by - bh / 2, w / 2 + bw / 2, by + bh / 2], radius=bh / 2, fill=(254, 44, 85, int(255 * b)))
                d.text((w / 2, by), "+ FOLLOW", font=f_btn, anchor="mm", fill=(255, 255, 255, int(255 * b)))
                # vòng "chạm" vào nút
                rp = (te * 1.2) % 1
                rr = (40 + 90 * rp) * unit
                d.ellipse([w / 2 + bw * 0.32 - rr, by + bh * 0.2 - rr, w / 2 + bw * 0.32 + rr, by + bh * 0.2 + rr],
                          outline=(255, 255, 255, int(220 * (1 - rp) * b)), width=int(5 * unit))
                for i, r in enumerate(wrap(d, CHANNEL["cta"], f_src, w * 0.8)):
                    d.text((w / 2, by + bh / 2 + 70 * unit + i * f_src.size * 1.35), r, font=f_src, anchor="mm", fill=(230, 230, 230, int(255 * b)))
                src = "Nguồn: " + "; ".join(x["name"].split(":")[0] for x in story.get("sources", []))
                for i, r in enumerate(wrap(d, src, f_tiny, w * 0.86)):
                    d.text((w / 2, h - (90 if vertical else 60) * unit + i * f_tiny.size * 1.3), r, font=f_tiny, anchor="mm", fill=(170, 170, 170, int(255 * b)))

        # phụ đề
        while ci < len(cues) - 1 and t >= cues[ci][1]:
            ci += 1
        cs, ce, ctext = cues[ci]
        if cs <= t < ce + 0.15 and t < total - END_SEC:
            rows = wrap(d, ctext, f_sub, w * (0.84 if vertical else 0.8))
            lh = f_sub.size * 1.25
            base = h * (0.78 if vertical else 0.86)
            y0 = base - (len(rows) - 1) * lh / 2
            if not vertical:
                bw = max(d.textlength(r, font=f_sub) for r in rows) + 60 * unit
                d.rounded_rectangle([w / 2 - bw / 2, y0 - lh * 0.65, w / 2 + bw / 2, y0 + (len(rows) - 1) * lh + lh * 0.65],
                                    radius=16 * unit, fill=(0, 0, 0, 120))
            pop = min(1, (t - cs) / 0.12)
            for i, r in enumerate(rows):
                col = (255, 255, 255, int(255 * pop))
                if vertical and i == 0 and len(ctext.split()) <= 3:
                    col = pal["accent"] + (int(255 * pop),)
                d.text((w / 2, y0 + i * lh), r, font=f_sub, anchor="mm", fill=col,
                       stroke_width=int((6 if vertical else 3) * unit), stroke_fill=(0, 0, 0, int(230 * pop)))
        proc.stdin.write(frame.tobytes())
    proc.stdin.close()
    proc.wait()
    if proc.returncode:
        raise RuntimeError("ffmpeg lỗi")


def write_srt(lines, path):
    def ts(x):
        ms = int(round(x * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    with open(path, "w", encoding="utf-8") as f:
        for i, ln in enumerate(lines, 1):
            f.write(f"{i}\n{ts(ln['start'])} --> {ts(ln['end'])}\n{ln['text']}\n\n")


def write_caption(story, path):
    """Mô tả + hashtag để đăng lên YouTube / TikTok / Facebook."""
    tags = {"history": "#lichsu #chuyencothat #kechuyen #lichsuthegioi",
            "horror": "#chuyenrungron #bian #chuyencothat #kechuyen",
            "mystery": "#bian #chuyencothat #kechuyen"}.get(story["genre"], "#kechuyen")
    src = "\n".join(f"- {s['name']}: {s['url']}" for s in story.get("sources", []))
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"{story['title']} | {story.get('subtitle', '')}\n\n")
        f.write(" ".join(story["scenes"][0]["lines"]) + "\n\n")
        f.write(f"Nguồn tham khảo:\n{src}\n\n")
        f.write("Nội dung được biên soạn lại bằng tiếng Việt từ các nguồn trên. Hình minh họa và giọng đọc do AI tạo.\n\n")
        f.write("Theo dõi Bí Ẩn Có Thật:\n" + "\n".join(f"- {k}: {v}" for k, v in CHANNEL["links"].items()) + "\n\n")
        f.write(tags + "\n")


def render_story(story_path, out_dir, backend="piper", formats=("doc", "ngang"), assets_dir=None):
    story = json.loads(Path(story_path).read_text(encoding="utf-8"))
    preset = dict(PRESETS[story.get("genre", "history")])
    if story.get("palette"):
        preset["palette"] = PRESETS[story["palette"]]["palette"]
    out_dir = Path(out_dir) / story["id"]
    work = out_dir / "_work"
    work.mkdir(parents=True, exist_ok=True)
    print(f"[{story['id']}] giọng đọc ({backend}, {preset['label']})…", flush=True)
    audio, total, lines, scenes = build_audio(story, preset, work, backend)
    print(f"[{story['id']}] thời lượng {total:.1f}s", flush=True)
    write_srt(lines, out_dir / f"{story['id']}.srt")
    write_caption(story, out_dir / "mo-ta-dang-bai.txt")
    results = []
    for fmt in formats:
        out = out_dir / f"{story['id']}_{fmt}.mp4"
        print(f"[{story['id']}] dựng video {fmt}…", flush=True)
        render_format(story, preset, fmt, audio, total, lines, scenes, out, assets_dir)
        results.append(out)
    return results
