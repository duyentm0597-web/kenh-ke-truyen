"""Nhạc nền tự tổng hợp bằng numpy: không dính bản quyền, không cần tải gì."""
import numpy as np

SR = 44100


def _env(n, fade):
    e = np.ones(n)
    f = min(int(fade * SR), n // 2)
    e[:f] = np.linspace(0, 1, f)
    e[-f:] = np.linspace(1, 0, f)
    return e


def _noise_lp(n, alpha, rng):
    """Nhiễu trắng lọc thông thấp (làm trong miền tần số cho nhanh). alpha nhỏ = trầm hơn."""
    x = rng.standard_normal(n)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    fc = alpha * SR / (2 * np.pi)
    X /= np.sqrt(1 + (f / fc) ** 2)
    y = np.fft.irfft(X, n)
    return y / (np.abs(y).max() + 1e-9) * 0.1


def drone_dark(seconds, seed=1):
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for f, a in [(43.65, 0.5), (43.9, 0.4), (65.4, 0.25), (92.5, 0.12), (130.8, 0.06)]:  # quãng tritone gây bất an
        lfo = 0.6 + 0.4 * np.sin(2 * np.pi * rng.uniform(0.03, 0.08) * t + rng.uniform(0, 6))
        out += a * lfo * np.sin(2 * np.pi * f * t + rng.uniform(0, 6))
    wind = _noise_lp(n, 0.02, rng)
    wind *= (0.5 + 0.5 * np.sin(2 * np.pi * 0.07 * t)) ** 2
    out += 6 * wind
    # tiếng "chuông" xa vọng lại thỉnh thoảng
    for start in np.arange(8, seconds - 6, rng.uniform(14, 20)):
        i = int(start * SR)
        m = int(5 * SR)
        tt = np.arange(m) / SR
        bell = np.sin(2 * np.pi * 220 * tt) * 0.3 + np.sin(2 * np.pi * 311 * tt) * 0.2
        out[i:i + m] += 0.25 * bell * np.exp(-tt * 1.2)
    out *= _env(n, 3)
    return out / (np.abs(out).max() + 1e-9) * 0.9


def pad_warm(seconds, seed=2):
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    t = np.arange(n) / SR
    chords = [[110, 130.8, 164.8], [87.3, 110, 130.8], [98, 123.5, 146.8], [82.4, 103.8, 123.5]]  # Am F G E
    seg = 8.0
    out = np.zeros(n)
    for k, start in enumerate(np.arange(0, seconds, seg)):
        i0, i1 = int(start * SR), min(n, int((start + seg + 2) * SR))
        tt = t[i0:i1] - start
        e = np.minimum(1, tt / 2.5) * np.minimum(1, np.maximum(0, (seg + 2 - tt) / 2.5))
        for f in chords[k % 4]:
            for det in (-0.4, 0.4):
                for h, a in [(1, 1), (2, 0.3), (3, 0.12)]:
                    out[i0:i1] += a * e * np.sin(2 * np.pi * (f + det) * h * tt + rng.uniform(0, 6)) * 0.12
    out += 0.6 * _noise_lp(n, 0.05, rng)
    out *= _env(n, 3)
    return out / (np.abs(out).max() + 1e-9) * 0.9


GENERATORS = {"drone_dark": drone_dark, "pad_warm": pad_warm}
