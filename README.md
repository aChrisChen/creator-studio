# Creator Studio

用 AI agent 剪中文口播短视频的工作区：手机录完，把视频交给 Claude Code，拿回一条带字幕、开头标题和讲解动画的竖屏成片。

An AI-agent workspace for editing Chinese talking-head short videos (Douyin / Bilibili, 9:16).

## 它做什么

- **去停顿、去口误**：按逐字转写剪辑，同一句说了几遍保留最后完整的一遍，压缩长停顿，去掉"呃"之类的语气词。
- **本地中文转写**：用阿里开源的 FunASR Paraformer 在本机转写，免费，音频不上传。
- **中文字幕**：按标点和停顿断句，每条不超过 14 个字。
- **开头标题**：从第一帧就显示（抖音默认用第一帧做封面），持续 5 秒。
- **讲解动画**：复杂概念配动画，动画时画面切换成"上图下人"。
- **两种模式**：手动模式先出方案、确认后再剪；自动模式把视频丢进 `inbox/` 就直接剪完。

## 工作原理

```
原片 ──► tools/zh_asr.py ──► edit/transcripts/*.json（Scribe 格式）
              （本地中文转写）            │
                                          ▼
                        video-use skill：读文字稿、定剪辑点、做动画、渲染
                                          │
          tools/zh_srt.py（中文字幕）、tools/title_card.py（开头标题）
                                          │
                                          ▼
                                 edit/final.mp4（1080×1920）
```

剪辑核心是 [video-use](https://github.com/browser-use/video-use)（MIT）：AI 不逐帧看视频，而是读逐字转写，只在需要做判断时看画面截图和声音波形。
video-use 默认用收费的 ElevenLabs 转写；本项目先用本地模型生成同样格式的转写缓存，video-use 发现缓存就不会调用 ElevenLabs，因此**不需要修改 video-use 的任何代码**。

## 目录结构

```
creator-studio/
├── AGENTS.md              剪辑规则（Claude Code 和 Codex 都会读）
├── README.md
├── setup.sh               安装 / 更新 / 回退
├── .claude/skills/
│   └── video-use  →  ../../tools/video-use（快捷方式）
├── tools/
│   ├── zh_asr.py          本地中文转写（FunASR Paraformer）
│   ├── zh_srt.py          中文字幕
│   ├── title_card.py      开头标题图层
│   ├── watcher/           inbox 自动剪辑（macOS launchd）
│   └── video-use/         第三方，由 setup.sh 下载，不进 Git
├── inbox/                 自动模式入口（内容不进 Git）
└── videos/                一个视频一个文件夹（内容不进 Git）
    └── <日期-主题>/
        ├── IMG_xxxx.MOV   原片
        └── edit/
            ├── final.mp4  最新成片（旧版本保留为 v1.mp4、v2.mp4…）
            ├── project.md 每一版剪了什么、为什么
            └── …          转写、EDL、字幕、动画等中间文件
```

## 安装（macOS，Apple Silicon）

前提：[Homebrew](https://brew.sh)、已登录的 [Claude Code](https://claude.com/claude-code)。

```bash
cd creator-studio
bash setup.sh
```

`setup.sh` 会安装 ffmpeg、uv、Node.js，下载 video-use 到 `tools/video-use`，建好 skill 快捷方式，并下载本地中文语音模型（约 1GB，存在 `~/.cache/modelscope`）。

| 命令 | 作用 |
| --- | --- |
| `bash setup.sh` | 第一次安装（换电脑后也用它） |
| `bash setup.sh update` | 把 video-use 更新到最新版 |
| `bash setup.sh rollback` | 退回到上一次更新前的版本 |

## 使用

### 手动模式：先出方案，确认后再剪

```bash
mkdir -p videos/2026-12-09-主题
# 把原片放进这个文件夹
cd videos/2026-12-09-主题
claude
> 剪成抖音口播
```

Claude 会先给出剪辑方案（剪哪里、标题、动画分镜），你确认后才开始剪。不满意就直接说哪里要改，它会出下一版。

### 自动模式：放进 inbox 就开始剪

```bash
bash tools/watcher/install.sh             # 安装一次
bash tools/watcher/install.sh uninstall   # 卸载
```

之后把视频放进 `inbox/`：程序等文件拷完，把它移到 `videos/` 下的新文件夹，在后台用 `claude -p` 剪完，开始和结束时都会弹系统通知。自动模式不等确认，所有判断和"待确认"事项写在 `edit/project.md` 里。日志在 `tools/watcher/logs/`。

## 规则

所有剪辑规则都在 [AGENTS.md](AGENTS.md)：竖屏尺寸、上图下人的布局、标题样式、字幕、动画的目的、转写方式。
同一类问题纠正过两次以上，就把它写进 AGENTS.md，让以后的剪辑自动遵守。

## 已知限制

- 本地转写可能漏掉"嗯""啊"等语气词；中英混说的技术词可能识别错，需要在字幕里修正。
- video-use 是按英文内容设计的，中文字幕和字体由本项目的工具和规则补上。
- 自动模式在后台运行。如果项目放在"文稿"这类受 macOS 保护的文件夹里，可能需要给 `/bin/bash` 开"完全磁盘访问权限"。

## 计划

- [ ] 发布：成片批准后自动上传 B 站（先 B 站，后抖音）
- [ ] 讲解动画库：做好的动画沉淀下来复用
- [ ] 口播"体检"：语速、停顿、音高起伏报告
- [ ] 远程处理：Mac mini 加 Telegram 发视频

## 致谢

- [video-use](https://github.com/browser-use/video-use)（MIT）：对话式剪辑的核心
- [FunASR](https://github.com/modelscope/FunASR)：Paraformer 中文语音识别
- [jieba](https://github.com/fxsjy/jieba)：中文分词
