---
name: market-sizing
description: 有依据的自上而下与自下而上市场规模情景，检查重复计数和口径。
license: MIT
---

# 市场规模与商业化情景

适配 K-Dense 的 market-research-reports；来源版本见上层 upstream-manifest.json，许可见 KDENSE-LICENSE.txt。UPSTREAM.md 保留方法原文；不要求宿主拥有 Codex、联网搜索或 LaTeX 工具。

先明确产品、付费客户、地区、年度、币种、价格基年、计量单位和排除范围。收入、支出、装机存量、年销量不能相加。公司指引和研究假设分别记录。客户发布、意向订单不等于确认收入。

1. 用现有 research_news / search_intelligence 找线索，read_public_source 核查原始披露。
2. 创建来源编号和假设编号。缺少市场定义、分母或价格时先报告缺口，禁止自动套用示例。
3. 从互不重叠分项做 top_down；从客户数×可服务比例×年用量×价格做 bottom_up。
4. 至少两个不同情景，列出服务比例、可获份额、期限和失效条件。执行器为固定本地 Python，无联网和任意代码执行。
5. inputs 完整结构见本方法返回的 input_example（全部为合成示例）。调用 execute_professional_skill(name='market-sizing', inputs=...)。
6. 解释两种方法的差异及敏感性，不平均不相容口径；SOM 是条件情景，不是公司收入预测或目标价。

计算校验仅核对输入结构和声明的口径，不核实来源和假设真实性。对于没有市场规模问题的简短行情任务不要使用。
