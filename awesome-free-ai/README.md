# Awesome Free AI · 低门槛免费 AI 资源

一份少而精的中文资源清单。只收录提供方有公开免费入口、普通用户容易开始、有明确限制说明的服务。不是广告、邀请码或付费促销合集。

**当前：7 个入口 · 文档核验日期：2026-12-25**

这里的“低门槛”指免费路径通常无需预付费或购买会员，不等于免注册、免地区资格验证、无限量。所有条目均根据官网或官方文档整理，尚未使用新账号逐一完成注册或实测；实际资格和额度以账号显示为准。

## 快速选择

| 入口 | 主要用途 | 入门门槛 | 免费路径与限制 |
| --- | --- | --- | --- |
| [DeepSeek 官方聊天](https://www.deepseek.com/) | 直接聊天 | 账号（按页面要求） | 官方 App 公布免费使用；服务可用性和限流以实际页面为准，不等于 API 免费 |
| [OpenRouter 免费模型](https://openrouter.ai/collections/free-models) | 免费模型 API、网页体验 | OpenRouter 账号 | 选择 `:free` 模型通常无需购买额度；免费档上限 50 次请求/日、20 次/分钟 |
| [GroqCloud](https://console.groq.com/) | 快速模型 API | Groq 账号及 API Key | Free 档存在，模型各有请求及 Token 限制；只有升级付费档才需要设置账单支付方式 |
| [Hugging Face ZeroGPU Spaces](https://huggingface.co/spaces) | 体验现成图像、模型及其他 AI 演示 | Hugging Face 账号（部分体验可能需登录） | 现成 ZeroGPU 演示可免费使用，按配额与队列运行；不是无限 GPU 服务器 |
| [Google Colab](https://colab.research.google.com/) | 免费交互式 Python Notebook、GPU/TPU 实验 | Google 账号 | 免费资源动态分配，GPU 不保证供应；禁止以免费运行时规避使用限制 |
| [AI Horde](https://aihorde.net/register) | 志愿者算力支持的图片与文本生成 | 可用昵称匿名注册，无需绑卡 | 免费生成；排队与供应不固定，匿名 Key 丢失无法找回 |
| [Cloudflare Workers AI](https://developers.cloudflare.com/workers-ai/platform/pricing/) | 云端模型推理 API | 免费 Workers 账号，无需信用卡 | 每日 10,000 Neurons 免费额度；部分模型需付费方式，超额免费请求停止 |

## 官方依据和怎么开始

### 1. DeepSeek 官方聊天 · 最省事

- 入口： [DeepSeek 官网](https://www.deepseek.com/) ，使用官网链接进入官方聊天或下载官方 App。
- 用途：直接提问、日常聊天，不需要编程。
- 官方依据：[DeepSeek App 公告](https://deepseek.com/en/news/deepseek-app/)（2025-01-15 公布免费 App；本次检索核验，未独立验证当前账号额度）。
- 不要混淆 DeepSeek 聊天入口和独立 API 的计费规则。

### 2. OpenRouter · 免费 API 首选

- 入口：[官方免费模型清单](https://openrouter.ai/collections/free-models)。
- 登录后选择模型名以 `:free` 结尾的免费变体；需要 API 时创建自己的 Key。
- 核验时，未购买额度的免费变体上限是每天 50 次、每分钟 20 次请求；失败请求也可能计入限制。
- 其他标价为零的模型有可能要求先充值，不能仅凭“$0”判断无需付费。
- 官方依据：[免费模型条款及限额说明](https://openrouter.ai/collections/free-models)。

### 3. GroqCloud · 快速推理

- 入口：[Groq Console](https://console.groq.com/)。
- 注册后在控制台查看支持的模型与当前 Free 档额度；创建 API Key 即可测试。
- 不承诺具体模型永久免费或固定 Token 数。
- 官方依据：[Rate Limits](https://console.groq.com/docs/rate-limits)、[Billing FAQs](https://console.groq.com/docs/billing-faqs)。

### 4. Hugging Face ZeroGPU · 不买显卡也能体验演示

- 入口：[Spaces](https://huggingface.co/spaces)，选择标注 ZeroGPU 的公开 Demo。
- 直接尝试 Demo，不必自己安装模型和 CUDA。免费使用现成 ZeroGPU Spaces 有队列、配额及服务可用性限制。
- 可下载、使用或重新部署的模型需分别核对授权；不要把可体验 Demo 和租用独立 GPU 混为一谈。
- 官方依据：[ZeroGPU 文档](https://huggingface.co/docs/hub/main/spaces-zerogpu)。

### 5. Google Colab · 免费 GPU 实验入口

- 入口：[Colab](https://colab.research.google.com/)。
- 新建 Notebook，根据可用性选择硬件加速器；在 Notebook 内执行合法且合规的学习、测试代码。
- 免费 GPU 类型、时长、可用量不固定；不承诺可以长时间挂后台、用 SSH、把免费运行时作为常驻 Web 服务或以 Web UI 为主要交互方式进行内容生成。
- 官方依据：[Colab FAQ](https://research.google.com/colaboratory/faq.html)。

### 6. AI Horde · 志愿者分布式推理

- 入口：[注册 API Key](https://aihorde.net/register)。官方支持仅填昵称创建匿名账户，无需登录支付服务；建议妥善保存随机生成的 Key，匿名账户遗失 Key 无法找回。
- 用途：通过社区计算资源生成图片或文本。等待时间与资源可用性受社区供给影响，不提供独享云 GPU。
- 官方明确说明该社区的 AI 生成服务免费；第三方客户端可能有不同收费方式，注意区分。
- 官方依据：[AI Horde 注册及免费说明](https://aihorde.net/register)。

### 7. Cloudflare Workers AI · 免费推理额度

- 入口：[Workers AI](https://developers.cloudflare.com/workers-ai/)；创建 Cloudflare 免费账号后按照官方文档调用模型。
- 官方定价文档截至核验日列出每日 10,000 Neurons 免费量，按模型消耗不同算力单位，并非每日 10,000 Token。免费档超额停止请求，配额每日 UTC 零点重置。
- 部分高级模型需要付费账单或预付额度；只选择免费档可用的模型，不开通付费计划。实际账号可用性以控制台为准。
- 官方依据：[Workers 免费注册说明](https://www.cloudflare.com/products/workers/)、[Workers AI 价格与额度](https://developers.cloudflare.com/workers-ai/platform/pricing/)。

## 收录标准

- 只使用提供方官方入口及官方政策链接；不收录来源不明的转发 API、共享密钥、破解会员、邀请码、诱导充值或绕过地区/账号限制的方法。
- 若免费入口要求付费、信用卡预授权、购买会员、邀请或特殊资质，除非有明确的零成本可替代路径，否则不加入本清单。
- 免费额度可随时调整；账号、地区、年龄等可用性限制按提供方规定，不保证任何地区、任何用户均能成功注册。
- 不收录拿到需要付费的试用券才可用的项目，也不把“开源、需自购硬件”误写为免费云 GPU。
- 不提交 API Key、真实账户数据或个人隐私。免费服务同样可能有数据使用条款，勿上传机密资料。

欢迎用 Issue 或 PR 提出更新，请附官方链接、免费条件、是否需绑定支付方式及验证日期。详见 [贡献指南](CONTRIBUTING.md)。
