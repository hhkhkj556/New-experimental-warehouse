# API Scout / API 侦察器

轻量级、开源、本地运行的 OpenAI 兼容 API 检测工具。无需第三方 Python 依赖或独立显卡。
A lightweight desktop diagnostic tool for OpenAI-compatible APIs, built with Python and Tkinter.

## 功能 / Features
- 获取、去重、排序 `GET /models` 返回的模型；支持手动输入模型 ID。
- 选择一个或多个模型，依次测试 `POST /chat/completions`。
- 流式 SSE 和普通 JSON 对话测试；流式首个可见文本耗时、总耗时、字符/秒及服务返回的 token 用量。
- DNS、TCP、TLS 直连诊断及系统代理开关，HTTP 状态码提示。
- 中文和英文界面切换，JSON 测试记录导出。
- API 密钥仅保留在会话内，不存盘；默认禁止携带密钥访问远程明文 HTTP，拒绝 HTTP 重定向，保留 TLS 证书校验。

## Windows 快速开始
1. 安装 Python 3.10 或以上版本（[python.org](https://www.python.org/downloads/)），安装时选择 Add Python to PATH，保留 Tcl/Tk。
2. 解压文件，进入 api-scout 文件夹，双击 `启动_API_Scout.bat`。
3. 输入服务商提供的 API 基础地址（通常以 /v1 结尾）和 API Key。不要填完整的 /chat/completions 地址。
4. 点击获取模型，选中一个或多个模型，点击测试。也可以直接手动输入模型 ID。
5. 若 VPN 切换后出现问题，用网络诊断比对系统代理开关前后的结果。

本地 Ollama 兼容地址示例：http://localhost:11434/v1（通常无需密钥）。远程服务应使用 HTTPS。

## macOS / Linux
安装 Python 3.10+ 和 Tkinter（Linux 有些发行版需要安装 python3-tk），运行：
```sh
python3 app.py
```

## 可选：在 Windows 制作独立 EXE
双击 `构建_EXE.bat`。它会下载 PyInstaller，生成 `dist\API-Scout.exe`。这一步需要联网；源码不依赖 PyInstaller。也可自行运行：
```cmd
python -m pip install pyinstaller
python -m PyInstaller --onefile --windowed --name API-Scout app.py
```

## 测试
```sh
python -m unittest discover -s tests -v
```
测试使用本地模拟 HTTP 服务，不收费，不需要真实 API Key。不要在 issue 或提交中附带真实密钥、私有 URL、聊天输出。

## 限制 / Limitations
- 初始版本只支持 OpenAI 兼容的 /models 和 /chat/completions，不支持所有提供商的原生 API、图片生成或 Responses API。
- chars/s 是端到端字符速率，不等于 tokens/s；TTFT 统计首个可见文本片段而非推理 token。
- 系统代理取决于 Python/操作系统能识别的配置；SOCKS、浏览器单独代理以及 VPN 虚拟网卡不一定可通过此开关控制。DNS/TCP/TLS 是直连探测，不自动定位 VPN 故障。
- 实际 API 请求可能收费。测试时使用简短提示词并选择少量模型；程序不会限制提供商生成的 token 数。
- 仍需在真实 Windows 环境和具体 API 服务上验证 GUI、EXE 与兼容性。
- 导出包含模型名称、回复和性能指标。分享前检查其中是否包含私密数据。

## License
MIT. Contributions, reproducible bug reports and real-world compatibility feedback are welcome.
