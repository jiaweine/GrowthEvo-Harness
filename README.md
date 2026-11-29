<div align="center">

# GrowthEvo

### 增长智能体操作系统 · Growth Intelligence & Agent OS

**让增长从经验驱动，走向证据驱动。**

理解客户，判断干预是否值得，协调智能体与业务执行，并从可验证的反馈中持续改进。

[产品能力](#产品能力) · [产品体验](#nightfall-产品体验) · [证据与研究](#证据与研究) · [快速开始](#快速开始)

</div>

<p align="center">
  <img src="docs/assets/product/nightfall-agent.png" alt="GrowthEvo Nightfall 智能体工作台：任务、对话、工具与执行上下文" width="100%" />
</p>
<p align="center"><sub>GrowthEvo · Nightfall — 既有产品浏览器实拍，示例工作空间</sub></p>

## 增长，不止于触达

真正的增长，不是让每一个用户收到更多消息，而是理解什么变化值得促成、什么行动能够创造增量，以及什么时候不打扰才是更好的选择。

GrowthEvo 是面向增长、生命周期运营与实验团队的智能体操作系统。它将 **Customer Intelligence、Decision Intelligence、Agent OS 与 Evolution Engine** 放在同一个产品中：从客户信号出发，形成行动方案，在授权范围内执行，再用证据检验下一次决策。

<p align="center">
  <img src="docs/assets/product/growth-system.svg" alt="GrowthEvo 产品架构：客户洞察、决策智能、智能体与旅程、证据与进化；采用新策略前须独立验证与人工治理" width="100%" />
</p>
<p align="center"><sub>产品工作模型 · 四个相连的能力，虚线表示经验证与治理后才能采用改进的目标闭环</sub></p>

## 产品能力

### 01 — Understand · 认识每一个客户

**从离散事件，到连续的客户上下文。**

Customer 360 将统一身份、用户属性、行为事件、营销授权、人群资格、实验分配、个体化决策与投递反馈汇集到客户档案。

在客户目录中查找、筛选和维护画像；使用行为窗口、RFM 购买特征、动态人群规则识别有意义的变化。决策时保存特征快照，让后续分析知道当时系统实际掌握了什么，而不是用未来的结果重写过去。

- 客户目录、分页检索、类型化属性与授权管理。
- 确定性外部身份绑定、撤销与关联事件采集。
- 行为特征、购买分层、分币种记录金额及动态人群预览。
- 客户活动时间线，以及实验、决策和投递历史。

### 02 — Decide · 选择真正值得采取的行动

**预测谁会购买，与判断谁会因干预而购买，是不同的问题。**

GrowthEvo 将不干预（`NO_TREATMENT`）视为正式候选动作。在线参考策略根据授权、预算和频次输入限制候选动作，保留对照机会，并记录实际分配概率；曝光必须单独确认。

在证据工作台中，可以使用成熟日志进行 IPS 对照诊断，复用交叉拟合 DR Learner 训练分层 Uplift 影子规则，再通过时间留出、概率重叠和有效样本量检查评价候选策略。

当前影子评估不会自动接管线上分配。证据不足时不输出估计，不把相关性、诊断差异或模型预测冒充已经证实的因果收益。

### 03 — Act · 让决策进入真实工作

**智能体不只回答问题，也推进得到授权的工作。**

从自然语言任务开始，Agent OS 可以读取增长工作区和聚合人群洞察，打开相关页面、应用站内筛选、创建经用户授权的活动草案，发起审批请求。实际浏览器操作需要回执，任务检查点与记录可在 PostgreSQL 中保存并恢复。

<table>
<tr>
<td width="50%" valign="top">
<img src="docs/assets/product/readme-opportunity-map.png" alt="增长机会地图" width="100%" />
<h4>Opportunity Map · 发现机会</h4>
把待关注的人群、业务信号和下一步工作放进统一的增长视野。
</td>
<td width="50%" valign="top">
<img src="docs/assets/product/nightfall-campaign-studio.png" alt="活动设计工作台" width="100%" />
<h4>Campaign Studio · 设计行动</h4>
组合目标、受众、候选动作、预算与约束，形成可以讨论和审批的活动草案。
</td>
</tr>
<tr>
<td valign="top">
<img src="docs/assets/product/readme-experiments.png" alt="实验中心" width="100%" />
<h4>Experiments · 检验判断</h4>
稳定分组、显式曝光、成熟观察窗口、描述性区间与样本比例检查。
</td>
<td valign="top">
<img src="docs/assets/product/readme-approvals.png" alt="治理与审批页面" width="100%" />
<h4>Governance · 保留控制权</h4>
在关键动作与策略采用之前，让人知道需要确认什么、依据是什么。
</td>
</tr>
</table>

事件驱动旅程支持素材、优惠、动态人群和延迟步骤。Worker 只生成待投递记录；外部提交和回执由独立授权的生产渠道网关处理。排队不等于发送，提交不等于送达。

<sub>以上截图来自既有浏览器实拍及示例工作空间，展示产品设计与工作方式，不代表真实业务结果；新增模块以当前代码与 API 为准。</sub>

### 04 — Learn · 让每一次反馈成为下一次判断的起点

**进化不是自动更换策略，而是让改进有来源、有证据、有边界。**

<p align="center">
  <img src="docs/assets/product/nightfall-evolution.png" alt="GrowthEvo 自进化中心，展示操作策略候选与评估阶段" width="100%" />
</p>
<p align="center"><sub>自进化中心 · 既有浏览器实拍，界面示例并非实际改善收益</sub></p>

GrowthEvo 将智能体操作策略与增长业务策略分别治理。智能体侧从真实运行轨迹发现受限改进候选，由独立任务集评测；增长侧从成熟决策和前瞻比较报告提取诊断，生成具有来源摘要的调查建议。

<table>
<tr>
<td width="50%" valign="top">
<h4>Shadow Uplift · 影子学习</h4>
复用 DR Learner，在决策时特征上训练分层规则，以成熟时间隔离的留出数据验证。
</td>
<td width="50%" valign="top">
<h4>Policy Registry · 评估版本</h4>
服务端生成并冻结评估报告，保存报告摘要、审核状态和人工处理历史。
</td>
</tr>
<tr>
<td valign="top">
<h4>Champion–Challenger · 前瞻比较</h4>
冻结两份同动作、同位置、同来源的不同影子规则，在共同的未来观察集上进行配对诊断。
</td>
<td valign="top">
<h4>Evolution Center · 持续改进</h4>
根据样本支持、事件来源、效果不确定性和名义成本生成调查建议，等待人工处理与独立验证。
</td>
</tr>
</table>

比较协议固定 30 天新决策收集期和 7 天结果成熟期；不提供中途效果排名。比较结果和进化建议均不授予上线权限。

## Nightfall 产品体验

复杂的工作，需要清晰而安静的界面。Nightfall 以深海军蓝为底、以青色表达焦点，以信息层级组织任务、数据、证据和权限。它不是技术概念的展示墙，而是围绕实际工作设计的操作环境。

<table>
<tr>
<td width="72%" valign="top">
<img src="docs/assets/product/nightfall-dashboard.png" alt="Nightfall 增长驾驶舱桌面界面" width="100%" />
<h4>Desktop · 面向复杂决策</h4>
在一个工作空间里理解增长进展、执行任务与核查证据。
</td>
<td width="28%" valign="top">
<img src="docs/assets/product/nightfall-mobile.png" alt="Nightfall 移动浏览器工作台" width="100%" />
<h4>Mobile · 延续工作</h4>
响应式浏览器体验，重要状态与操作入口保持清晰。
</td>
</tr>
</table>

<sub>既有桌面与移动浏览器实拍。独立 Expo 客户端与 Web 体验分开验证。</sub>

[探索 Nightfall 设计语言](docs/DESIGN_SYSTEM.md)

## 证据与研究

对增长而言，最重要的不是模型给出一个更漂亮的分数，而是结果是否能在明确协议下被复核。

GrowthEvo 的研究组件包含 CATE、反事实策略评估、约束策略改进、风险控制与序贯验证。以下是仓库中可独立查阅的公开数据评估之一：

<table>
<tr>
<td width="33%" align="center"><h2>13.98M</h2><sub>Criteo Uplift v2.1 源数据记录</sub></td>
<td width="33%" align="center"><h2>+0.94 pp</h2><sub>整体人群增量访问</sub></td>
<td width="33%" align="center"><h2>+9.38 pp</h2><sub>选定 Top 10% 人群增量访问</sub></td>
</tr>
</table>

以上来自固定训练、验证和最终留出协议的 Criteo 公开评估，指标是相对不干预的绝对访问概率增量，并非 GrowthEvo 客户的实际营销收益，也不是线上生产策略保证。

[查看 Criteo 评估原始记录](benchmarks/targeting/results/criteo-v2.1-visit-top10/7ac26a5a/README.md) · [查看 Open Bandit Dataset 评估](benchmarks/ope/results/obd-full-all-random-to-bts/7d538cea/README.md)

## 为谁而设计

| 团队 | 在 GrowthEvo 中完成的工作 |
| --- | --- |
| 增长与生命周期团队 | 理解客户、定义人群、设计旅程和可验证的行动 |
| CRM 与运营团队 | 管理素材与优惠、记录授权、协作活动与投递反馈 |
| 实验与数据团队 | 核查分配、曝光、成熟结果和候选策略证据 |
| 业务负责人 | 理解决策依据、审批边界与后续改进方向 |
| AI 产品与研发团队 | 观察真实智能体运行、恢复任务并评估操作策略候选 |

## 快速开始

### 体验产品

```bash
git clone https://github.com/jiaweine/GrowthEvo-Harness.git
cd GrowthEvo-Harness
python -m pip install -e '.[web]'
GROWTHEVO_MODE=demo growthevo-web --host 127.0.0.1 --port 8765
```

打开 [http://127.0.0.1:8765](http://127.0.0.1:8765)，体验 Nightfall。演示工作空间明确标记样例；不把样例当作真实运行或客户收益。

### 运行持久化业务工作台

```bash
cp .env.self-host.example .env
# 先填写 GROWTHEVO_POSTGRES_PASSWORD 与 GROWTHEVO_DATABASE_URL
docker compose config --quiet
docker compose up -d --build
curl --fail http://127.0.0.1:8765/api/ready
```

使用 PostgreSQL + API 模式验证 Customer 360、增长旅程、实验、证据及版本治理。配置模型服务后可使用智能体；配置独立评测任务集后可验证智能体操作策略。生产对外服务还需要 OIDC/JWKS 身份验证、HTTPS 及必要的渠道授权。

[部署指南](docs/SELF_HOSTING.md) · [模型接入](docs/llm_provider_runtime.md) · [Agent OS 使用说明](docs/AGENT_OPERATING_SYSTEM.md)

<details>
<summary><strong>能力边界与技术文档</strong></summary>

当前产品已具备 PostgreSQL 持久化的客户、运营、证据与影子策略治理链路。认证作用域隔离不等于完整企业组织 RBAC；部分旧业务对象仍属共享工作空间。新增长策略的自动发布、完整模型制品注册、真实净利润优化、跨渠道全局预算与频控、生产回滚尚未接通。现有影子诊断并非已验证生产因果模型。

- [增长运营与执行边界](docs/GROWTH_OPERATIONS.md)
- [Nightfall 设计与新增模块协议](docs/DESIGN_SYSTEM.md)
- [技术架构](docs/ARCHITECTURE.md)
- [实现状态与研究组件](docs/IMPLEMENTATION_STATUS.md)
- [安全政策](SECURITY.md) · [贡献指南](CONTRIBUTING.md) · [问题与建议](https://github.com/jiaweine/GrowthEvo-Harness/issues)

</details>

---

<div align="center">

**GrowthEvo**

*Understand the customer. Decide with evidence. Act with control. Evolve with purpose.*

让决策有依据，让行动有边界，让改进经得起验证。

</div>
