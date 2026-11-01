---
name: evidence-audit
description: 本地检查主张编号、来源编号、日期与推断成立条件。
---

# 证据结构审计

项目原创、固定 Python 校验。inputs 为 {as_of:'YYYY-MM-DD', sources:[{id,url,published}], claims:[{id,text,type,refs,conditions?}]}。

type 只能为 fact / inference / scenario / opinion。refs 为本轮实际来源编号数组；推断和情景必须有 conditions。来源缺日期须保留未知。未来日期不得混入历史截止日。

调用 execute_professional_skill(name='evidence-audit', inputs=...)。结构通过不是事实真实性、来源独立性或语义支持验证。必须逐条回到原文；不可用方法说明自身作为市场事实证据。
