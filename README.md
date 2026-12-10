# Creator Studio

用 Claude Code 自动剪中文口播短视频。手机录完，把视频交给它，拿回一条带字幕、开头标题和讲解动画的竖屏成片。

Automated editing of Chinese talking-head short videos (Douyin / Bilibili, 9:16) with Claude Code.

## 功能

- **去停顿、去口误**：同一句说了几遍，保留最后完整的一遍；压缩长停顿，去掉"呃"之类的语气词。
- **本地中文转写**：FunASR Paraformer 在本机运行，免费，不需要任何 API key，音频不上传。
- **中文字幕**：大号粗体，按标点和停顿断句，每条不超过 12 个字；关键词金色放大。
- **开头标题**：第一帧就完整显示（抖音默认用第一帧做封面），持续 5 秒。
- **讲解动画**：复杂概念配动画，画面切换成"上图下人"。
- **口播和 vlog**：口播去口误、配讲解动画；vlog（探店、出行）按画面挑片段、按拍摄时间排序。
- **两种模式**：手动模式先出方案、确认后再剪；自动模式把视频丢进 `inbox/` 就直接剪完。

## 流程

```
原片
 │  tools/zh_asr.py        本地转写，得到逐字时间戳
 ▼
video-use skill            读文字稿，定剪辑点，做动画，渲染
 │  tools/zh_srt.py        中文字幕
 │  tools/title_card.py    开头标题
 ▼
final.mp4（1080×1920）
```

剪辑核心是 [video-use](https://github.com/browser-use/video-use)（MIT）：AI 不逐帧看视频，而是读逐字转写来决定剪哪里，只在需要判断时看截图和声音波形。本项目不改 video-use 的代码，只在它前后加上中文转写、中文字幕和标题。

## 目录

```
creator-studio/
├── AGENTS.md              剪辑规则（Claude Code 和 Codex 都会读）
├── setup.sh               安装 / 更新 / 回退
├── .claude/skills/
│   └── video-use  →  ../../tools/video-use
├── tools/
│   ├── zh_asr.py          本地中文转写
│   ├── zh_srt.py          中文字幕
│   ├── title_card.py      开头标题
│   ├── watcher/           inbox 自动剪辑（macOS launchd）
│   └── video-use/         由 setup.sh 下载，不进 Git
├── inbox/                 自动模式入口
└── videos/                一个视频一个文件夹（视频文件不进 Git）
    └── <日期-主题>/
        ├── IMG_xxxx.MOV   原片（可以有多段）
        ├── final.mp4      最新成片
        └── edit/          中间文件：转写、剪辑表、字幕、动画、
                           project.md（每一版改了什么）、旧版本 v1.mp4、v2.mp4…
```

## 安装（macOS，Apple Silicon）

需要 [Homebrew](https://brew.sh) 和 Claude Code 命令行版（`claude` 命令）。Claude 桌面版不带这个命令；只用手动模式可以不装，自动模式必须装。

```bash
curl -fsSL https://claude.ai/install.sh | bash
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.zshrc && source ~/.zshrc   # 装到 ~/.local/bin，需要加进 PATH
claude --version
claude          # 第一次运行时用 Claude 账号登录，完成后输入 /exit
```


```bash
git clone https://github.com/<你的用户名>/creator-studio.git ~/creator-studio
cd ~/creator-studio
bash setup.sh
```

项目不要放在 Documents、Desktop、Downloads 里（见"已知限制"）。视频、video-use 和语音模型都不在仓库里，换电脑后由 `setup.sh` 重新下载；旧视频需要自己拷过去。

它会安装 ffmpeg、uv、Node.js，下载 video-use，并下载本地中文语音模型（约 1GB，存在 `~/.cache/modelscope`）。

| 命令 | 作用 |
| --- | --- |
| `bash setup.sh` | 第一次安装（换电脑也用它） |
| `bash setup.sh update` | 更新 video-use |
| `bash setup.sh rollback` | 退回上一次更新前的版本 |

## 使用

### 手动模式

```bash
mkdir -p videos/2026-12-09-主题      # 把原片放进去
cd videos/2026-12-09-主题
claude
> 剪成抖音口播
```

Claude 先给方案（剪哪里、标题、动画分镜），确认后才剪。不满意就直接说哪里要改，它会出下一版，旧版本移到 `edit/`。

### 自动模式

```bash
bash tools/watcher/install.sh             # 安装一次
bash tools/watcher/install.sh uninstall   # 暂停
```

当前是开启还是暂停、最近一次剪了什么，写在 `inbox/README.md` 的最上面，开启、暂停、每条开始和结束时都会自动更新。

需要先装好并登录 `claude` 命令（见上面的安装）。后台每次剪辑都调用 `claude -p`，用的是你 Claude 账号的额度。

之后往 `inbox/` 里放：

- **一个视频文件**：剪成一条视频。
- **一个文件夹**：里面的多段原片属于同一条视频（比如分几次录的），一起剪；文件夹名当主题。建议先在别处建好文件夹、放好原片，再整个拖进来。

它会被移到 `videos/` 下的新文件夹并在后台剪完，开始和结束时弹系统通知。自动模式不等确认，所有判断和"待确认"事项写在 `edit/project.md` 的最上面。日志在 `tools/watcher/logs/`。

## 规则

剪辑规则都在 [AGENTS.md](AGENTS.md)。同一类问题纠正过两次以上，就写进去，以后自动遵守。

## 已知限制

- 本地转写可能漏掉"嗯""啊"；中英混说的技术词可能识别错，需要在字幕里修正。
- 字幕时间可能比声音早约 0.1 秒。
- 项目不要放在 Documents、Desktop、Downloads 这些受 macOS 保护的文件夹里，否则后台的自动模式会报 `Operation not permitted`。推荐放在 `~/creator-studio`。

## 计划

- [ ] 成片批准后自动上传 B 站，之后抖音
- [ ] 讲解动画库，做好的动画可复用
- [ ] 口播"体检"：语速、停顿、音高起伏报告
- [ ] 远程处理：Mac mini 加 Telegram 发视频

## 致谢

- [video-use](https://github.com/browser-use/video-use)（MIT）
- [FunASR](https://github.com/modelscope/FunASR)：中文语音识别
- [jieba](https://github.com/fxsjy/jieba)：中文分词
