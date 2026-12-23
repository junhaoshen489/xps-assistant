# XPS 谱图助手

GitHub Pages 默认连接访问者本机的 Ollama。从主机生成的邀请链接打开时，图片和问题经 Cloudflare HTTPS 隧道传到管理员的笔记本。每人单独使用一个访问码。页面会将最近三轮对话随新问题发送给主机。

## Windows 主机启动

1. 保持已成功识图的 Ollama 服务运行，确认模型名为 `qwen2.5vl:3b`。
2. 安装 Python 3.11 或更新版本（含 Windows Python Launcher），以及 cloudflared。可以在 PowerShell 运行以下命令，再新开终端：
   ```powershell
   winget install --id Python.Python.3.12 -e
   winget install --id Cloudflare.cloudflared -e
   ```
3. 下载本仓库 ZIP，解压全部文件，双击 `start.cmd`。首次需要联网安装 Python 依赖。保持窗口打开，等待显示 `Share this page:`。
4. 将显示的完整 GitHub Pages 链接和一个个人访问码私下发给同事。访问码在窗口中标为 `User 1` 至 `User 4`。每人分配一个，持码者可以使用该身份。浏览器填码、登录、选择谱图并提问。
5. 关闭主机窗口即可停止远程服务。重启后重新分发新链接和新码。普通 Pages 网址继续用于本机模式。

## 运行与排查

- 网关仅在 127.0.0.1:8765 监听，调用固定的 127.0.0.1:11434。隧道转发到网关。每次推理一个请求，最多三个等待。访客刷新页面会清空浏览器对话，进行中的任务可能仍在运行。
- 远程模式的谱图经过 Cloudflare 和主机处理。测试机保持在线、关闭睡眠。主机应用将每人的最新任务结果暂存在内存中。
- 如果出现 401，请核对当前主机窗口的访问码。503 请检查主机 Ollama。连接失败请确认窗口仍在运行且访问的是本次生成的完整网址。
- 本版使用 Cloudflare Quick Tunnel，适用于演示，网址会变化。启动失败可在 PowerShell 单独运行 `cloudflared tunnel --url http://127.0.0.1:8765` 查看网络或配置报错。
