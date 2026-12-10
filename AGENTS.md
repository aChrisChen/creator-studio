# Creator Studio

个人 IP 短视频工作区：抖音为主，B 站为辅，主要是中文口播。

剪辑和动画用 video-use skill（第三方，MIT，GitHub: browser-use/video-use）。
它的真文件在 `tools/video-use/`，`.claude/skills/video-use` 是指向它的快捷方式。
**不要修改 `tools/video-use/` 里的任何文件，也不要往里面写东西。**
我们自己的工具在 `tools/` 下（`zh_asr.py` 转写、`zh_srt.py` 字幕、`title_card.py` 标题、`watcher/` 自动剪辑），可以改。
运行 video-use 的 helper 时用它自己的环境：`<本仓库根目录>/tools/video-use/.venv/bin/python <helper 路径>`。

## 文件夹约定

- 每个视频一个文件夹：`videos/<YYYY-MM-DD-主题>/`。这一层只放两样东西：**原片**（原样不动，可能有多段）和**最新成片 `final.mp4`**。
- 多段原片是同一条视频分几次录的：一起转写，按内容挑每句最好的一遍拼起来，不要按文件顺序简单首尾相接。
- 其余所有东西（转写、EDL、字幕、动画、`project.md`、旧版本）都放在 `edit/` 里。
- 渲染时成片直接输出到视频文件夹下的 `final.mp4`（不是 `edit/final.mp4`）。
- 返工：重新渲染前，先把现有的 `final.mp4` 移到 `edit/v1.mp4`、`edit/v2.mp4`……（编号递增），不覆盖旧版本。
- `inbox/`：自动模式的入口。视频放进去会被自动移到 `videos/` 下的新文件夹并开始剪（见 `tools/watcher/`）。

## 硬性要求

- 成片一律 9:16 竖屏（1080×1920）。动画也按竖屏尺寸做（Manim 默认是横屏，要单独设置画面尺寸）。
- 有动画时用"上图下人"：动画在画面上半部分（避开顶部约 14%），人在下半部分。
  人脸不要落在画面底部约 30% 的区域，那里会被平台的标题和按钮挡住。
  做法：深色底（#0F172A），动画放在 y=160–880（1080×720）；
  人物用**圆形**画面：从 1080×1920 的画面里裁一个以脸为中心的正方形，缩放到 680×680，用圆形遮罩，
  放在 (200, 940)（圆心 540,1280），外加 6px 半透明白边；前后各 0.2 秒淡入淡出。不要用方形画面。
- 开头标题：每条视频都加。**从第一帧就完整显示，不淡入**（抖音默认用第一帧做封面），持续 5 秒，最后 0.4 秒淡出。
  用 `python3 tools/title_card.py "第一行|第二行" -o edit/title.png --hl <高亮词>` 生成图层，放在头顶上方的空白处，不挡脸。
  标题由你根据内容拟定（短、有问题感或观点），方案里给我看；自动模式下直接用，并写进 project.md。

## 动画的目的

- 动画用来**把概念讲清楚**（比如注意力机制里的 Q、K、V，或者一条资金流向），不是情绪包装。
  不加花字、表情包、关键词闪烁这类装饰。
- 做动画前，先用几句话写出讲解分镜（分几步、先出现什么、用什么比喻），在方案里给我看。

## 转写：用本地中文模型

- **不使用 ElevenLabs，不要向我要 API key，也不要创建 .env。** video-use 的 SKILL.md 里检查 `ELEVENLABS_API_KEY` 的那一步跳过。
- 盘点素材后，先在本仓库根目录（本文件所在目录）运行：
  `uv run tools/zh_asr.py <视频文件夹>`
  它用本地 FunASR Paraformer 模型转写，按 Scribe 的格式写到 `edit/transcripts/<视频名>.json`。
  video-use 的 `transcribe.py` / `transcribe_batch.py` 看到缓存就会跳过，不会调用 ElevenLabs。之后照常运行 `pack_transcripts.py`。
- 本地模型可能漏掉"嗯""啊"之类的语气词，时间戳也可能有偏差。判断口误和停顿时，结合 `timeline_view` 的波形图，不要只看文字；切点照常留 30–200ms 余量。
- 转写里的错别字和专有名词可以修正，但不要改写我说的内容。

## 字幕：用中文字幕脚本

- 不要用 `render.py --build-subtitles`（它是英文的两词大写样式）。
- 写好 `edit/edl.json` 后运行：`python3 <本仓库根目录>/tools/zh_srt.py edit/edl.json --kw 关键词1,关键词2`，
  生成 `edit/master.srt` 和 `edit/master.ass`（按标点和停顿断句，每条不超过 12 个字，84px 粗体，关键词金色放大到 96px）。
- 关键词：挑撑起观点的词（核心概念、关键数字、人名），全片 5–8 个，同一条字幕最多一个。方案里列出来给我看。
- 渲染时 render.py 加 `--no-subtitles`，再用 ffmpeg 的 `ass=edit/master.ass` 滤镜烧录（和标题、动画合成在同一步）。渲染后截几帧检查中文和高亮是否正常。
- 动画里的中文用系统自带字体 PingFang SC。

## 工作方式

- 默认先出方案，等我确认后再剪（这是 video-use 本身的做法）。
- 例外：自动模式（从 `inbox/` 触发，提示词见 `tools/watcher/auto_prompt.md`）不等确认，直接剪完，把所有判断和"待确认"事项写进 `edit/project.md`。
- 同一类问题我纠正过两次以上，就提议把它写进本文件。

## 我的偏好（随时补充）

- 暂无。
