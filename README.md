<div align="center">

# GrowthEvo

### The Agent Operating System for Growth

**理解客户 · 因果决策 · 受控执行 · 持续进化**

面向增长团队的智能体操作系统，将客户数据、业务工具与可复核的因果证据连接成一个持续工作的系统。

[快速开始](#快速开始) · [产品体验](#产品体验) · [系统架构](#系统架构) · [实证结果](#实证结果) · [研究基础](#研究基础)

</div>

<p align="center">
  <img src="docs/assets/product/current/agent.png" alt="GrowthEvo Agent OS 工作台，Nightfall 深色界面" width="100%" />
</p>
<p align="center"><sub>Agent OS · 历史浏览器实拍 · 隔离的 PostgreSQL 示例工作空间 · <a href="docs/assets/product/current/capture.json">截图来源与提交</a></sub></p>

## 为什么是 GrowthEvo

增长不只是预测谁会购买，而是判断**谁会因为一次干预而产生额外价值、该采取什么行动，以及如何验证这次行动是否值得**。

GrowthEvo 将理解、决策、执行与学习放在同一个工作空间。智能体推动任务，因果模型提供决策依据，执行系统守住授权边界，进化系统依据独立证据组织改进。不是让模型绕过业务规则，也不是用预测分数代替增量效果。

<p align="center">
  <img src="docs/assets/product/growth-system.svg" alt="增长闭环：客户理解、因果决策、授权执行、验证与治理后改进" width="100%" />
</p>
<p align="center"><sub>产品工作模型 · 虚线表示需要验证与治理的反馈路径，不代表自动发布。</sub></p>

## 快速开始

**体验产品，无需数据库或模型密钥。** 需要 Python 3.11+。

```bash
git clone https://github.com/jiaweine/GrowthEvo-Harness.git
cd GrowthEvo-Harness
python -m pip install -e '.[web]'
GROWTHEVO_MODE=demo growthevo-web --host 127.0.0.1 --port 8765
```

打开 [Customer 360](http://127.0.0.1:8765/#customers) 查看明确标记的模拟客户与只读画像。演示工作区不是生产数据；业务 API 请求失败时不会退回模拟数据。

<details>
<summary><strong>运行持久化工作空间 · PostgreSQL / Docker Compose</strong></summary>

```bash
cp .env.self-host.example .env
# 填写 GROWTHEVO_POSTGRES_PASSWORD 与 GROWTHEVO_DATABASE_URL
docker compose config --quiet
docker compose up -d --build
curl --fail http://127.0.0.1:8765/api/ready
```

配置受支持的模型服务后使用 Agent OS 执行模式；生产环境须配置 OIDC/JWKS、HTTPS 和必要的渠道授权。原生 App 连接同一 API。

[部署指南](docs/SELF_HOSTING.md) · [模型接入](docs/llm_provider_runtime.md) · [移动端运行](apps/mobile/README.md)

</details>

## 产品体验

<table>
<tr>
<td width="50%" valign="top">
<h3>01 · Agent OS</h3>
<b>从目标到行动</b>
<p>自然语言目标、受控工具、执行轨迹、检查点、跨端任务历史。网页操作必须获得真实回执，草案写入须明确授权，停止不会撤销已提交的写入。</p>
<a href="docs/AGENT_OPERATING_SYSTEM.md">执行与规划规范</a>
</td>
<td width="50%" valign="top">
<h3>02 · Customer Intelligence</h3>
<b>从信号到理解</b>
<p>统一客户身份、授权、行为、RFM、动态人群、实验和触达记录。服务端计算特征，保留决策时快照，聚合分析抑制小样本。</p>
<a href="docs/GROWTH_OPERATIONS.md">客户与运营规范</a>
</td>
</tr>
<tr>
<td width="50%" valign="top">
<h3>03 · Decision Intelligence</h3>
<b>从预测到增量</b>
<p>不干预是正式候选动作。交叉拟合 DR CATE、离线策略评估、支持约束与风险控制构成研究内核；在线参考策略记录真实分配概率和独立曝光。</p>
<a href="docs/ALGORITHM.md">因果与策略算法</a>
</td>
<td width="50%" valign="top">
<h3>04 · Evolution Engine</h3>
<b>从反馈到改进</b>
<p>基于真实轨迹提出操作策略候选，在独立任务集评测；增长策略使用冻结影子报告和共同未来观察集。改进建议不自动接管生产策略。</p>
<a href="docs/AGENT_OPERATING_SYSTEM.md">证据治理与自进化</a>
</td>
</tr>
</table>

### Customer 360

一位客户不是一行表格，而是一段不断变化的关系。目录与档案协同展示最近 14 个 UTC 自然日活动、购买频次、最近购买间隔及按币种记录的金额；缺失金额不等于零，观察性行为不等于因果效果。

<p align="center">
  <img src="docs/assets/product/customer360-review/customer360-desktop.png" alt="Customer 360 桌面 Web：客户目录、行为图、RFM、金额完整度" width="100%" />
</p>
<p align="center"><sub>桌面 Web 实拍 · API / PostgreSQL · 明确标记的模拟客户</sub></p>

### One workspace, across devices

Web 和原生 Expo App 共享任务与客户 API。连接同一服务并使用同一已验证身份，任务可跨端查看、恢复或停止；客户变更使用修订号保护。执行中轮询服务端进度，不冒充推送或长期聊天记忆。

<table>
<tr>
<td width="33%" align="center" valign="top">
<img src="docs/assets/product/customer360-review/customer360-mobile-directory.png" alt="移动 Web 客户目录" width="100%" />
<br /><b>客户目录</b><br /><sub>搜索 · 筛选 · 授权</sub>
</td>
<td width="33%" align="center" valign="top">
<img src="docs/assets/product/customer360-review/customer360-mobile-detail.png" alt="移动 Web 客户档案和活动图" width="100%" />
<br /><b>客户洞察</b><br /><sub>档案 · 行为 · 详情</sub>
</td>
<td width="33%" align="center" valign="top">
<img src="docs/assets/product/customer360-review/customer360-mobile-demo.png" alt="移动 Web 只读演示客户档案" width="100%" />
<br /><b>演示工作区</b><br /><sub>模拟记录 · 只读</sub>
</td>
</tr>
</table>

<sub>以上是 390 × 844 移动 Web 实拍，不是原生 App 截图；原生 Android Debug APK 已在 CI 成功编译过，Android 真机及 iOS 视觉、交互仍需独立验收。所有截图均保留原始捕获提交，不宣称与当前分支像素一致。</sub>

[截图来源](docs/assets/product/customer360-review/capture.json) · [桌面 Demo 实拍](docs/assets/product/customer360-review/customer360-desktop-demo.png) · [移动端指南](apps/mobile/README.md)

## 系统架构

```text
                    Web / PWA · Native App
                              │
                      FastAPI · Identity
                              │
          ┌───────────────────┴───────────────────┐
          │                                       │
  Agent OS · Tool Runtime                Growth Operations
  计划 / 受控工具 / 回执                  Customer 360 / 人群 / 旅程
  授权 / 检查点 / 恢复                    实验 / 决策 / 投递记录
          │                                       │
          └───────────────────┬───────────────────┘
                              │
               PostgreSQL · 业务状态 / 审计日志
                              │
              Causal Decision & Evidence Engine
          CATE · OPE · Safe PI · Conformal · CVaR
                              │
               独立评估 / 影子比较 / 人工治理
```

上图为逻辑边界：业务 API 的在线参考决策不等同于研究内核已接管生产分配。

<p align="center">
  <img src="docs/assets/product/evidence-loop.svg" alt="证据闭环：记录、影子验证、登记、前瞻比较、调查改进" width="100%" />
</p>

影子候选的共同观察集为 30 天新决策收集期加 7 天结果成熟期，不提供中途效果排名。旅程 Worker 生成待投递记录；独立授权的渠道网关负责外部提交与回执。排队不等于发送，提交不等于送达。

[运行时架构](docs/ARCHITECTURE.md) · [产品 API](docs/product_surface.md) · [持久化](docs/durable_persistence.md) · [验收边界](docs/IMPLEMENTATION_STATUS.md)

## 实证结果

**可核查的公开数据评估，而非客户生产收益或论文排名。**

<table>
<tr>
<td width="33%" align="center"><h3>13.98M</h3><sub>Criteo 源记录</sub></td>
<td width="33%" align="center"><h3>+0.94 pp</h3><sub>整体人群增量访问</sub></td>
<td width="33%" align="center"><h3>+9.38 pp</h3><sub>选定 Top 10% 人群增量访问</sub></td>
</tr>
</table>

| 锁定实验 | 冻结验证胜出方案 | 最终留出结果 | 可复核证据 |
| --- | --- | --- | --- |
| Criteo Uplift（13,979,592 源记录） | S-Learner / LightGBM | 整体 +0.93791 pp；95% CI [0.89584, 0.97998] pp | [完整记录](benchmarks/targeting/results/criteo-v2.1-visit-top10/7ac26a5a/README.md) |
| Open Bandit Dataset（随机 → BernoulliTS） | IPS | 相对估计误差 9.20045%；支持覆盖 100%；ESS 比率 0.16123 | [完整记录](benchmarks/ope/results/obd-full-all-random-to-bts/7d538cea/README.md) |

Criteo 的指标为相对不干预的**绝对访问概率差**（pp 为百分点），不是收入增长率。OBD 的误差是相对真实 on-policy 参考值的估计误差，不是业务增量或准确率。候选方案仅在验证集选择，胜出方案冻结后才访问独立最终留出。单次胜出不意味着一种算法普遍优于其他方法。

[评估协议与完整结果](docs/REAL_WORLD_BENCHMARKS.md) · [证据准入](docs/EVIDENCE_ACCEPTANCE.md)

## 研究基础

GrowthEvo 结合因果推断、离线强化学习与智能体研究。以下是与现有代码有明确关联的代表性正式发表文献；方法实现、设计借鉴、数据来源和本仓库实证是不同类型的证据。

| 研究方向 | 代表文献 | GrowthEvo 对应 |
| --- | --- | --- |
| 因果推断与异质性 | [Double/debiased machine learning](https://doi.org/10.1111/ectj.12097) · **The Econometrics Journal 2018**；[Metalearners](https://doi.org/10.1073/pnas.1804597116) · **PNAS 2019** | [交叉拟合 DR CATE](growthevo/causal/dr_learner.py)、S/T/X 等评估候选 |
| 因果策略学习 | [Policy Learning With Observational Data](https://doi.org/10.3982/ECTA15732) · **Econometrica 2021** | 约束下的增量决策目标；方法论参考 |
| 离线评估 | [Doubly Robust Policy Evaluation and Learning](https://www.microsoft.com/en-us/research/publication/doubly-robust-policy-evaluation-and-learning-2/) · **ICML 2011**；[Optimal and Adaptive OPE](https://proceedings.mlr.press/v70/wang17a.html) · **ICML 2017** | [DR / SWITCH-DR](growthevo/rl/ope.py) |
| 安全策略改进 | [Safe Policy Improvement with Baseline Bootstrapping](https://proceedings.mlr.press/v97/laroche19a.html) · **ICML 2019**；[Offline constrained policy optimization with safe anchoring](https://doi.org/10.1016/j.neunet.2026.108865) · **Neural Networks 2026** | [支持约束与基线锚定](growthevo/rl/safe_policy_improvement.py)；非原论文复现 |
| 智能体执行与评估 | [ReAct](https://openreview.net/forum?id=WE_vluYUL-X) · **ICLR 2023**；[WebArena](https://proceedings.iclr.cc/paper_files/paper/2024/hash/4410c0711e9154a7a2d26f9b3816d1ef-Abstract-Conference.html) · **ICLR 2024** | [观察—行动—反馈](growthevo/agent_os/operator.py) 与实际浏览器回执；设计借鉴 |
| 反馈与信用分配 | [Reflexion](https://proceedings.neurips.cc/paper_files/paper/2023/hash/1b44b878bb782e6954cd888628510e90-Abstract-Conference.html) · **NeurIPS 2023**；[SOAR](https://aclanthology.org/2026.acl-long.1624/) · **ACL 2026** | [过程奖励](growthevo/rl/process_reward.py)、[轨迹信用](growthevo/training/trajectory.py)；设计借鉴 |
| 增长与预算优化 | [LBM](https://doi.org/10.1145/3774904.3792202)；[DARA](https://doi.org/10.1145/3774904.3792129) · **The Web Conference 2026** | 高层语义规划与数值决策分离；未复现其竞价或训练系统 |

**数据来源另行引用：** [Open Bandit Dataset and Pipeline](https://datasets-benchmarks-proceedings.neurips.cc/paper/2021/hash/33e75ff09dd601bbe69f351039152189-Abstract-round2.html)（NeurIPS 2021 Datasets and Benchmarks Track）；[A Large Scale Benchmark for Uplift Modeling](https://www.adkdd.org/papers/a-large-scale-benchmark-for-uplift-modeling/2018)（AdKDD 2018 Workshop，非 KDD 主会）。

[完整文献与实现映射](docs/FRONTIER_2026.md) · [数学与算法规范](docs/ALGORITHM.md)

## 工程与使用边界

| 已具备 | 仍须验证或完善 |
| --- | --- |
| 受控 Agent 工具、任务检查点、跨端历史、草案幂等 | 长期跨端会话记忆、后台调度、真实模型供应商评测 |
| Customer 360、持久化增长运营、审批、参考决策 | 全企业组织隔离、全渠道预算/频控、真实净利润优化 |
| 独立评估、证据登记、影子比较和调查建议 | 生产策略自动发布、完整制品注册和生产回滚 |
| Web / PWA、原生 App 类型检查与 Android 构建 | 原生 Android / iOS 真机体验、完整原生 OIDC 登录续期 |

完整验证包括 Python 3.11–3.14、真实 Chromium、PostgreSQL、身份隔离、并发压力、移动端构建及供应链证据。具体提交的通过状态以 [GitHub Actions](https://github.com/jiaweine/GrowthEvo-Harness/actions) 为准。

[完整实现状态与文档索引](docs/IMPLEMENTATION_STATUS.md) · [Nightfall 设计规范](docs/DESIGN_SYSTEM.md) · [安全政策](SECURITY.md) · [贡献指南](CONTRIBUTING.md) · [软件引用](CITATION.cff)

---

<div align="center">

**GrowthEvo**

*Understand the customer. Decide with evidence. Act with control. Evolve with purpose.*

让决策有依据，让行动有边界，让改进经得起验证。

</div>
