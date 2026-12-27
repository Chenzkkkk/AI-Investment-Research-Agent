# 知衡 · A 股投资研究工作台

把一只股票加入自选，对照财报和公告，写下你的判断及失效条件。需要更深入的核查时，再让 Agent 调用工具、计算情景并保留证据。知衡在本机运行，支持 OpenAI 和 DeepSeek。没有实盘下单接口。

![知衡工作台，显示带日期的公开行情、日线与复盘入口](docs/workbench-20261228.png)

*截图来自独立空白工作区。示例股票和历史行情仅用于展示功能。*

## 第一次使用

已有 `investment-agent` 环境时，在 Windows 双击 `start_agent.bat`。首次安装请在项目根目录运行以下命令。

```powershell
conda env create -f environment.yml
conda activate investment-agent
if (!(Test-Path -LiteralPath .env)) { Copy-Item -LiteralPath .env.example -Destination .env }
.\start_agent.bat --check
.\start_agent.bat
```

- [工作台](http://127.0.0.1:8501/)提供自选、行情、研究对话、档案、前沿情报和复盘。浏览档案、看公开行情、查看财报与公告均不调用模型。
- [专业工具](http://127.0.0.1:8502/?workspace=财务建模)保留财务建模、联合研究、因子回测、模拟组合和数据源诊断。
- `start_agent.bat --status` 检查本项目服务，`--serve` 只启动服务，`--stop` 停止本次启动的服务。关闭浏览器不会停止已提交的研究。
- 也可使用 `python -m web.launch --open`。已有环境需要补依赖时，先激活项目环境，再运行 `python -m pip install -c requirements-lock.txt -r requirements.txt`。启动脚本支持通过 `INVESTMENT_AGENT_PYTHON` 指定解释器。日常使用无需安装 Node.js。

## 一次研究怎么做

1. **核对标的。** 输入六位 A 股代码，例如 `601138`。检查交易所、报价时间、缓存标记和不复权日线的截止日期。窗口按最近 20、60 或 120 条可得日线计算，首尾收盘涨跌与最大回撤均不含分红、税费和滑点。可选的每分钟刷新仅在当前工作台可见时更新报价。
2. **对照披露。** 点击「财报与公告」，比较同一报告期与上年同期的收入、利润、经营现金流、应收账款和存货，再打开巨潮资讯原文核实。结构化数据可能缺项，公告列表只覆盖有限结果。
3. **提出可推翻的问题。** 选择「研究这只股票」或「带入研究草稿」，检查问题、模型、数据源与预算，点击「开始研究」后才会发起模型请求。输入明确代码、研究期限和最关心的风险会更有用。
4. **查看证据。** 打开报告的「原文与依据」「研究覆盖」或「数据看板」，核查时间、缺口和失败记录。保留草稿时可用剩余预算继续。收藏、导出 PDF 或 Markdown、重新发起复查都在报告页。
5. **写下判断并复盘。** 记录依据、失效条件和下次核查日期。移出自选会保留原笔记。使用「复制给 Codex」可以复制当前标的、所选区间、行情和来源，内容不含账户或复盘笔记。将笔记带入草稿需要单独选择。

可从这样的问题开始。

> 核查工业富联（601138.SH）最近已披露报告期的收入、利润和经营现金流。用上年同期作比较，核对回款和应收变化。请区分披露事实、计算结果、推断与反证，给出可能推翻结论的下一期指标和原文链接。

## 模型和预算

在本机 `.env` 设置 `RESEARCH_PROVIDER=openai`、`OPENAI_MODEL=gpt-6.2-sol` 和 `OPENAI_API_KEY`。也可以在项目根目录的 `API key.txt` 使用 `OPENAI_API_KEY=...` 格式。OpenAI 密钥按进程环境、该文件同名字段、`.env` 的顺序读取。不要把凭证写进源码、问题、截图或 Git。

在「研究设置」里可检测项目可见模型，支持配置 `gpt-6.2-sol`、`gpt-6.3-astra` 与 `gpt-6.2-terra`。可用性取决于当前 API 项目，模型列表可见也不保证有调用额度。Terra 需先检测可见。请求失败时不会自行换模型。切换为 DeepSeek 时使用 `RESEARCH_PROVIDER=deepseek` 和 `DEEPSEEK_API_KEY`。后台情报整理单独读取 `INTELLIGENCE_PROVIDER`。

| 每项研究 | 模型调用上限 | 输入预算（预估 token） | 输出预算（token） |
|---|---:|---:|---:|
| 快速核验 | 5 | 60,000 | 9,000 |
| 标准研究 | 16 | 220,000 | 40,000 |
| 深度研究 | 32 | 520,000 | 90,000 |

同一任务的嵌套研究与审阅共用预算。发请求前预估输入，收到响应后按返回用量校正。恢复任务沿用已消耗的额度。一次追问会创建新任务。实际收费以供应商账单为准，专业数据接口也可能单独计费。

## 命令行

```powershell
python -m investment_agent doctor
python -m investment_agent brief 601138.SH
python -m investment_agent company 601138.SH

# 下方命令会调用付费模型
python -m investment_agent ask "核查 601138.SH 最近一期财报的回款质量和反证" --public-only --budget standard --model gpt-6.2-sol
```

`brief` 查询公开报价、日线和回撤，`company` 查询公开财报和公告入口。两者都不调用模型。公开数据开关为 `ENABLE_PUBLIC_DATA`。妙想、iFinD、Choice 和本地 Kronos 各有独立配置，按需启用。

## 开发和验证

```powershell
python -m pytest tests -q
python scripts/verify_delivery.py
cd web/frontend
npm ci
npm run build
npm test
```

前端测试使用当前 Python 环境、Playwright 和已安装的 Edge 浏览器。它会在回环地址的临时端口启动隔离服务，使用模拟数据和临时数据库。已有 Chrome 时可设置 `TEST_BROWSER_CHANNEL=chrome`。运行中的系统可在项目根目录执行 `python scripts/verify_delivery.py --running` 核查两个端口。

- [架构与维护](docs/architecture.md) · [数据和隐私](docs/data-policy.md) · [本版验收](docs/validation-20261228.md)
- [专业能力与限制](docs/professional-workspace.md) · [运行时技能](docs/runtime-skills.md) · [上游复用与许可](docs/upstream-reuse.md) · [可选 Kronos](docs/kronos.md)
- [前端设计与字体](docs/web-redesign.md) · [OpenAI 工具调用文档](https://developers.openai.com/api/docs/guides/function-calling)

项目由需求驱动，通过 Codex 与 Kimi 迭代开发。K-Dense 方法来源、版本和许可见运行时技能文档及包内原始许可。研究工具会保留重要缺口，模型仍可能误读资料。请按原文复核时点、假设和计算，独立决定是否交易。
