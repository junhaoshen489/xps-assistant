# XPS 谱图助手

普通 GitHub Pages 首页使用远程网关。访客打开 https://junhaoshen489.github.io/xps-assistant/ ，输入主机提供的个人访问码即可上传图片并追问。图片经过 ngrok 送到主机处理。需要直接连接访问者自己的 Ollama 时使用 `?mode=local`。

## Windows 主机

1. 保持已能识图的 Ollama 运行，模型名为 `qwen2.5vl:3b`。
2. 安装 Python 3.11 或更新版本（含 py 启动器）和 ngrok，在自己的终端配置 ngrok authtoken。
3. 解压项目并双击 start.cmd，等到显示 Uvicorn 已监听 127.0.0.1:8765。每次启动生成四个独立访问码，分别私下提供给同事。
4. 在另一个终端运行下面的命令，并保持服务和隧道在线。
   ```cmd
   ngrok http 8765 --url https://urethane-doodle-nugget.ngrok-free.dev
   ```
5. 打开 Pages 首页测试登录和图片问答。停止网关会使访问码失效。

如需旧版 Cloudflare 临时入口，可安装 cloudflared 后使用虚拟环境中的 Python 执行 server.py --cloudflare。
