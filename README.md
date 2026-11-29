<div align="center">

# GrowthEvo

### 增长智能体操作系统 · The Agent Operating System for Growth

**理解客户，选择值得做的事，让每一次行动成为下一次决策的证据。**

面向增长与生命周期运营团队，将客户洞察、因果决策研究、受控智能体执行与策略进化连接为一个工作空间。

[产品理念](#产品理念) · [核心能力](#核心能力) · [增长工作流](#增长工作流) · [证据与研究](#证据与研究) · [快速开始](#快速开始)

</div>

<p align="center">
  <img src="docs/assets/product/growth-system.svg" alt="GrowthEvo 产品工作模型：客户洞察、决策智能、智能体执行与证据进化" width="100%" />
</p>
<p align="center"><sub>GrowthEvo 产品工作模型 · 采用改进之前须独立验证与人工治理</sub></p>

<!-- current-product-gallery:start -->

## 真实产品界面

<p align="center"><img src="docs/assets/product/current/agent.png" alt="当前版本 Agent OS 智能体工作台" width="100%" /></p>
<p align="center"><sub>Agent OS · 自然语言任务、工具能力与工作上下文</sub></p>

<table>
<tr><td width="50%"><img src="docs/assets/product/current/customer-360.png" alt="当前版本 Customer 360 客户画像" width="100%" /><b>Customer 360 · 客户目录与完整档案</b></td>
<td width="50%"><img src="docs/assets/product/current/growth-operations.png" alt="当前版本增长运营与证据工作台" width="100%" /><b>Growth Operations · 业务事件与策略证据</b></td></tr>
</table>

<p align="center"><img src="docs/assets/product/current/evolution.png" alt="当前版本自进化中心" width="100%" /></p>
<p align="center"><sub>Evolution Center · 智能体与增长策略改进</sub></p>

<sub>当前代码实际启动 API + PostgreSQL 后由 Chromium 截取；数据为隔离的测试样例，不含真实客户隐私，不代表生产收益。[截图来源与版本](docs/assets/product/current/capture.json)</sub>

<!-- current-product-gallery:end -->

## 产品理念

增长的本质不是增加触达，而是创造原本不会发生的价值。

传统增长工具擅长组织人群、活动和渠道，却往往将判断、执行与效果验证分散在不同系统中。GrowthEvo 从另一种思路出发：让客户信号成为决策的上下文，让智能体在明确的权限内推进工作，让每个重要结果都能回到证据链中。

**Agent OS 是行动的入口，Evolution Engine 是改进的机制，客户与决策智能是两者共同的业务基础。** 三者在同一个产品中协作，却各自保有清晰的权限和证据边界。

## 核心能力

### Agent OS · 从目标到行动

**不止于回答，而是推进工作。**

从一句自然语言任务开始，智能体读取增长工作区和聚合人群洞察，打开业务页面、使用站内筛选、创建经过授权的活动草案并发起审批请求。浏览器操作以实际回执为准，而不是用模型的自述代替结果。

执行轨迹、任务检查点与草案记录可通过 PostgreSQL 持续保存。任务中断后可以恢复，已经发生的操作可以核查；关键操作仍由人掌握。

### Evolution Engine · 让改进可以积累

**更好的策略，不应该只是一次更好的回答。**

GrowthEvo 分别治理两类改进：从智能体真实运行轨迹发现的操作策略候选，以及从增长业务评估中发现的策略诊断与调查建议。前者通过独立任务集评测，后者依赖成熟决策日志和冻结的比较报告。

<table>
<tr>
<td width="50%" valign="top">
<h3>智能体进化</h3>
运行记录、失败模式、候选操作策略与独立离线评测。采用需要额外的可信验证和人工授权。
</td>
<td width="50%" valign="top">
<h3>增长策略进化</h3>
影子学习、版本登记、前瞻比较、证据绑定的调查建议与人工处理记录。不自动更换线上策略。
</td>
</tr>
</table>

<p align="center">
  <img src="docs/assets/product/evidence-loop.svg" alt="增长策略证据流程：记录决策、影子评估、版本登记、前瞻比较、改进调查" width="100%" />
</p>
<p align="center"><sub>已接通的证据工作流 · 流程图并非产品截图或真实效果仪表盘</sub></p>

### Customer Intelligence · 从事件到客户理解

**理解一个客户，而不是孤立地理解一次点击。**

Customer 360 将身份、属性、事件、授权、人群资格、实验分配、决策与投递反馈汇集到客户档案。运营团队可以用行为窗口、购买分层和动态人群规则理解客户变化，并查看为什么客户符合某项业务条件。

| 能力 | 业务价值 |
| --- | --- |
| Customer 360 | 客户目录、类型化属性、活动时间线与业务历史 |
| Identity Resolution | 确定性身份绑定、撤销与关联事件采集 |
| Feature Engine | 行为特征、购买分层、分币种记录金额与决策时快照 |
| Audience Intelligence | 动态人群、匹配预览及带小样本抑制的聚合洞察 |

### Decision Intelligence · 不把预测等同于增量

**谁更可能购买，与谁会因为行动而购买，是两个不同的问题。**

GrowthEvo 把不干预（`NO_TREATMENT`）作为正式候选动作。在线参考策略保留对照机会，在授权、预算和频次输入约束下记录实际动作概率。决策时保存特征快照，实际曝光单独确认。

证据工作台复用 IPS 与 Cross-Fitted DR Learner 等研究组件，对成熟日志开展诊断、分层 Uplift 影子学习和时间留出评估。支持不足时，不输出没有依据的效果估计。

| 策略证据 | 产品能力 |
| --- | --- |
| 对照诊断 | 分配概率、观察窗口、IPS、ESS 与重叠检查 |
| 影子学习 | 分层动作规则、时间隔离、留出验证 |
| Policy Registry | 服务端评估报告、摘要、版本与审核历史 |
| Champion–Challenger | 相同动作、位置及来源下的前瞻影子规则比较 |

影子规则与现有线上分配策略保持隔离。前瞻比较固定 30 天新决策收集期和 7 天结果成熟期，不提供中途效果排名。诊断不是已证实的生产因果收益，更不是自动晋级许可。

## 增长工作流

一个增长团队可以在 GrowthEvo 中完成从问题定义到证据复盘的连续工作，而不必把每个环节当作孤立的工具。

| 环节 | 在产品中如何完成 |
| --- | --- |
| 01 · 发现 | 从客户信号、聚合人群洞察与增长机会寻找值得解决的问题 |
| 02 · 设计 | 选择目标人群、素材、优惠、候选动作与业务约束 |
| 03 · 执行 | 由智能体协助准备活动草案，人工确认，编排事件驱动旅程 |
| 04 · 验证 | 记录分组、实际曝光、成熟转化与证据质量 |
| 05 · 改进 | 登记评估版本，开展前瞻策略比较，形成可追溯的调查建议 |

旅程 Worker 生成待投递记录，独立授权的生产网关负责外部提交与回执。排队不等于发送，提交不等于送达。GrowthEvo 保留这样的区别，因为真实状态比一张漂亮的成功率报表更重要。

### Nightfall · 为复杂工作而设计

清晰而安静的界面，是产品能力的一部分。Nightfall 用深色底层、克制的青色和明确的信息层级组织目标、任务、状态、证据与权限。桌面工作区服务于复杂操作，响应式 Web 让关键任务与状态在小屏幕上仍然可达。

[设计语言与交互规范](docs/DESIGN_SYSTEM.md)

## 证据与研究

GrowthEvo 的研究基础涵盖异质性处理效应、反事实策略评估、受约束的策略改进及风险控制。研究结果必须与它的评估协议一起理解。

<table>
<tr>
<td width="33%" align="center"><h2>13.98M</h2><sub>Criteo Uplift v2.1 源数据记录</sub></td>
<td width="33%" align="center"><h3>+0.94 pp</h3><sub>整体人群增量访问</sub></td>
<td width="33%" align="center"><h3>+9.38 pp</h3><sub>选定 Top 10% 人群增量访问</sub></td>
</tr>
</table>

该结果来自 Criteo Uplift v2.1 的 **13,979,592** 条源记录，遵循固定训练、验证和最终留出协议。指标为相对不干预的绝对访问概率增量，不是客户实际营收、线上营销效果或未来收益保证。

[查看 Criteo 评估原始记录](benchmarks/targeting/results/criteo-v2.1-visit-top10/7ac26a5a/README.md) · [查看 Open Bandit Dataset 评估](benchmarks/ope/results/obd-full-all-random-to-bts/7d538cea/README.md)

## 快速开始

### 体验产品

```bash
git clone https://github.com/jiaweine/GrowthEvo-Harness.git
cd GrowthEvo-Harness
python -m pip install -e '.[web]'
GROWTHEVO_MODE=demo growthevo-web --host 127.0.0.1 --port 8765
```

打开 [http://127.0.0.1:8765](http://127.0.0.1:8765)，探索 Nightfall。演示工作空间明确标记样例，持久化业务模块需要 PostgreSQL 与 API 模式。

### 运行持久化工作空间

```bash
cp .env.self-host.example .env
# 先填写 GROWTHEVO_POSTGRES_PASSWORD 与 GROWTHEVO_DATABASE_URL
docker compose config --quiet
docker compose up -d --build
curl --fail http://127.0.0.1:8765/api/ready
```

配置模型服务后使用 Agent OS；接入独立评测任务集后验证智能体操作策略。生产对外服务还需 OIDC/JWKS、HTTPS 与必要的渠道授权。

[部署指南](docs/SELF_HOSTING.md) · [模型接入](docs/llm_provider_runtime.md) · [Agent OS 使用说明](docs/AGENT_OPERATING_SYSTEM.md)

<details>
<summary><strong>当前能力边界与技术文档</strong></summary>

GrowthEvo 已提供 PostgreSQL 持久化的客户、运营、决策证据与影子策略治理。认证作用域隔离并非完整企业组织 RBAC，部分旧业务对象仍属共享工作空间。完整模型制品注册、真实净利润优化、跨渠道全局预算与频控、新增长策略自动发布及生产回滚尚未接通。影子评估及调查建议不能替代独立因果验证。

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
