# GrowthEvo · Research Foundations and Frontier Map

This is the canonical literature-to-implementation map, covering foundational peer-reviewed work and emerging research. It is not a version history, a claim of reproducing each paper, or a leaderboard. Bibliographic records reviewed on 2026-11-30. Conference main tracks, Findings, dataset tracks, workshops, tutorials and preprints are distinguished; venue names are not substitutes for independent repository evidence.

## Reading and evidence classification

| Relationship | What it means | Evidence required |
| --- | --- | --- |
| Method family implemented | A named estimator or mechanism is present in local code | Source, mathematical contract and tests; not automatic theorem transfer |
| Design reference | Research motivates an architecture, interface or safety rule | Explicit local contract; no paper-performance claim |
| Extension candidate | A method could enter through an existing adapter | New implementation, tests and preregistered independent evaluation before adoption |
| Dataset / benchmark source | Paper identifies external data or evaluation environment | Exact source identity, split, frozen candidate and local evidence |

For maintainers, prefer the publisher or proceedings landing page; retain full title, year and track. Preprints are not promoted to peer-reviewed status without an independently verified record. Use this single bibliography rather than duplicating entire citation tables in each document.

## Peer-reviewed foundations

| Research area | Publication | Relationship to GrowthEvo | Implementation / evidence |
| --- | --- | --- | --- |
| Causal inference | Chernozhukov et al. (2018). [Double/debiased machine learning for treatment and structural parameters](https://doi.org/10.1111/ectj.12097). **The Econometrics Journal**, 21(1), C1–C68. | Orthogonal scores and cross-fitting; related methodology, not a claim that all DML inference conditions hold in the CATE implementation. | [dr_learner.py](../growthevo/causal/dr_learner.py) |
| Treatment heterogeneity | Athey & Imbens (2016). [Recursive partitioning for heterogeneous causal effects](https://doi.org/10.1073/pnas.1510489113). **PNAS**, 113(27), 7353–7360. | Honest estimation as a design principle; the repository does not implement their causal tree algorithm as its reference CATE learner. | [dr_learner.py](../growthevo/causal/dr_learner.py) |
| Meta-learners | Künzel et al. (2019). [Metalearners for estimating heterogeneous treatment effects using machine learning](https://doi.org/10.1073/pnas.1804597116). **PNAS**, 116(10), 4156–4165. | S/T/X candidate families in the locked targeting panel. | [targeting_experiment_plan.py](../growthevo/bench/targeting_experiment_plan.py) |
| Policy learning | Athey & Wager (2021). [Policy Learning With Observational Data](https://doi.org/10.3982/ECTA15732). **Econometrica**, 89(1), 133–161. | Methodological reference for constrained treatment assignment; no claim to reproduce their regret guarantees. | [safe_policy_improvement.py](../growthevo/rl/safe_policy_improvement.py) |
| Doubly robust OPE | Dudík, Langford & Li (2011). [Doubly Robust Policy Evaluation and Learning](https://www.microsoft.com/en-us/research/publication/doubly-robust-policy-evaluation-and-learning-2/). **ICML**. | DR estimator family. | [ope.py](../growthevo/rl/ope.py) |
| Logged feedback | Swaminathan & Joachims (2015). [Counterfactual Risk Minimization: Learning from Logged Bandit Feedback](https://proceedings.mlr.press/v37/swaminathan15.html). **ICML**. | Logged propensities and risk-aware offline learning principles; not a POEM implementation. | [ope.py](../growthevo/rl/ope.py) |
| Adaptive OPE | Wang, Agarwal & Dudík (2017). [Optimal and Adaptive Off-policy Evaluation in Contextual Bandits](https://proceedings.mlr.press/v70/wang17a.html). **ICML**. | SWITCH estimator family and bias/variance tradeoff. | [ope.py](../growthevo/rl/ope.py) |
| OPE shrinkage | Su et al. (2020). [Doubly robust off-policy evaluation with shrinkage](https://proceedings.mlr.press/v119/su20a.html). **ICML**. | DR-OS candidate family. | [ope.py](../growthevo/rl/ope.py) |
| Safe improvement | Laroche, Trichelair & Tachet des Combes (2019). [Safe Policy Improvement with Baseline Bootstrapping](https://proceedings.mlr.press/v97/laroche19a.html). **ICML**. | Baseline and support anchoring inspiration; not the original SPIBB implementation or its theorem. | [safe_policy_improvement.py](../growthevo/rl/safe_policy_improvement.py) |
| Conformal prediction | Romano, Patterson & Candès (2019). [Conformalized Quantile Regression](https://proceedings.neurips.cc/paper/2019/hash/5103c3584b063c431bd1268e9b5e76fb-Abstract.html). **NeurIPS**. | Related calibration literature; the repository uses one-sided residual calibration rather than their quantile regression algorithm. | [conformal.py](../growthevo/rl/conformal.py) |
| Sequential inference | Howard et al. (2021). [Time-uniform, nonparametric, nonasymptotic confidence sequences](https://doi.org/10.1214/20-AOS1991). **The Annals of Statistics**, 49(2), 1055–1080. | Reference for time-uniform safety inference; exact implemented gates have their own assumptions and contracts. | [sequential_causal.py](../growthevo/evolution/sequential_causal.py) |
| Trajectory credit | Schulman et al. (2016). [High-Dimensional Continuous Control Using Generalized Advantage Estimation](https://arxiv.org/abs/1506.02438). **ICLR** (linked manuscript). | GAE with repository-specific declared credit boundaries; no full original training-system reproduction. | [trajectory.py](../growthevo/training/trajectory.py) |
| Agent execution | Yao et al. (2023). [ReAct: Synergizing Reasoning and Acting in Language Models](https://openreview.net/forum?id=WE_vluYUL-X). **ICLR**. | Observation/action loop design; tools are typed and scoped locally. | [operator.py](../growthevo/agent_os/operator.py) |
| Agent feedback | Shinn et al. (2023). [Reflexion: Language Agents with Verbal Reinforcement Learning](https://proceedings.neurips.cc/paper_files/paper/2023/hash/1b44b878bb782e6954cd888628510e90-Abstract-Conference.html). **NeurIPS**. | Feedback-driven improvement inspiration; no online model-weight training or full Reflexion reproduction. | [evolution.py](../growthevo/agent_os/evolution.py) |
| Web evaluation | Zhou et al. (2024). [WebArena: A Realistic Web Environment for Building Autonomous Agents](https://proceedings.iclr.cc/paper_files/paper/2024/hash/4410c0711e9154a7a2d26f9b3816d1ef-Abstract-Conference.html). **ICLR**. | Environment-grounded evaluation inspiration; own Chromium tests, not WebArena scores. | [browser_agent_workspace_e2e.mjs](../scripts/browser_agent_workspace_e2e.mjs) |
| Public benchmark | Saito et al. (2021). [Open Bandit Dataset and Pipeline: Towards Realistic and Reproducible Off-Policy Evaluation](https://datasets-benchmarks-proceedings.neurips.cc/paper/2021/hash/33e75ff09dd601bbe69f351039152189-Abstract-round2.html). **NeurIPS Datasets and Benchmarks Track**. | Dataset and evaluation reference; repository-specific locked protocol. | [OBD evidence](../benchmarks/ope/results/obd-full-all-random-to-bts/7d538cea/README.md) |
| Public benchmark | Diemert et al. (2018). [A Large Scale Benchmark for Uplift Modeling](https://www.adkdd.org/papers/a-large-scale-benchmark-for-uplift-modeling/2018). **AdKDD Workshop at KDD**, not the KDD main conference. | Dataset source; repository-specific randomized targeting protocol. | [Criteo evidence](../benchmarks/targeting/results/criteo-v2.1-visit-top10/7ac26a5a/README.md) |
| Causal forests | Wager & Athey (2018). [Estimation and Inference of Heterogeneous Treatment Effects using Random Forests](https://doi.org/10.1080/01621459.2017.1319839). **Journal of the American Statistical Association**. | Extension candidate; causal forest fitting and its inference are not bundled. | [causal learner](../growthevo/causal/dr_learner.py) |
| Generalized random forests | Athey, Tibshirani & Wager (2019). [Generalized Random Forests](https://doi.org/10.1214/18-AOS1709). **The Annals of Statistics**. | Extension candidate for heterogeneous effects; local Ridge/DR reference is not GRF. | [causal learner](../growthevo/causal/dr_learner.py) |
| Sequential OPE | Kallus & Uehara (2020). [Double Reinforcement Learning for Efficient Off-Policy Evaluation in Markov Decision Processes](https://www.jmlr.org/papers/v21/19-827.html). **Journal of Machine Learning Research**. | Research extension: the contextual OPE panel does not establish sequential MDP efficiency. | [OPE](../growthevo/rl/ope.py) |
| Experiment variance reduction | Deng, Xu, Kohavi & Walker (2013). [Improving the sensitivity of online controlled experiments by utilizing pre-experiment data](https://doi.org/10.1145/2433396.2433413). **WSDM**. | Implemented method family: frozen CUPED with independently estimated pre-treatment covariates; local sequential protocol separately defined. | [sequential promotion](high_power_sequential_causal.md) |
| Conservative offline RL | Kumar et al. (2020). [Conservative Q-Learning for Offline Reinforcement Learning](https://proceedings.neurips.cc/paper/2020/hash/0d2b2061826a5df3221116a5085a6052-Abstract.html). **NeurIPS**. | Extension candidate: external trainer, not the local contextual Safe PI implementation. | [training contracts](TRAINING_AND_BENCHMARK.md) |
| Implicit Q-learning | Kostrikov, Nair & Levine (2022). [Offline Reinforcement Learning with Implicit Q-Learning](https://openreview.net/forum?id=68n2s9ZJWF8). **ICLR**. | Extension candidate; no IQL trainer or empirical comparison claimed. | [training contracts](TRAINING_AND_BENCHMARK.md) |
| Sequence modeling | Chen et al. (2021). [Decision Transformer: Reinforcement Learning via Sequence Modeling](https://proceedings.neurips.cc/paper/2021/hash/7f489f642a0ddb10272b5c31057f0663-Abstract.html). **NeurIPS**. | Extension candidate for return-conditioned sequences; exported trajectories are not trained model weights. | [training contracts](TRAINING_AND_BENCHMARK.md) |
| Agent interface | Yang et al. (2024). [SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering](https://proceedings.neurips.cc/paper_files/paper/2024/hash/5a7c947568c1b1328ccc5230172e1e7c-Abstract-Conference.html). **NeurIPS**. | Design reference for explicit environment interfaces; local tools are growth-specific. | [operator](../growthevo/agent_os/operator.py) |
| Program optimization | Khattab et al. (2024). [DSPy: Compiling Declarative Language Model Calls into State-of-the-Art Pipelines](https://proceedings.iclr.cc/paper_files/paper/2024/hash/f1cf02ce09757f57c3b93c0db83181e0-Abstract-Conference.html). **ICLR**. | Design reference for metric-governed pipeline improvement, not a DSPy compiler integration. | [evolution](../growthevo/agent_os/evolution.py) |
| Agent security evaluation | Debenedetti et al. (2024). [AgentDojo: A Dynamic Environment to Evaluate Prompt Injection Attacks and Defenses for LLM Agents](https://proceedings.neurips.cc/paper_files/paper/2024/hash/97091a5177d8dc64b1da8bf3e1f6fb54-Abstract-Datasets_and_Benchmarks_Track.html). **NeurIPS Datasets and Benchmarks Track**. | Security evaluation design reference; no AgentDojo evaluation or robustness score claimed. | [agent operating contract](AGENT_OPERATING_SYSTEM.md) |
| Public benchmark | Gao et al. (2022). [KuaiRand: An Unbiased Sequential Recommendation Dataset with Randomly Exposed Videos](https://doi.org/10.1145/3511808.3557624). **CIKM**. | Dataset source for sequential export; no locked full-data sequential policy winner established. | [benchmark protocol](REAL_WORLD_BENCHMARKS.md) |

The exact algorithm contracts are in [ALGORITHM.md](ALGORITHM.md); the accepted experiment outcomes are in [REAL_WORLD_BENCHMARKS.md](REAL_WORLD_BENCHMARKS.md). A method family appearing in code is not evidence that every assumption, theorem or reported result of a cited paper transfers to GrowthEvo.

## Frontier research · 2026

The following work is included for its relevance, not novelty alone. The repository maps its ideas to local interfaces; complete external training systems, deployment guarantees and paper benchmark outcomes are not claimed.

## Frontier map

| Research direction | GrowthEvo component | Repository role |
| --- | --- | --- |
| Efficient off-policy evaluation | `growthevo/rl/ope.py` | cross-fitted β*-IPS, DR-family estimators, evidence diagnostics |
| Uncertainty-aware constrained optimization | `growthevo/rl/conformal.py`, verifier, Safe PI | calibrated lower/upper bounds and final-feasible policy selection |
| Hierarchical decision systems | planner + numeric policy | semantic growth intent separated from channel/offer/timing/budget control |
| Orthogonal CATE learning | `growthevo/causal/dr_learner.py` | group-aware cross-fitting and pluggable effect estimation |
| Support-constrained policy improvement | `growthevo/rl/safe_policy_improvement.py` | behavior anchoring, trust regions, cost constraints, support-aware action search |
| Agentic process credit | GrowthPRM + trajectory adapter | observation-grounded process reward and dynamics-aware GAE |
| Verifiable simulation | `UserWorldModel`, GrowthAgentBench | inspectable stress testing and synthetic ground-truth regression |
| Risk-sensitive long horizon | `growthevo/rl/model_based.py` | stochastic rollout, downside CVaR, constraint-risk ranking |

---

## 1. Efficient OPE with additive control variates

### SIGIR 2026 · Additive Control Variates Dominate Self-Normalisation in Off-Policy Evaluation

- Conference record: https://doi.org/10.1145/3805712.3809837 (SIGIR 2026; bibliographic record corroborated by [Webis anthology](https://ir.webis.de/anthology/publications/rec%2Bconf%2Bsigir%2BJeunenG26)).
- Earlier two-author manuscript: Olivier Jeunen and Shashank Gupta, https://arxiv.org/abs/2602.14914. The accessible proceedings index and earlier manuscript do not agree on author metadata; use the DOI to identify the proceedings record rather than silently merging the author lists.
- [Microsoft Research publication page](https://www.microsoft.com/en-us/research/publication/additive-control-variates-dominate-self-normalisation-in-off-policy-evaluation/).

**Research signal**

Additive control variates provide a principled variance-reduction direction for off-policy evaluation and motivate treating β*-IPS as a first-class estimator rather than relying solely on self-normalization.

**GrowthEvo mapping**

`growthevo/rl/ope.py` provides cross-fitted β*-IPS together with IPS, SNIPS, Doubly Robust, SWITCH-DR, DR-OS, Meta-OPE candidates, estimator uncertainty, ESS, support coverage, and importance-weight diagnostics.

The repository adds an explicit evidence layer around estimator choice: a real-data benchmark predeclares the candidate panel, applies support gates, selects on validation, and evaluates only the frozen winner on final holdout.

---

## 2. Uncertainty-aware and hierarchical growth optimization

### WWW 2026 · Auto-bidding under Return-on-Spend Constraints with Uncertainty Quantification

- [Conference bibliographic record](https://dblp.org/rec/conf/www/HanGZHLLD26.html); [linked manuscript](https://arxiv.org/abs/2509.16324).

### WWW 2026 · DARA: Few-shot Budget Allocation in Online Advertising via In-Context Decision Making with RL-Finetuned LLMs

- DOI: https://doi.org/10.1145/3774904.3792129; [official research-track acceptance list](https://www2026.thewebconf.org/accepted/research-tracks.html); [manuscript](https://arxiv.org/abs/2601.14711).

### WWW 2026 · LBM: Hierarchical Large Auto-Bidding Model via Reasoning and Acting

- DOI: https://doi.org/10.1145/3774904.3792202; [manuscript](https://arxiv.org/abs/2603.05134).

**Research signal**

Modern growth and bidding systems increasingly combine uncertainty-aware value estimation, business constraints, high-level reasoning, and low-level allocation.

**GrowthEvo mapping**

`GrowthHypothesisPlanner` owns semantic intent and evidence acquisition. `HierarchicalGrowthPolicy` owns numeric channel, offer, timing, and budget decisions. `growthevo/rl/conformal.py` and the counterfactual verifier provide one-sided lower/upper margins for value, ROI, spend, fatigue, and churn quantities.

The common architectural theme is a clean separation between semantic planning, numerical optimization, and independently evaluated evidence. GrowthEvo has not implemented the cited works' complete bidding, budget allocation or RL-finetuned LLM systems.

---

## 3. Orthogonal CATE learning with serving-time support

GrowthEvo's causal learner follows doubly-robust and cross-fitting principles while making the serving contract explicit for an agent runtime.

`growthevo/causal/dr_learner.py` provides:

- full multi-action behavior-policy propensity vectors;
- treatment-vs-control propensity normalization;
- group-aware stratified cross-fitting;
- held-out AIPW/DR pseudo-outcomes;
- second-stage fitting on out-of-fold targets;
- pluggable nuisance and effect learners;
- practical-overlap diagnostics;
- OOF residual diagnostics;
- regularized Mahalanobis distributional support.

`growthevo/causal/serving.py` maps fitted treatment effects into runtime beliefs while preserving channel-level effect, uncertainty, and support information.

This allows sophisticated nonlinear or neural CATE backends to participate behind the same orthogonal estimation and serving interfaces.

---

## 4. Support-constrained and safe offline improvement

### AAMAS 2026 · PIQL: Projective Implicit Q-Learning with Support Constraint for Offline Reinforcement Learning

- DOI: https://doi.org/10.65109/GZIN7614

### Neural Networks 2026 · Offline constrained policy optimization with safe anchoring

- DOI: https://doi.org/10.1016/j.neunet.2026.108865
- PubMed: https://pubmed.ncbi.nlm.nih.gov/41934715/

### arXiv preprint (2026) · Support-Constrained RL Enables Real-World Policy Improvement without Real-World Experience

- arXiv: https://arxiv.org/abs/2606.27475. Peer-reviewed publication not verified in this review; robotics research inspiration, not direct growth evidence.

**Research signal**

Support constraints, behavior anchoring, and explicit cost limits are central tools for controlling offline policy updates under distribution shift.

**GrowthEvo mapping**

`growthevo/rl/safe_policy_improvement.py` implements a contextual safe-improvement kernel with:

- pessimistic action-value bounds;
- explicit behavior support;
- support-aware candidate eligibility;
- behavior-policy mixtures;
- total-variation update caps;
- expected-cost constraints;
- final-feasible candidate ranking;
- first-class `NO_TREATMENT` fallback.

GrowthEvo uses these ideas as a deployment-facing policy-improvement contract while keeping the underlying sequential trainer backend modular. It does not implement PIQL's implicit Q-learning projection or OCPO-SA's VAE-distilled safe-action distribution.

---

## 5. Observation-grounded and dynamics-aware agent credit

### ACL 2026 · SOAR: Supervision from Observation for Agentic Reinforcement Learning

- ACL Anthology: https://aclanthology.org/2026.acl-long.1624/

### AAAI 2026 · SHADOW: Dynamic-Aware Credit Assignment Against Long-Horizon Tasks

- DOI: https://doi.org/10.1609/aaai.v40i28.39570

### Findings of ACL 2026 · ToolPRMBench

- ACL Anthology: https://aclanthology.org/2026.findings-acl.602/
- Code: https://github.com/David-Li0406/ToolPRMBench

**Research signal**

Long-horizon agent training benefits from process signals grounded in observations and from credit rules that respect transition dynamics.

**GrowthEvo mapping**

`growthevo/rl/process_reward.py` scores Goal/Evidence/Constraint progress, evidence gain, action confidence, tool outcomes, direct cost, duplicate evidence, and irreversible-side-effect signals.

`growthevo/training/trajectory.py` computes GAE with an explicit `credit_boundary` that can reset propagation across rollback, environment reset, user/segment switch, and delayed-outcome attribution boundaries.

Process rewards and terminal business outcomes remain separate fields in the trajectory contract, which makes the export usable by external Agent-RL trainers without changing runtime evidence semantics. SOAR's token-level training, SHADOW's learned credit algorithm and ToolPRMBench's benchmark scores are not implemented or reproduced by this mapping.

---

## 6. Verifiable simulation and long-horizon risk

### SIGIR 2026 Tutorial · Verifiable User Simulation for Search and Recommendation Systems

- arXiv: https://arxiv.org/abs/2606.14474 (tutorial description, not a main-track experimental paper).
- SIGIR listing: https://sigir2026.org/en-AU/pages/program/accepted-tutorials

**Research signal**

Simulation is most useful when its role, assumptions, and failure modes are inspectable and separated from empirical policy evidence.

**GrowthEvo mapping**

`UserWorldModel` and `RiskSensitiveMPC` provide replay and stress-testing surfaces. GrowthAgentBench supplies known synthetic potential outcomes for deterministic regression testing.

The long-horizon planner models fatigue, churn risk, spend, touch counts, intent, and effective treatment response across multi-seed stochastic rollouts.

```math
Score(plan)=CVaR_{\alpha}(Return)-\lambda P(ConstraintViolation).
```

This gives the runtime an explicit downside-risk objective while locked real-world evaluation remains the benchmark evidence layer.

---

## 7. Public evidence closes the research loop

GrowthEvo now carries accepted locked full-data evidence for both major contextual causal benchmarks used by the repository.

### Criteo Uplift v2.1

The pre-registered top-10% targeting experiment selected S-Learner on randomized validation and reported on final holdout:

- population incremental visit: **+0.93791 pp**;
- selected top-10% incremental visit: **+9.37910 pp**;
- evidence commit: `7ac26a5aebde2c70e1b43264b89f08dddcff0245`.

### Open Bandit Dataset

The pre-registered OPE experiment selected IPS on validation and reported on final holdout:

- support coverage: **1.0000**;
- ESS ratio: **0.16123**;
- final estimate: **0.0045295435**;
- evidence commit: `7d538cea9698b5f0a48c585eed85e3ae526e5af6`.

These results connect the algorithm stack to frozen public-data evidence rather than leaving the frontier map at the implementation-only level.

Full protocol and provenance details are in `docs/REAL_WORLD_BENCHMARKS.md` and the corresponding evidence directories.

---

## 8. External ecosystem behind stable adapters

The dependency-light core is designed to interoperate with specialized research systems through typed contracts.

| Project | Intended role | Link |
| --- | --- | --- |
| verl | scalable PPO/GRPO and RL post-training | https://github.com/volcengine/verl |
| Agent Lightning | execution/training separation and agent credit | https://github.com/microsoft/agent-lightning |
| Open Bandit Pipeline | public logged-bandit data and OPE baselines | https://github.com/st-tech/zr-obp |
| CausalML | uplift / treatment-effect backends | https://github.com/uber/causalml |
| EconML | heterogeneous treatment effects / DML | https://github.com/py-why/EconML |
| RecSim NG | probabilistic user / recommender simulation | https://github.com/google-research/recsim_ng |
| Tool-Star | multi-tool Agent-RL recipes | https://github.com/RUC-NLPIR/Tool-Star |
| SmartSearch | process-reward-guided local refinement | https://github.com/RUC-NLPIR/SmartSearch |

GrowthEvo keeps runtime facts, consent, budget, event history, causal estimates, and benchmark-promotion semantics stable while allowing specialized trainers and modeling libraries to evolve independently.

## Active research extensions

Current extension directions include:

1. richer nonlinear CATE backends and calibrated uncertainty;
2. sequential IQL/CQL-style trainer integrations using the existing KuaiRand contract;
3. planner PPO/GRPO post-training from exported Harness trajectories;
4. learned world-model calibration and rollout-error diagnostics;
5. sequential / anytime-valid OPE for staged deployment evaluation;
6. broader real-world benchmark coverage under the same locked-evidence protocol.
