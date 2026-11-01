# 知衡 · AI Investment Research Agent

**穿过噪声，看见价值。** 一个面向中国市场各行业的本地投资研究工作台。

![知衡浅色首页](docs/preview.jpg)

提出公司、行业或科技问题，Agent 按需查资料、调用专业方法，以 Python 计算财务与估值，保留原文、反证与未完成项。支持研究对话、后台任务、报告收藏、PDF / Markdown 导出和前沿情报。

2026-11-01：独立 React 前端、浅深双主题、GSAP 动效与科技研究专题；18 项注册专业方法；新增财报业务原文补读、开源市场规模情景、竞争假设与证据结构审计。GPT 可作为**情报专用的可选模型**，股票研究默认仍由 DeepSeek 驱动。

## 运行效果

截图来自本仓库构建与单独复核的公开科技案例，没有个人研究记录。主视觉为原创生成的概念作品，不代表真实办公场所或公司设施。案例有明确日期，不是实时投资推荐。

### 双主题与研究专题

![知衡深色首页](docs/preview-dark.jpg)

![科技研究手记：从算力与资本到商业兑现](docs/technology-study.jpg)

### 从问题到证据

![研究工作区](docs/research-workspace.jpg)

### 工业富联公开研究节选

真实案例取得财报、历史日线、估值情景和官方披露。补读业务原文后，区分公司披露的出货进展、收入增速与仍未取得的独立收入金额，保留现金流、客户集中和收入确认的未知。

![工业富联公开研究节选](docs/investment-report.jpg)

### 日期、口径与数据看板

![本次研究保存的日线与年度财务](docs/market-dashboard.jpg)

新版展示保存的价格与财务；“完整交互图表”保留原有 K 线、均线、公司对比与明细工具。公开案例仅分发有限观测与复核节选，不分发原始供应商数据包。

### 前沿情报与商业化

![基于公司原始披露的科技产业观察](docs/intelligence-report.jpg)

公司披露、第三方报道和模型推断分别标记。模型更换不会自动增加数据覆盖；没有取得原文、没有权限或没有额度时，都必须保留限制。

## Agent 怎样工作

**界定问题 → 取得证据 → 按需计算 → 检验竞争解释 → 审阅报告 → 保存与复盘。**

- **18 项专业方法**：财报质量、资本配置、三表情景、估值、统计、组合、政策、治理、产业、技术分析与反证等。数据、计算和工作流方法分别标记，工作流有执行不代表已充分核验。
- **技能按需加载**：先查目录与方法，再走已注册的工具接口。不会把全部 SKILL.md 塞进提示词，也不执行下载文档中的任意命令。
- **执行约束**：已有 LangGraph、任务持久化、检查点、停止与恢复；新增任务方法建议、执行记录审计，以及 iFinD 配置失败后的本轮来源阻断。
- **证据边界**：财务与行情由程序计算；引用和日期有结构检查，原文语义与投资判断仍需复核。方法说明不作为市场事实证据。
- **研究历史**：SQLite / DuckDB 与报告留在本机；浏览和导出已有报告不请求模型。原有专业工具保留在 8502。

详见 [技能来源与执行范围](docs/runtime-skills.md)、[实际验收与限制](docs/validation-20261101.md)、[架构](docs/architecture.md)。

## 启动

```powershell
git clone https://github.com/Chenzkkkk/AI-Investment-Research-Agent.git
cd AI-Investment-Research-Agent
conda env create -f environment.yml
conda activate investment-agent
if (!(Test-Path .env)) { Copy-Item .env.example .env }
# 在本地编辑 .env，填写自己的模型凭证
python -m web.launch
```

打开 http://127.0.0.1:8501 。Windows 也可运行 `start_agent.bat`。已有环境时执行 `python -m pip install -r requirements.txt`，不要重复创建或覆盖环境。构建文件随仓库提供，**日常启动不需要 Node.js**。

前端开发：`cd web/frontend` → `npm ci` → `npm run build`。原 Streamlit 入口为 `start_agent_legacy.bat`，需先关闭占用 8501 的新版服务。

### 可选 GPT 情报模型

```dotenv
INTELLIGENCE_PROVIDER=deepseek
OPENAI_API_KEY=
OPENAI_MODEL=gpt-6.1-sol
```

在本地配置有效凭证后，可将 `INTELLIGENCE_PROVIDER` 改为 `openai` 并重启服务。仅影响手动情报研究及后台情报摘要；股票研究保留原 DeepSeek 路线。添加密钥本身不会自动切换模型。使用官方 Responses API、`store=false`，连接或额度失败时明确报错，不静默切换提供方。

**本轮未证明 GPT 优于 DeepSeek：** 同材料对比时 OpenAI 连接超时，DeepSeek 完成。适配与错误路径已测试，GPT 真实生成仍待可用网络与账号验证。[OpenAI 文本生成文档](https://developers.openai.com/api/docs/guides/text)

## 验证

```powershell
python -m pytest tests -q
# 可选：真实数据与模型调用，可能产生供应商费用
python scripts/validate_technology_workflow.py --live
```

真实验收记录区分“通过”“缺配置”“额度／权限阻断”“连接失败”和“未启用”。本轮即时行情入口失败，但历史行情、财报、Python 计算及报告路径成功；不宣称所有来源都可用。详见 [2026-11-01 验收](docs/validation-20261101.md)。

## 开源方法与开发说明

项目由需求驱动，通过 Codex 与 Kimi 迭代开发。Taste Skill 与 GSAP skill 用于前端设计；运行时技能通过本项目接口适配。两个新增开源方法来自 K-Dense，固定版本、保留 MIT 许可，原始方法与适配说明一并提供。

Kassis, T., Agarwal, V., He, Y., Patel, D., & Brueckner, A. M. (2026). *Scientific Agent Skills: A Library of Procedural Knowledge for Research Agents*. [arXiv:2609.00065](https://doi.org/10.48550/arXiv.2609.00065)。已有 TradingAgents-CN 角色方法的许可与实际复用范围见 [上游清单](docs/upstream-reuse.md)。

## 数据与使用边界

默认本机单用户，不连接真实交易执行。公开数据默认启用；妙想、iFinD、Choice 需要各自有效权限，仓库不附带供应商 SDK、账号或付费授权。模型请求使用你配置的服务，可能产生费用。

`.env`、令牌、账户文件、数据库、日志和个人研究不随代码上传。公开案例单独整理，GitHub 发布不会自动托管本机网站。互联网部署仍需另行设计身份认证与用户隔离。详细范围见 [数据政策](docs/data-policy.md)。
