**简体中文** | [English](README.en.md) | [日本語](README.ja.md)

<p align="center"><img src="launcher/icon_512.png" width="140" alt="审美裁判"></p>

<h1 align="center">审美裁判 · Aesthetic Judge</h1>

<p align="center">一个<b>不拍马屁</b>的本地图片审美评审工具：喂一张图，给出能多细就多细的优缺点分析，并且会慢慢学会你的口味。</p>

<p align="center"><img src="docs/screenshot_result.png" alt="评审结果界面"></p>

## 它能做什么

- **两种深度**
  - **简略**：十几秒，抓 3~6 个最关键的问题和 1~3 个真实优点。
  - **详细**：先客观观察画面 → 构图 / 色彩 / 光影 / 造型结构 / 细节质感 / 技术完成度 / 风格原创 / 表达感染力 8 个维度逐一深挖 → 把图切成 2×2 放大做局部检查 → **反谄媚审核员**逐条核实、驳回不成立的评语、修正被淡化的严重度、补上遗漏，最后给分。
- **两种引擎，一键切换**
  - **本地离线**：Ollama + 任意支持看图的模型（推荐 27B 级别，如 Qwen 系列视觉模型），免费、图片不出本机。
  - **DeepSeek API**：OpenAI 兼容接口，默认 `https://api.deepseek.com` + `deepseek-flash`，也可以换成任意兼容的接口地址和视觉模型。
- **喂图方式**：拖入、Ctrl+V 粘贴、图片网址 / 网页地址（自动取主图）、整个文件夹批量导入。
- **学你的口味**：给图打分、在「二选一训练」里凭直觉点更好的那张，系统就训练一个个人口味模型，越用越懂你（见下文）。

## 怎么防谄媚

AI 评图最大的问题是“什么都夸”。这里用了多层约束：

1. **盲评**：模型只看图，不知道作者是谁，也不知道你期待什么。
2. **锚定量表**：5 分 = 网上随处可见的普通水平，大多数图应在 4~6 分；给 7 分以上必须说清楚凭什么。
3. **证据规则**：每条优点必须写出画面位置和可验证的证据，没有证据的自动划掉；内容其实是缺点的“优点”也会被划掉。
4. **措辞检测**：“完美、惊艳、大师级”之类空洞夸赞词会被标出；用“略微、稍有”去淡化中等以上问题也会被标出。
5. **独立终审**（详细模式）：另一轮专门挑前面评语的毛病，也会驳回为显得严格而虚构的问题。
6. **分数一致性检查**：有“致命”问题却给高分、裁判分比数值锚点高出 2 分以上，都会报警。
7. **谄媚风险指数**：以上信号汇总成 0~100，显示在结果顶部。
8. **对你也不讨好**：你的偏好只影响权重和改进顺序，不能让它隐瞒缺点或抬分；裁判和你之间的系统偏差单独显示为“校准后分数”，而不是让裁判去迎合你。

## “学习你的口味”是怎么做的

用的是偏好学习（RLHF 里训练奖励模型那一步），不是微调大模型：

- 每张图算 CLIP ViT-L/14 向量 + LAION 美学预测器分数，作为大众基线。
- 你的打分用回归、二选一用 Bradley-Terry 偏好损失，在 CLIP 向量上训练一个线性的**个人口味头**。二选一页会主动挑模型最拿不准的两张给你。
- 每次训练用交叉验证报告效果，并和“只用大众分”的基线对比，学没学到一看就知道。
- 你对单条评语点“不同意”或写补充，会作为“口味记忆”，在评相似的图时提供给裁判。

## 安装（Windows 10/11）

需要：Python 3.10~3.12、NVIDIA 显卡（推荐；没有也能用 CPU 跑数值打分）、Edge WebView2 运行时（Win10/11 一般自带）。

```powershell
git clone https://github.com/regdiliKUN/aesthetic-judge.git
cd aesthetic-judge
powershell -ExecutionPolicy Bypass -File setup.ps1          # 建虚拟环境、装依赖（没有 N 卡加 -Cpu）
powershell -ExecutionPolicy Bypass -File build.ps1 -Shortcut # 编译桌面程序并在桌面建快捷方式
```

然后双击桌面的「审美裁判」。首次启动会自动下载 CLIP 和 LAION 权重（约 1.7GB）。

**本地引擎**：安装 [Ollama](https://ollama.com)，拉一个支持看图的模型，在程序「设置」里填模型名。
**DeepSeek 引擎**：在「设置」里填 API Key（只保存在本机 `config.json`，已被 `.gitignore` 排除），或者设置环境变量 `DEEPSEEK_API_KEY`。

不想编译 exe 的话，也可以直接运行 `.venv\Scripts\python.exe run_server.py`，在浏览器里打开 http://127.0.0.1:7860 使用。

## 项目结构

```
app/          后端：评审流水线、提示词、两种引擎、CLIP 打分与口味学习、SQLite 存储
static/       界面（单页 HTML，无外部依赖，离线可用）
launcher/     桌面程序源码（C# WinForms + WebView2）与图标生成脚本
setup.ps1     安装 Python 环境
build.ps1     编译桌面程序
```

运行时数据都在 `data/`（图库、评语、打分、口味模型），只保存在本机。

## 隐私

- 服务只监听 `127.0.0.1`，不对外开放。
- 本地引擎下，图片完全不出本机；用 DeepSeek 引擎时，图片会发给你配置的接口。
- 网址取图只接受 http/https，拒绝内网地址，并如实标明程序身份；网站拒绝程序下载时，请另存为本地文件再拖进来。

## 致谢

- [OpenCLIP](https://github.com/mlfoundations/open_clip)
- [LAION Improved Aesthetic Predictor](https://github.com/christophschuhmann/improved-aesthetic-predictor)
- [Ollama](https://ollama.com)
- [Microsoft Edge WebView2](https://developer.microsoft.com/microsoft-edge/webview2/)

## 许可

[AGPL-3.0](LICENSE)
