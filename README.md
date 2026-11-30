<div align="center">

# GrowthEvo

### The Agent Operating System for Growth

**让客户成为决策的起点，让证据成为进化的依据。**

增长智能体操作系统，将客户洞察、因果决策、业务执行与持续改进连接在同一个工作空间。

[产品理念](#产品理念) · [产品体验](#产品体验) · [核心能力](#核心能力) · [研究证据](#研究证据) · [快速开始](#快速开始)

</div>

<p align="center">
  <img src="docs/assets/product/current/agent.png" alt="GrowthEvo Agent OS 智能体工作台，Nightfall 深色界面" width="100%" />
</p>
<p align="center"><sub>Agent OS · 已归档浏览器实拍 · 示例工作空间（截图对应提交见下方来源）</sub></p>

## 产品理念

增长的本质，不是让更多人收到消息，而是创造原本不会发生的价值。

当客户数据、决策模型、执行工具和效果评估分散在不同系统中，团队往往知道发生了什么，却很难回答下一步为什么值得做。GrowthEvo 将这些环节组织成一个连续的工作过程：理解真实客户，选择有依据的行动，在授权范围内执行，用可复核的反馈指导改进。

**Agent OS 负责推进工作，Evolution Engine 负责组织改进；Customer Intelligence 与 Decision Intelligence 为两者提供共同的业务上下文。**

<p align="center">
  <img src="docs/assets/product/growth-system.svg" alt="GrowthEvo 产品工作模型：理解客户、决策、执行与学习" width="100%" />
</p>
<p align="center"><sub>产品工作模型 · 虚线表示须经验证与治理的改进路径，并非自动发布。</sub></p>

## 产品体验

### Customer 360 — 让客户数据成为可以理解的洞察

一位客户不是一行表格，而是一段不断变化的关系。

新版 Customer 360 以客户档案为中心，将身份、授权、行为、人群、实验、决策与触达记录统一呈现。先看到行为趋势、购买价值和数据质量，再进入完整明细。14 个自然日的活动图和 RFM 特征均来自同一服务端计算，不以虚构分数代替实际记录。

<p align="center">
  <img src="docs/assets/product/customer360-review/customer360-desktop.png" alt="新版桌面 Customer 360：客户目录、14 日活动图、RFM 指标和金额完整度" width="100%" />
</p>
<p align="center"><sub>Customer 360 · 桌面 Web 实拍 · API / PostgreSQL · 明确标记的模拟客户</sub></p>

<table>
<tr>
<td width="50%" valign="top">
<h3>行为与价值</h3>
观察每日活动、购买频次与最近购买间隔；按币种呈现已记录金额，明确区分缺失记录与零值。
</td>
<td width="50%" valign="top">
<h3>身份与关系</h3>
统一查找客户、查看授权与当前人群资格，将事件、实验曝光、个体化决策及投递记录放回客户上下文。
</td>
</tr>
</table>

### One workspace, across devices — 同一客户，同一份事实

工作不应被设备分割。桌面为深入分析与复杂运营提供空间，手机为客户查找、洞察阅读与必要的编辑提供清晰的操作路径。

<table>
<tr>
<td width="33%" align="center" valign="top">
<img src="docs/assets/product/customer360-review/customer360-mobile-directory.png" alt="移动 Web 客户目录实拍" width="100%" />
<br /><b>客户目录</b><br /><sub>搜索 · 来源 · 授权</sub>
</td>
<td width="33%" align="center" valign="top">
<img src="docs/assets/product/customer360-review/customer360-mobile-detail.png" alt="移动 Web 客户档案和活动图实拍" width="100%" />
<br /><b>客户洞察</b><br /><sub>独立档案 · 行为图 · 详情导航</sub>
</td>
<td width="33%" align="center" valign="top">
<img src="docs/assets/product/customer360-review/customer360-mobile-demo.png" alt="移动 Web 只读 Demo 客户档案实拍" width="100%" />
<br /><b>演示工作区</b><br /><sub>真实界面 · 明确标记模拟记录</sub>
</td>
</tr>
</table>

Web 与原生 Expo App 共享 Customer 360 API。连接相同服务并使用同一经验证的身份，即可在刷新后读取一致的客户档案；属性与授权更新使用修订号保护，避免跨设备覆盖新的变更。移动端提供目录、七类档案详情、活动图与 RFM、类型化属性编辑及授权维护。

<sub>上图是 390 × 844 的移动浏览器实拍，并非原生 App 截图。原生实现已通过依赖、类型及共享 API 验证，并完成 Android Debug APK 编译；仍需 Android 真机和 iOS 视觉与交互验收。客户档案刷新同步，非推送式实时同步。</sub>

[桌面 Demo 实拍](docs/assets/product/customer360-review/customer360-desktop-demo.png) · [客户模块截图来源](docs/assets/product/customer360-review/capture.json) · [Agent OS 截图来源](docs/assets/product/current/capture.json) · [移动端使用指南](apps/mobile/README.md)

## 核心能力

### 01 / Agent OS — 从意图到行动

**不止于回答，而是推进得到授权的工作。**

从自然语言目标开始，智能体读取增长工作区与聚合人群洞察，打开业务页面、使用站内筛选、准备活动草案并发起审批请求。操作以真实浏览器回执为准，执行轨迹与检查点可持久化并恢复。Web 与原生 App 共用任务目录、进度、恢复和停止接口；查看已保存任务不会自动重放工具。已提交的草案与幂等记录在同一数据库事务中保存，取消不会撤销已发生的写入。任务同步不等于跨端长期聊天记忆。

### 02 / Customer Intelligence — 从信号到理解

**把分散的数据还原为连续的客户上下文。**

Customer 360、确定性身份绑定、行为特征、购买分层与动态人群规则共同构成客户理解层。人群预览依据当前规则，决策时保存特征快照，聚合洞察抑制小样本；授权与人群资格不被混为一谈。

### 03 / Decision Intelligence — 从预测到增量

**谁会购买，与谁会因为干预而购买，是不同的问题。**

不干预（`NO_TREATMENT`）是正式候选动作。在线参考策略在授权、预算与频次输入约束下保留对照机会，记录分配概率，实际曝光独立确认。成熟日志可用于 IPS 对照诊断、交叉拟合 DR Learner 分层 Uplift 影子学习及时间留出评估。

证据不足时不输出效果估计；不把观察性差异或模型预测当作已经证实的生产增量。

### 04 / Evolution Engine — 从反馈到改进

**进化的意义，不是不断更换策略，而是让每一次改变有据可查。**

<table>
<tr>
<td width="50%" valign="top">
<h3>智能体进化</h3>
从真实执行轨迹发现操作策略候选，通过独立任务集进行评测，保留验证与人工授权边界。
</td>
<td width="50%" valign="top">
<h3>增长策略进化</h3>
冻结影子评估报告、登记策略版本，在共同的未来观察集上比较候选规则，形成证据绑定的调查建议。
</td>
</tr>
</table>

<p align="center">
  <img src="docs/assets/product/evidence-loop.svg" alt="证据工作流：记录、影子验证、登记、前瞻比较、改进调查" width="100%" />
</p>
<p align="center"><sub>Evidence before adoption · 已实现的证据工作流，非性能仪表盘。</sub></p>

Champion–Challenger 比较固定 30 天新决策收集期和 7 天结果成熟期，不提供中途效果排名。增长策略诊断与智能体操作策略分别治理，影子候选不自动接管线上分配。

## 让增长成为一项连续的工作

| 业务阶段 | GrowthEvo 中的工作 |
| --- | --- |
| 发现 | 从客户信号和人群洞察定义值得解决的问题 |
| 设计 | 选择人群、素材、优惠、候选动作与约束 |
| 执行 | 由智能体协助形成草案，人工确认，编排事件驱动旅程 |
| 验证 | 核查分组、实际曝光、成熟结果与证据质量 |
| 改进 | 登记证据、比较影子规则、追溯改进建议 |

旅程 Worker 生成待投递记录，独立授权的生产渠道网关负责外部提交与回执。排队不等于发送，提交不等于送达。真实的业务状态比漂亮的成功率更重要。

## 研究证据

增长系统的价值，最终要由明确的评估协议来检验，而不是由模型的自信程度来决定。

<table>
<tr>
<td width="33%" align="center"><h3>13.98M</h3><sub>公开数据源记录</sub></td>
<td width="33%" align="center"><h3>+0.94 pp</h3><sub>整体人群增量访问</sub></td>
<td width="33%" align="center"><h3>+9.38 pp</h3><sub>选定 Top 10% 人群增量访问</sub></td>
</tr>
</table>

Criteo Uplift v2.1 包含 **13,979,592** 条源记录。以上访问增量来自固定训练、验证与最终留出协议，指标为相对不干预的绝对访问概率差，并非 GrowthEvo 客户的实际营收、线上收益或未来效果保证。

[Criteo 评估原始记录](benchmarks/targeting/results/criteo-v2.1-visit-top10/7ac26a5a/README.md) · [Open Bandit Dataset 评估](benchmarks/ope/results/obd-full-all-random-to-bts/7d538cea/README.md)

## 快速开始

### 体验产品 · 无需数据库

```bash
git clone https://github.com/jiaweine/GrowthEvo-Harness.git
cd GrowthEvo-Harness
python -m pip install -e '.[web]'
GROWTHEVO_MODE=demo growthevo-web --host 127.0.0.1 --port 8765
```

打开 [http://127.0.0.1:8765/#customers](http://127.0.0.1:8765/#customers)，即可查看 12 位明确标记的模拟客户、行为图、RFM、授权和关联记录。演示画像为只读；实际业务 API 请求失败时不会回退到模拟数据。

### 运行持久化工作空间

```bash
cp .env.self-host.example .env
# 先填写 GROWTHEVO_POSTGRES_PASSWORD 与 GROWTHEVO_DATABASE_URL
docker compose config --quiet
docker compose up -d --build
curl --fail http://127.0.0.1:8765/api/ready
```

使用 PostgreSQL + API 模式运行客户、运营与证据工作流，配置模型服务后使用 Agent OS。生产环境须配置 OIDC/JWKS、HTTPS 和必要的渠道授权。移动端连接同一 API；生产身份目前支持 HTTPS 下内存中的短期访问令牌，完整原生登录与续期流程仍待完善。

[部署指南](docs/SELF_HOSTING.md) · [移动端运行](apps/mobile/README.md) · [模型接入](docs/llm_provider_runtime.md) · [Agent OS 使用说明](docs/AGENT_OPERATING_SYSTEM.md)

<details>
<summary><strong>设计语言、实现边界与技术文档</strong></summary>

Nightfall 以深海军蓝为底、以青色表达焦点，用一致的信息层级组织任务、客户、证据与权限。桌面和移动端共享产品语义，不要求机械地复制布局。

当前认证作用域隔离不等于完整企业组织 RBAC，部分旧业务对象仍属共享工作空间。原生身份绑定及复杂运营编排仍以桌面为主。完整模型制品注册、真实净利润优化、跨渠道全局预算与频控、新增长策略自动发布及生产回滚尚未接通。影子评估和调查建议不能替代独立因果验证。

- [Nightfall 设计与交互规范](docs/DESIGN_SYSTEM.md)
- [增长运营与执行边界](docs/GROWTH_OPERATIONS.md)
- [技术架构](docs/ARCHITECTURE.md)
- [实现状态、验收边界与完整文档索引](docs/IMPLEMENTATION_STATUS.md)
- [算法规范](docs/ALGORITHM.md) · [Agent OS 执行与规划](docs/AGENT_OPERATING_SYSTEM.md)
- [安全政策](SECURITY.md) · [贡献指南](CONTRIBUTING.md) · [问题与建议](https://github.com/jiaweine/GrowthEvo-Harness/issues)

</details>

---

<div align="center">

**GrowthEvo**

*Understand the customer. Decide with evidence. Act with control. Evolve with purpose.*

让决策有依据，让行动有边界，让改进经得起验证。

</div>
