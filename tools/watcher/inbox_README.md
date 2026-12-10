# inbox：放进来就自动剪

{{STATUS}}

先安装一次自动模式：`bash tools/watcher/install.sh`（需要 `claude` 命令，见项目 README）。

## 怎么放

| 放进来的是 | 结果 |
| --- | --- |
| **一个文件夹**，里面一段或多段原片 | 剪成**一条**视频。多段原片是同一条视频分几次录的，会挑每句最好的一遍拼起来。文件夹名就是主题，比如 `QKV讲解` |
| **一个视频文件**（.mov / .mp4 / .m4v） | 剪成一条视频 |

- 一次录了好几条**不同**的视频：每条各建一个文件夹，或者直接把几个视频文件拖进来。
- 推荐做法：先在桌面建好文件夹，把原片放进去，再把整个文件夹拖进来。
- 拖进来后会被移到 `videos/<日期时间-主题>/`，所以 inbox 会变空，这是正常的。

## 剪完在哪

- 成片：`videos/<日期时间-主题>/final.mp4`
- 剪了什么、哪些需要你确认：同一个文件夹里的 `edit/project.md`，最上面有"待确认"清单
- 开始和结束都会弹系统通知；没剪完就看 `tools/watcher/logs/`

## 注意

- 电脑睡眠时不会剪。醒来后运行 `bash tools/watcher/process_inbox.sh` 补上。
- 这个 README 不会被当成视频，不用移走。它由 `tools/watcher/status.sh` 自动生成，要改说明请改 `tools/watcher/inbox_README.md`。
