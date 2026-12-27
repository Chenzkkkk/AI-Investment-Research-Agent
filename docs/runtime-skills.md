# 运行时技能与 harness

## 能力分层

Codex skills 为开发宿主提供操作指南，不能假设投资 Agent 拥有相同的浏览器、shell、图像生成或连接器。运行时只暴露经过注册和参数校验的专业方法，通过 `professional_catalog`、`professional_method`、`execute_professional_skill` 发现、读取和执行。

保留原有 14 项方法，新增 4 项：

| 方法 | 来源与许可 | 实际执行 | 边界 |
| --- | --- | --- | --- |
| market-sizing | K-Dense market-research-reports，MIT | 固定 Python 的双路径市场规模与情景计算 | 必须提供有依据的输入；示例是合成数值；不验证市场估计真实性 |
| research-hypotheses | K-Dense hypothesis-generation，MIT | 现有情报库与官方来源查询，结合竞争假设方法 | 工作流覆盖有限；不自动排名假设，不把相关当因果 |
| filing-business-evidence | 项目新增 | 核对发行人，读取最近两份非摘要财报的有限业务片段 | 公司披露不是独立证实；未命中不等于没有披露 |
| evidence-audit | 项目新增 | 引用编号、日期、主张类型与条件的本地校验 | 结构通过不是语义或事实核实 |

K-Dense 固定提交 `92ace75ac21efe19a620434e0ca4e356081fe807`。许可位于 `investment_agent/skill_methods/KDENSE-LICENSE.txt`，来源记录在 `upstream-manifest.json`。保留方法原文 `UPSTREAM.md`；运行时使用适配后的 `SKILL.md`。市场规模计算器只修改包内 import，不添加联网或动态执行能力；原库其他 CLI、外部宿主工具和 LaTeX 工作流未集成。

来源：[Scientific Agent Skills](https://github.com/K-Dense-AI/scientific-agent-skills)；Kassis et al. (2026), [论文](https://doi.org/10.48550/arXiv.2609.00065)。

## 执行约束

现有 LangGraph 继续承担规划、执行与综合；原有财务公式和研究引擎保留。新增外层契约建议相关技能，记录实际工具、失败编号和重复失败，不要求把工具全部调用一遍。

科技公司深度研究取得财务后会补读业务叙述，防止只看数字表就推断没有商业化披露。iFinD 缺配置或 SDK 时，本轮后续调用阻断；通用缓存、失败去重、预算、检查点与取消机制继续沿用。手动研究按任务选择 OpenAI 或 DeepSeek，后台情报整理独立配置。

测试包含市场规模重复计数、无来源主张、未来证据、缺成立条件、错误引用、来源阻断、输出截断、密钥不回显和调用用量记账。真实案例核对 16 次原有工具调度，并额外实测业务原文补读。市场规模只用合成输入验证计算器，未假造真实 TAM。

## 扩展方式

先核验上游许可与工具要求，再写适配方法和输入契约；注册执行器、加对抗样例、记录来源版本。下载更多 Markdown 不等于增加可执行能力，未适配的 Codex skills 不标记为运行时已安装。
