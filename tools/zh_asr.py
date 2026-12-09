# /// script
# requires-python = ">=3.10,<3.13"
# dependencies = [
#   "funasr>=1.1",
#   "modelscope",
#   "torch",
#   "torchaudio",
#   "jieba",
# ]
# ///
"""本地中文转写，替代 video-use 默认的 ElevenLabs Scribe（免费、不联网上传）。

用阿里开源的 FunASR Paraformer 中文模型在本机转写，输出和 Scribe 相同格式的 JSON，
写到 <视频所在文件夹>/edit/transcripts/<视频名>.json。
video-use 的转写步骤发现这个缓存文件已存在，就会跳过、不再调用 ElevenLabs。

用法（在 creator-studio 根目录或任何地方都可以）：
    uv run tools/zh_asr.py <视频文件或视频文件夹> [更多...]
    uv run tools/zh_asr.py videos/2026-12-08-QKV/          # 转写这个文件夹里所有视频
    uv run tools/zh_asr.py --force videos/xxx/IMG_1234.MOV  # 忽略缓存重新转写
    uv run tools/zh_asr.py --download-only                  # 只下载模型（setup.sh 会调用）

第一次运行会下载模型（约 1GB）和依赖，之后都走本地缓存。
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

VIDEO_EXTS = {".mov", ".mp4", ".m4v", ".mkv", ".avi", ".webm", ".mts", ".mxf"}
PUNCT = set("，。！？、；：,.!?;:…—“”\"'（）()《》【】")
CJK = re.compile(r"[㐀-䶿一-鿿豈-﫿]")
TOKEN = re.compile(r"[㐀-䶿一-鿿豈-﫿]|[A-Za-z0-9']+")


# ---------------- 模型 ----------------

MODEL_IDS = {  # FunASR 简称 → ModelScope 上的模型名
    "model": ("paraformer-zh", "speech_seaco_paraformer_large_asr_nat-zh-cn-16k-common-vocab8404-pytorch"),
    "vad_model": ("fsmn-vad", "speech_fsmn_vad_zh-cn-16k-common-pytorch"),
    "punc_model": ("ct-punc", "punc_ct-transformer_cn-en-common-vocab471067-large"),
}


def _local_dir(name: str) -> str | None:
    """已经下载过的模型直接用本地文件夹，不再联网检查。"""
    import os
    roots = [os.environ.get("MODELSCOPE_CACHE"), str(Path.home() / ".cache" / "modelscope")]
    for root in filter(None, roots):
        for cand in (Path(root) / "hub" / "models" / "iic" / name,
                     Path(root) / "models" / f"iic--{name}" / "snapshots" / "master"):
            if (cand / "config.yaml").exists():
                return str(cand.resolve())
    return None


def load_model():
    from funasr import AutoModel
    kwargs = {}
    for key, (alias, name) in MODEL_IDS.items():   # model=中文识别，vad=切分长音频，punc=加标点
        kwargs[key] = _local_dir(name) or alias
    return AutoModel(**kwargs, disable_update=True, log_level="ERROR")


def extract_audio(video: Path, wav: Path) -> None:
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(video), "-vn", "-ac", "1", "-ar", "16000",
         "-c:a", "pcm_s16le", str(wav)],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


# ---------------- FunASR 输出 → Scribe 格式 ----------------

def _char_times(text: str, stamps: list, start_ms: float, end_ms: float) -> list[tuple[float, float]]:
    """给 text 里每个非标点、非空格字符一个 (start, end) 秒。

    Paraformer 对每个 token（一个汉字，或一个英文/数字串）给一个时间戳。
    数量对不上时，退回到按字数把整句时长平均分配。
    """
    tokens = TOKEN.findall(text)
    core = [c for c in text if c not in PUNCT and not c.isspace()]
    out: list[tuple[float, float]] = []
    if stamps and len(tokens) == len(stamps):
        for tok, (s, e) in zip(tokens, stamps):
            for _ in tok:
                out.append((s / 1000.0, e / 1000.0))
    if len(out) != len(core):  # 对不上：平均分配
        n = max(len(core), 1)
        span = (end_ms - start_ms) / 1000.0
        out = [(start_ms / 1000.0 + span * i / n, start_ms / 1000.0 + span * (i + 1) / n)
               for i in range(len(core))]
    return out


def sentence_to_words(text: str, stamps: list, start_ms: float, end_ms: float) -> list[dict]:
    """一句话 → 词级条目（用 jieba 把字合并成词，标点贴在前一个词后面）。"""
    import jieba

    times = _char_times(text, stamps, start_ms, end_ms)
    core_text = "".join(" " if c in PUNCT else c for c in text)   # 标点换成空格，让 jieba 在标点处断开
    words: list[dict] = []
    k = 0  # times 的下标（只计非空格字符）
    for w in jieba.lcut(core_text):
        chars = [c for c in w if not c.isspace()]
        if not chars:
            continue
        seg = times[k:k + len(chars)]
        k += len(chars)
        if not seg:
            continue
        words.append({"text": "".join(chars), "start": round(seg[0][0], 3),
                      "end": round(seg[-1][1], 3), "type": "word", "speaker_id": "speaker_0"})

    # 把标点贴回到它前面那个词
    n_core = 0
    bounds, acc = [], 0
    for w in words:
        acc += len(w["text"])
        bounds.append(acc)
    for c in text:
        if c.isspace():
            continue
        if c in PUNCT:
            idx = next((i for i, b in enumerate(bounds) if b >= n_core), len(words) - 1)
            if words and n_core > 0:
                words[idx]["text"] += c
        else:
            n_core += 1
    return words


def to_scribe(result: dict) -> dict:
    sentences = result.get("sentence_info") or [{
        "text": result.get("text", ""), "timestamp": result.get("timestamp", []),
        "start": (result.get("timestamp") or [[0, 0]])[0][0],
        "end": (result.get("timestamp") or [[0, 0]])[-1][1],
    }]
    words: list[dict] = []
    for s in sentences:
        words.extend(sentence_to_words(s.get("text", ""), s.get("timestamp") or [],
                                       float(s.get("start", 0)), float(s.get("end", 0))))
    # Scribe 在词与词之间放 spacing 条目，video-use 靠它判断停顿
    out: list[dict] = []
    for i, w in enumerate(words):
        if i > 0:
            prev = words[i - 1]
            out.append({"text": " ", "start": prev["end"], "end": max(prev["end"], w["start"]),
                        "type": "spacing", "speaker_id": "speaker_0"})
        out.append(w)
    return {
        "language_code": "zh",
        "language_probability": 1.0,
        "text": "".join(s.get("text", "") for s in sentences),
        "words": out,
        "transcriber": "funasr/paraformer-zh (local)",
    }


# ---------------- 主流程 ----------------

def find_videos(paths: list[Path]) -> list[Path]:
    vids: list[Path] = []
    for p in paths:
        p = p.expanduser().resolve()
        if p.is_dir():
            vids += sorted(f for f in p.iterdir() if f.suffix.lower() in VIDEO_EXTS)
        elif p.suffix.lower() in VIDEO_EXTS:
            vids.append(p)
        else:
            print(f"跳过（不是视频）：{p}")
    return vids


def main() -> None:
    ap = argparse.ArgumentParser(description="本地中文转写（FunASR Paraformer），输出 Scribe 格式")
    ap.add_argument("paths", nargs="*", type=Path, help="视频文件或文件夹")
    ap.add_argument("--edit-dir", type=Path, default=None, help="默认：<视频所在文件夹>/edit")
    ap.add_argument("--force", action="store_true", help="忽略缓存，重新转写")
    ap.add_argument("--download-only", action="store_true", help="只下载模型")
    args = ap.parse_args()

    if args.download_only:
        print("下载 / 检查本地中文语音模型（第一次约 1GB）……", flush=True)
        load_model()
        print("模型已就绪。")
        return
    if not args.paths:
        ap.error("请给出视频文件或文件夹")

    videos = find_videos(args.paths)
    if not videos:
        sys.exit("没有找到视频文件")

    model = None
    for v in videos:
        edit_dir = (args.edit_dir or v.parent / "edit").resolve()
        out = edit_dir / "transcripts" / f"{v.stem}.json"
        if out.exists() and not args.force:
            print(f"已有缓存，跳过：{out}")
            continue
        if model is None:
            print("加载模型……", flush=True)
            model = load_model()
        out.parent.mkdir(parents=True, exist_ok=True)
        t0 = time.time()
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / f"{v.stem}.wav"
            print(f"转写 {v.name} ……", flush=True)
            extract_audio(v, wav)
            res = model.generate(input=str(wav), batch_size_s=300, sentence_timestamp=True)
        payload = to_scribe(res[0] if res else {})
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        n = sum(1 for w in payload["words"] if w["type"] == "word")
        print(f"  完成：{out}（{n} 个词，用时 {time.time() - t0:.1f}s）")


if __name__ == "__main__":
    main()
