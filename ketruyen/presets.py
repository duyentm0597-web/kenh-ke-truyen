"""Giọng đọc, màu sắc và nhạc nền cho từng thể loại truyện."""

CHANNEL = {
    "name": "Bí Ẩn Có Thật",
    "tiktok": "@biancothat.official",
    "cta": "Theo dõi kênh để nghe chuyện bí ẩn có thật mỗi ngày",
    "links": {
        "TikTok": "https://www.tiktok.com/@biancothat.official",
        "YouTube": "https://www.youtube.com/@BiAnCoThat.Official",
        "Facebook": "https://www.facebook.com/profile.php?id=100091239112785",
    },
}

# Một giọng duy nhất cho cả kênh: nam, trầm ấm, đọc chậm rõ ràng
# Đọc cả câu trong 1 lần để ngữ điệu liền mạch; giọng tự ngắt ở dấu phẩy/chấm.
VOICE_EDGE = {"voice": "vi-VN-NamMinhNeural", "rate": "+4%", "pitch": "-4Hz"}

# Giọng kể chuyện rõ ràng: không vang, ấm nhẹ ở âm trầm, rõ chữ ở dải 2-4kHz, âm lượng đều
VOICE_CLEAN_FX = ("highpass=f=80,equalizer=f=180:t=q:w=1:g=2,equalizer=f=350:t=q:w=1.2:g=-2,"
                  "equalizer=f=3000:t=q:w=1.5:g=3,acompressor=threshold=-20dB:ratio=3:attack=5:release=120,"
                  "loudnorm=I=-16:TP=-1.5:LRA=7")

PRESETS = {
    "history": {
        "label": "Lịch sử / tư liệu",
        # piper (offline): giọng nữ VAIS-1000, đọc vừa phải, ấm
        "piper": {"model": "vi_VN-vais1000-medium", "length_scale": 1.3, "pitch_semitones": -1.0},
        # edge-tts (online, giọng nam NamMinh - giọng mặc định của kênh): trầm, kiểu phim tài liệu
        "edge": VOICE_EDGE,
        "fx": "aecho=0.8:0.6:40:0.1,bass=g=3:f=150",
        "pause_scale": 0.0,
        "pause_after_line": 0.18,
        "pause_after_scene": 0.35,
        "music": "pad_warm",
        "music_db": -28,
        "palette": {"sky_top": (48, 38, 30), "sky_bottom": (150, 110, 70), "ink": (25, 18, 14),
                    "accent": (214, 160, 80), "text": (255, 244, 225), "particles": "dust"},
    },
    "horror": {
        "label": "Rùng rợn có thật",
        "piper": {"model": "vi_VN-vais1000-medium", "length_scale": 1.5, "pitch_semitones": -3.0},
        "edge": VOICE_EDGE,
        "fx": "aecho=0.8:0.7:90|160:0.2|0.12,bass=g=4:f=140,lowpass=f=8000",
        "pause_scale": 0.0,
        "pause_after_line": 0.18,
        "pause_after_scene": 0.35,
        "music": "drone_dark",
        "music_db": -28,
        "palette": {"sky_top": (6, 10, 20), "sky_bottom": (40, 55, 80), "ink": (3, 5, 10),
                    "accent": (170, 200, 235), "text": (235, 240, 255), "particles": "snow"},
    },
    "mystery": {
        "label": "Bí ẩn",
        "piper": {"model": "vi_VN-vais1000-medium", "length_scale": 1.4, "pitch_semitones": -2.0},
        "edge": VOICE_EDGE,
        "fx": "aecho=0.8:0.6:70:0.15,bass=g=3:f=150",
        "pause_scale": 0.0,
        "pause_after_line": 0.18,
        "pause_after_scene": 0.35,
        "music": "drone_dark",
        "music_db": -28,
        "palette": {"sky_top": (20, 12, 30), "sky_bottom": (80, 50, 100), "ink": (10, 5, 15),
                    "accent": (200, 160, 230), "text": (245, 235, 255), "particles": "dust"},
    },
}
