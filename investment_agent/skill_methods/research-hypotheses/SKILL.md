---
name: research-hypotheses
description: 为科技与产业研究列出竞争解释、可观察预测及反证条件。
license: MIT
---

# 竞争假设与可观察反证

适配 K-Dense hypothesis-generation 的方法知识，保留原文 UPSTREAM.md 与 MIT 许可。此处是投资研究工作流适配，不运行科学实验、不对假设自动打分。

区分观察、问题、候选解释、预测和测试。对“AI需求带来增长”一类命题，同时考虑渠道库存、价格变化、客户集中或提前备货等合理替代解释；不要为了数量捏造竞争解释。

为每个解释写：支持的原始证据、反对的证据、尚未知信息、可测量指标、观察期限、使判断失效的条件。涨价与收入同时变化不能单独证明因果；产品能力演示不能证明规模交付。

execute_professional_skill(name='research-hypotheses', inputs={query, code?, name?, as_of?}) 通过现有情报与官方来源查询返回证据。查不到保持 missing，不宣称假设已证伪。必要时使用 read_public_source 补查正文。最终保留已知、推断和待验证三个层次。
