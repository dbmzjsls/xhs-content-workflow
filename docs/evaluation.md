# Evaluation & Benchmark Report（评测说明与对照结果）

本文档说明 `xhs-content-workflow` 的三层评测边界、冻结配置、实习业务 20-brief 脱敏对照评测结果、开源仓库内 8-brief 端到端真实模型预实验结果，以及公开可复现命令。

---

## 1. Mock 与真实模型（Real Provider）边界

| 层级 | 评测集 | Provider | 目的与边界 |
| --- | --- | --- | --- |
| **L1：CI 确定性冒烟** | `evals/brief_cases.yaml`（4 条英文固定用例） | `mock`（`deterministic-v1`） | 零成本、无凭证验证硬规则校验器、软分排序和状态机契约；CI 每次提交自动执行 |
| **L1+：20-brief 契约校验** | `evals/brief_cases_20.yaml`（20 条脱敏中文用例） | `mock`（`deterministic-v1`） | 验证 20 条中文结构化 Brief 在三角度生成与硬规则引擎下的 Schema 与规则契约 |
| **L2：实习业务 20-brief 脱敏对照** | 实习期 20 份业务 Brief（脱敏复现集见 `evals/brief_cases_20.yaml`） | OpenAI `gpt-5.5` | 业务文案合规可用率与初审返修成本对照评测（硬规则自动校验 + 人工双评） |
| **L3：开源仓库 8-brief 端到端预实验** | `evals/experiment_cases.yaml`（P01–P08，覆盖 8 种风格） | Codex CLI 真实模型链（详见证据报告） | 文案 + 图片 + ZIP 导出全链路对照预实验，含失败归因与阶段耗时权衡分析 |

> [!IMPORTANT]
> `mock-hard` 仅证明硬规则引擎、状态机与工作流编排可重复、无外部费用运行，**不代表真实模型的文案质量、图片质量、点击率或转化率**。所有业务质量结论均来自真实模型调用与人工/盲评记录。

---

## 2. 冻结配置与可追溯元信息

| 配置项 | 值 |
| --- | --- |
| 规则库版本（`content_library/policy.yaml`） | `2026-07-30.1` |
| `content_library/policy.yaml` SHA-256 | `f323f0a1deb295ee056457c6c30e946d296ea71412371e85536169800b582046` |
| `content_library/examples.yaml` SHA-256 | `496ae0fd1a0d6023f573f5ce4f7913b95ab6b1e517ad42639bd39dd063e852c5` |
| 20-brief 业务对照生成模型 | OpenAI `gpt-5.5`（通过 `OPENAI_COMPATIBLE_MODEL` 配置） |
| Prompt 策略版本 | `app/services/content_pipeline.py` 内置结构化 JSON 模板（`temperature=0.4`） |
| 对照基线（Baseline） | 同模型无外置规则库/无示例库单次生成（single-pass direct generation） |
| 实验方案（Workflow） | 规则外置（`policy.yaml`）+ 相关正负示例检索（`examples.yaml`）+ 三角度候选生成 + 确定性硬规则校验（失败自动修复至多 1 次）+ 五维软分辅助排序 |

### 确定性硬规则清单（`hard_rule_check`）

所有候选稿均由 `app/services/content_pipeline.py:hard_rule_check` 与 `app/services/content_rules.py` 联合检查，任一条不通过即判定为硬规则失败（软分不得覆盖硬规则失败）：

1. 标题长度 `1–20` 字符，正文长度 `20–400` 字符（按 Python `len` 计数）。
2. 必须包含全部必选标签：`#猫多芬雅思`、`#cathovenielts`。
3. 必须为第一人称叙事（包含 `我` / `I` / `my`）。
4. 必须包含具体时间/地点/状态锚点（`scene_markers`，如 `睡前`、`书桌`、`地铁`、`晚上`、`咖啡店`、`通勤`、`考前` 等）。
5. 必须包含发现式转折（`discovery_markers`，如 `后来`、`才发现`、`结果`、`慢慢发现` 等）。
6. 品牌首次提及必须为完整名称 `Cathoven猫多芬雅思`，且正文内完整品牌名不重复出现。
7. 禁止硬广/提分承诺与高 AI 腔书面词（如 `强烈推荐`、`立刻提分`、`保分`、`必备神器`、`绝绝子神器`、`推荐你`、`大家一定要`、`必须用`、`此外`、`总而言之`、`值得一提的是`、`首先/其次/最后` 等）。

---

## 3. 实习业务 20-Brief 脱敏对照评测汇总

> [!NOTE]
> **脱敏与数据边界说明**：该组数据来自实习期间真实业务场景下的 20 份中文小红书 Brief 对照评测（硬规则自动校验 + 人工双评）。因业务数据保密，实习原始稿件与内部审核明细不直接入库；仓库提供结构等价的 20 条脱敏中文复现集 [evals/brief_cases_20.yaml](../evals/brief_cases_20.yaml)，供任意 OpenAI-compatible 真实模型一键复跑。

### 3.1 核心指标汇总表（N = 20）

| 指标 | Baseline（无外置规则 / 无示例库单次生成） | Workflow（规则外置 + 示例匹配 + 三候选校验） | 变化 |
| --- | ---: | ---: | ---: |
| **硬规则自动校验 + 人工双评合规可用率** | **16 / 20（80.0%）** | **18 / 20（90.0%）** | **+10.0 pp** |
| **同一批 20 个 Brief 初审后平均返修次数** | **0.5 次 / brief** | **0.1 次 / brief** | **-0.4 次（-80%）** |

口径说明：
- **合规可用**：同时满足“确定性硬规则全部通过”与“两位人工评审独立判定可直接发布或仅需轻度润色”。硬规则失败稿件不计入合规可用。
- **初审后返修次数**：从提交文案初审门禁（`copy_review_required`）开始统计，初审直接通过计 `0` 次，每被人工打回并生成一版新修订 Draft（`parent_draft_id`）计 `1` 次；系统内部对不合格候选执行的自动修复不计入人工初审返修次数，但仍计入模型调用开销。

### 3.2 Workflow 组未通过的 2 条失败案例归因（脱敏复盘）

在 20 条对照中，Workflow 组仍有 **2 条未在初审一次性通过**（合规可用 `18/20`），均进入人工返修门禁：

| 失败案例（脱敏） | 场景类型 | 触发的规则 / 评审问题 | 根因与工作流处置 |
| --- | --- | --- | --- |
| **失败案例 #1**（对应复现集 `zh-exam-week-checklist` 类） | 考前冲刺高焦虑 Brief | 命中硬广/承诺表达边界（如“立刻提分 / 保分”或劝购口吻“大家一定要”），且 1 次自动修复去掉禁词后出现完整品牌名重复（`brand_mentions > 1`）或转折生硬 | 确定性硬规则正确拦截了违规候选，避免直接流出；因自动修复上限为 1 次，该条在 `copy_review_required` 交由人工改写定稿 |
| **失败案例 #2**（对应复现集 `zh-writing-sparse-brief` / `zh-speaking-sparse-brief` 类） | 痛点信息稀疏 Brief | 硬规则勉强通过（补齐了基础标签与转折词），但人工双评判定痛点泛化、产品功能植入偏硬、缺乏真实细节共鸣 | 体现“确定性硬规则不能替代人工主观审美”的设计前提：规则守底线，人工审核门禁拦下内容空洞稿并触发定点返修 |

### 3.3 抽样脱敏前后对照（结构与规则差异示例）

以下为按实习复盘结构脱敏整理的对照样例（不公开原始业务稿件），展示 Baseline 与 Workflow 在规则合规和叙事口吻上的核心差异：

| 维度 | Baseline（单次直出，脱敏示例） | Workflow（规则 + 示例 + 硬规则校验，脱敏示例） |
| --- | --- | --- |
| **标题** | `雅思写作提分必备神器！照着改立刻提分到7`（21 字，超长 + 硬广词） | `写作卡在 6 分后，我停掉了盲目换高级词`（18 字，符合 1–20 字限制） |
| **正文特征** | 缺少时间地点场景，使用“首先/其次/强烈推荐”，仅写英文简称 `Cathoven` 或多次重复品牌名 | 以具体场景起笔（“晚上在书桌前翻开作文”），第一人称痛点切入，以“后来才发现 `Cathoven猫多芬雅思` …”自然引出且品牌全称仅出现一次 |
| **标签** | `#雅思写作 #英语学习`（缺失必选标签） | `#雅思写作 #雅思备考 #学习日常 #猫多芬雅思 #cathovenielts` |
| **硬规则校验结果** | 失败（超长、缺必选标签、缺具体场景、命中硬广词与书面词） | 通过（0 条硬规则违规；进入人工审核门禁直接过审） |

---

## 4. 开源仓库内可核验的 8-Brief 端到端真实模型预实验

除上述 20-brief 实习脱敏业务复盘外，仓库内还完整记录了一次**端到端真实模型预实验**（N = 8，覆盖全部 8 种风格，含文案生成、双模型盲评、第三方裁决、封面与支撑图生成及 ZIP 导出核验），详见：

- 实验协议：[docs/codex-prepilot-protocol.md](codex-prepilot-protocol.md)
- 完整实测报告：[docs/codex-prepilot-report.md](codex-prepilot-report.md)
- 正式大样本扩展设计：[docs/evaluation-plan.md](evaluation-plan.md)

| 指标（N = 8 端到端预实验） | B：单轮直接生成 | A：完整工作流（三候选 + 自动修复） |
| --- | ---: | ---: |
| 至少一稿合规可用的 Brief | 7 / 8（87.5%） | 8 / 8（100%） |
| 初选稿直接达到人工文案标准 | 4 / 8 | 8 / 8 |
| 初审后文案返修轮次均值 | 0.5 次 / brief | 0 次 / brief |
| 文案、图片和导出均审核通过的发布包 | 7 / 8 | 8 / 8 |
| 成功包可归因制作阶段耗时中位数 | 92.714 秒 | 114.922 秒（+24.0%） |

该预实验同时验证了两条具体失败案例与工程权衡：
- **A 组自动修复价值**：初始 24 稿中仅 15 稿（62.5%）一次通过硬规则，经 9 次定向自动修复后全部 24 稿通过硬规则。
- **B 组真实失败案例**：`P04` 首稿因缺少发现式转折触发硬规则失败；`P05` 封面图重生成后标题末尾多出句号，违反逐字一致要求被裁决不合格。
- **诚实的耗时权衡**：三候选生成与自动修复提升了首稿合规可用率并减少了返修轮次，但也使单包可归因制作阶段耗时中位数增加 24.0%（额外调用成本与挑稿成本不能忽略）。

---

## 5. 可复现命令

### 5.1 零费用本地 / CI 确定性回归（Mock Provider）

默认 4 条 CI 冒烟用例（`tests/test_brief_evals.py` 与 GitHub Actions 使用）：

```powershell
uv run python -m app.evals.briefs mock-hard
```

20 条脱敏中文 Brief 契约校验（不调用外部 API）：

```powershell
uv run python -m app.evals.briefs mock-hard --cases evals/brief_cases_20.yaml
```

### 5.2 真实模型复现 20-Brief 评测（需显式确认付费调用）

`real-soft` 强制要求 `--allow-paid-providers` 且禁止静默回退到 Mock：

```powershell
$env:LLM_PROVIDER = 'openai'
$env:OPENAI_COMPATIBLE_API_KEY = '<your-api-key>'
$env:OPENAI_COMPATIBLE_BASE_URL = 'https://api.openai.com/v1'
$env:OPENAI_COMPATIBLE_MODEL = 'gpt-5.5'

uv run python -m app.evals.briefs real-soft --cases evals/brief_cases_20.yaml --allow-paid-providers
```

如需接入其他 OpenAI 兼容网关，将 `LLM_PROVIDER` 设为 `openai-compatible` 并替换 `OPENAI_COMPATIBLE_BASE_URL` 与 `OPENAI_COMPATIBLE_MODEL` 即可。
