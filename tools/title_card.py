"""生成开头标题的透明图层（1080×1920 PNG），用 ffmpeg overlay 叠到成片最前面。

规则（见 AGENTS.md）：标题从第一帧就完整显示、不淡入（抖音用第一帧做封面），持续 5 秒。
位置在画面上部、人物头顶上方（默认第一行 y=300），白字黑描边，可选一个关键词用金色。

用法：
    python3 tools/title_card.py "一条命的分量，|由选票决定？" -o edit/title.png --hl 选票
    （用 | 分行；--hl 指定要高亮的词，可省略；--y 调整第一行位置）
依赖 Pillow（video-use 的环境里已有）。
"""

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT_CANDIDATES = [  # (路径, ttc 里的序号)
    ("/System/Library/Fonts/PingFang.ttc", 0),                       # macOS 苹方
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 2),      # Linux Noto Sans CJK SC
]
WHITE, GOLD, STROKE = (255, 255, 255, 255), (250, 204, 21, 255), (0, 0, 0, 230)


def load_font(size: int):
    for path, idx in FONT_CANDIDATES:
        if Path(path).exists():
            f = ImageFont.truetype(path, size, index=idx)
            try:  # 苹方 ttc 里有 Semibold，优先用粗一点的
                f.set_variation_by_name("Semibold")
            except Exception:
                pass
            return f
    raise SystemExit("找不到中文字体（PingFang 或 Noto Sans CJK）")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("text", help="标题，用 | 分行")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--hl", default="", help="用金色高亮的词")
    ap.add_argument("--size", type=int, default=96)
    ap.add_argument("--y", type=int, default=300, help="第一行顶部的 y 坐标")
    args = ap.parse_args()

    f = load_font(args.size)
    im = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    y = args.y
    for line in args.text.split("|"):
        parts = line.split(args.hl) if args.hl else [line]
        segs = []
        for i, p in enumerate(parts):
            if p:
                segs.append((p, WHITE))
            if args.hl and i < len(parts) - 1:
                segs.append((args.hl, GOLD))
        x = (1080 - sum(d.textlength(t, font=f) for t, _ in segs)) / 2
        for t, c in segs:
            d.text((x, y), t, font=f, fill=c, stroke_width=8, stroke_fill=STROKE)
            x += d.textlength(t, font=f)
        y += int(args.size * 1.35)
    im.save(args.out)
    print(f"标题图层 → {args.out}")


if __name__ == "__main__":
    main()
