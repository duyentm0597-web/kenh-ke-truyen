"""Chạy: python run.py stories/dyatlov-pass.json [--voice piper|edge] [--format doc ngang]
Hoặc:  python run.py --all   (dựng tất cả truyện trong thư mục stories/)"""
import argparse
import glob

from ketruyen.render import render_story

ap = argparse.ArgumentParser()
ap.add_argument("stories", nargs="*")
ap.add_argument("--all", action="store_true")
ap.add_argument("--voice", default="piper", choices=["piper", "edge"])
ap.add_argument("--format", nargs="+", default=["doc", "ngang"], choices=["doc", "ngang"])
ap.add_argument("--out", default="output")
ap.add_argument("--assets", default="assets")
a = ap.parse_args()

paths = sorted(glob.glob("stories/*.json")) if a.all else a.stories
for p in paths:
    for f in render_story(p, a.out, backend=a.voice, formats=a.format, assets_dir=a.assets):
        print("Xong:", f)
