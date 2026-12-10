"""按 video-use 的 EDL 生成中文字幕 master.srt（替代 render.py 的英文两词大写样式）。

规则：按标点和停顿断句，每条不超过 MAX_CHARS 个字；中文之间不加空格；去掉行尾逗号句号。
时间计算方式和 video-use 的 build_master_srt 相同（输出时间轴）。

用法：
    python3 tools/zh_srt.py <edit/edl.json> --kw 选票,任命      # 生成 master.srt 和 master.ass
同时写出 master.ass（1080×1920，大号粗体，--kw 里的关键词标金色并放大）。
有动画时加 --anim 开始-结束（成片时间，秒），这些段的字幕移到动画和圆形人像之间。
烧字幕用 master.ass：render.py 加 --no-subtitles，再用 ffmpeg 的 ass 滤镜单独烧录。
只用 Python 标准库，不需要额外安装。
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

MAX_CHARS = 12       # 每条字幕最多字数（84px 字号下一行能放下）
MIN_CHARS = 6        # 少于这个字数时，遇到逗号也不急着断
PAUSE_S = 0.3        # 词间停顿超过这个就断
MIN_DUR = 0.4        # 每条至少显示多久
CUT_JOIN_S = 1.0     # 同一素材里剪掉不超过这么久（几个口头词）时，前后仍可合成一条字幕
STRONG = set("。！？!?；;…")
WEAK = set("，、,：:")
TRIM = "，。、；：,.;:"
ASCII_END = re.compile(r"[A-Za-z0-9]$")
ASCII_START = re.compile(r"^[A-Za-z0-9]")


def join(words: list[dict]) -> str:
    out = ""
    for w in words:
        t = (w.get("text") or "").strip()
        if out and ASCII_END.search(out) and ASCII_START.search(t):
            out += " "
        out += t
    return out


def visible_len(s: str) -> float:
    """显示宽度，按汉字计：英文字母和数字大约半个汉字宽。"""
    s = re.sub(r"[\s，。！？、；：,.!?;:…]", "", s)
    ascii_n = len(re.findall(r"[A-Za-z0-9]", s))
    return len(s) - ascii_n + ascii_n * 0.5


def _n(ws: list[dict]) -> int:
    return visible_len(join(ws))


def _split_long(clause: list[dict]) -> list[list[dict]]:
    """超过 MAX_CHARS 的一句，在词的边界上切成字数尽量均匀的几段（避免剩下一两个字的尾巴）。"""
    total = _n(clause)
    if total <= MAX_CHARS:
        return [clause]
    k = -(-total // MAX_CHARS)          # 需要切成几段
    target = total / k
    parts, cur, acc = [], [], 0
    for w in clause:
        wn = visible_len(w.get("text") or "")
        if cur and len(parts) < k - 1 and acc + wn / 2 > target * (len(parts) + 1):
            parts.append(cur)
            cur = []
        cur.append(w)
        acc += wn
    parts.append(cur)
    return parts


def chunk(words: list[dict]) -> list[list[dict]]:
    # 1. 先按标点和停顿切成短句
    clauses, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        t = (w.get("text") or "").strip()
        nxt = words[i + 1] if i + 1 < len(words) else None
        gap = (nxt["start"] - w["end"]) if nxt else 0.0
        if nxt is None or (t and t[-1] in STRONG | WEAK) or gap >= PAUSE_S or nxt.get("_cut"):
            clauses.append(cur)
            cur = []
    # 2. 太长的句子均匀切开
    pieces = [p for c in clauses for p in _split_long(c)]
    # 3. 太短的相邻小句合并（中间没有长停顿、合并后不超长、不跨句号）
    merged: list[list[dict]] = []
    for p in pieces:
        if merged:
            prev = merged[-1]
            last = (prev[-1].get("text") or "").strip()
            gap = p[0]["start"] - prev[-1]["end"]
            if ((_n(prev) < MIN_CHARS or _n(p) < MIN_CHARS) and _n(prev) + _n(p) <= MAX_CHARS
                    and gap < PAUSE_S and not (last and last[-1] in STRONG) and not p[0].get("_cut")):
                merged[-1] = prev + p
                continue
        merged.append(p)
    return merged


def ts(sec: float) -> str:
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


FONT_SIZE = 84       # 1080×1920 画面上的像素字号
KW_SIZE = 96         # 关键词字号
KW_COLOR = "&H0015CCFA"  # 金色（和标题高亮同色），ASS 是 BGR 顺序
MARGIN_V = 450       # 字幕底边离画面底部的距离（避开平台的标题和按钮）


def ass_ts(sec: float) -> str:
    cs = int(round(sec * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def highlight(text: str, keywords: list[str]) -> str:
    for k in sorted(keywords, key=len, reverse=True):
        if k and k in text:
            text = text.replace(k, "\x00" + k + "\x01")
    return (text.replace("\x00", f"{{\\c{KW_COLOR}&\\fs{KW_SIZE}}}")
                .replace("\x01", "{\\r}"))


ANIM_SUB_Y = 1000    # 动画段字幕底边的 y：放在动画和圆形人像之间，不压脸


def write_ass(entries, out_path: Path, keywords: list[str], font: str,
              anim: list[tuple[float, float]] = ()) -> None:
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{font},{FONT_SIZE},&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,6,0,2,40,40,{MARGIN_V},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    def pos(s, e):
        mid = (s + e) / 2
        return f"{{\\an2\\pos(540,{ANIM_SUB_Y})}}" if any(a <= mid <= b for a, b in anim) else ""
    rows = [f"Dialogue: 0,{ass_ts(s)},{ass_ts(e)},Default,,0,0,0,,{pos(s, e)}{highlight(t, keywords)}"
            for s, e, t in entries]
    out_path.write_text(head + "\n".join(rows) + "\n", encoding="utf-8")


def build(edl_path: Path, out_path: Path, keywords: list[str] = (), font: str = "PingFang SC",
          anim: list[tuple[float, float]] = ()) -> int:
    edl = json.loads(edl_path.read_text(encoding="utf-8"))
    tr_dir = edl_path.parent / "transcripts"
    # 先把所有保留下来的词换算到成片时间轴上，再统一断句：
    # 这样一句话中间被剪掉几个字（跳切）时，前后两半仍会合成一条字幕。
    # 例外：两段素材之间原本隔得远（换了素材，或中间剪掉了超过 CUT_JOIN_S 秒），字幕在这里强制断开。
    out_words, offset, prev = [], 0.0, None
    for r in edl["ranges"]:
        src, a, b = r["source"], float(r["start"]), float(r["end"])
        far = prev is None or prev[0] != src or a - prev[1] > CUT_JOIN_S
        prev = (src, b)
        first = True
        tr = tr_dir / f"{src}.json"
        if tr.exists():
            # 只取中点落在这一段里的词：被剪掉的词（比如切掉的"呃"）即使边缘擦到也不会进字幕
            for w in json.loads(tr.read_text(encoding="utf-8")).get("words", []):
                if (w.get("type") == "word" and a <= (w["start"] + w["end"]) / 2 <= b
                        and (w.get("text") or "").strip()):
                    out_words.append({**w, "start": max(a, w["start"]) - a + offset,
                                      "end": min(b, w["end"]) - a + offset,
                                      "_cut": far and first})
                    first = False
        else:
            print(f"  没有 {src} 的转写，这一段不加字幕")
        offset += b - a
    entries = []
    for c in chunk(out_words):
        s0, e0 = c[0]["start"], max(c[-1]["end"], c[0]["start"] + MIN_DUR)
        text = join(c).rstrip(TRIM)
        if text:
            entries.append((s0, e0, text))
    entries.sort()
    # 防止相邻字幕重叠
    for i in range(len(entries) - 1):
        s, e, t = entries[i]
        if e > entries[i + 1][0]:
            entries[i] = (s, max(s + 0.05, entries[i + 1][0]), t)
    lines = []
    for i, (s, e, t) in enumerate(entries, 1):
        lines += [str(i), f"{ts(s)} --> {ts(e)}", t, ""]
    out_path.write_text("\n".join(lines), encoding="utf-8")
    write_ass(entries, out_path.with_suffix(".ass"), list(keywords), font, list(anim))
    return len(entries)


def main() -> None:
    ap = argparse.ArgumentParser(description="按 EDL 生成中文字幕")
    ap.add_argument("edl", type=Path)
    ap.add_argument("-o", "--out", type=Path, default=None)
    ap.add_argument("--kw", default="", help="要高亮的关键词，逗号分隔")
    ap.add_argument("--anim", default="", help="动画段（成片时间），如 24.1-31.5,40-45；这些段的字幕移到圆形人像上方")
    ap.add_argument("--font", default="PingFang SC", help="字幕字体（Mac 上默认 PingFang SC）")
    args = ap.parse_args()
    edl = args.edl.resolve()
    out = (args.out or edl.parent / "master.srt").resolve()
    kws = [k.strip() for k in args.kw.replace("，", ",").split(",") if k.strip()]
    anim = [tuple(float(x) for x in seg.split("-")) for seg in args.anim.split(",") if seg.strip()]
    n = build(edl, out, kws, args.font, anim)
    print(f"中文字幕 → {out} 和 {out.with_suffix('.ass')}（{n} 条，关键词 {len(kws)} 个）")


if __name__ == "__main__":
    main()
