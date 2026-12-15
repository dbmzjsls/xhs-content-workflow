# XHS Content Workflow

> 一个本地可审计、人机协同的小红书内容生产工作台：把一次性 Prompt 拆解为「规则外置 + 示例检索 + 三候选生成 + 确定性硬规则校验/自动修复 + 双审核门禁 + 版本化返修 + 原子导出」的持久化工作流。
>
> *An auditable, human-in-the-loop Xiaohongshu content production workbench (FastAPI + SQLite/Alembic + React/Vite) with externalized editorial policies, deterministic hard-rule guardrails, multi-candidate generation, versioned human revisions, and atomic publication packaging.*

[![CI](https://github.com/dbmzjsls/xhs-content-workflow/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/dbmzjsls/xhs-content-workflow/actions/workflows/ci.yml)

![前端文案审核与版本返修工作台](docs/images/review-workbench.png)

## 评测结果速览（Evaluation Summary）

完整评测口径、冻结配置（`policy.yaml` 哈希）、失败案例归因与可复现命令见 **[评测说明与对照报告（docs/evaluation.md）](docs/evaluation.md)**。

| 评测层级 | 样本与模型 | 核心指标 | 结果 | 边界说明 |
| --- | --- | --- | --- | --- |
| **业务 20-brief 脱敏对照** | 20 份中文小红书 Brief，OpenAI `gpt-5.5`（复现集：[evals/brief_cases_20.yaml](evals/brief_cases_20.yaml)） | 硬规则自动校验 + 人工双评合规可用率<br>初审后平均返修次数 | **16/20 → 18/20（90%）**<br>**0.5 → 0.1 次** | 基线为无外置规则/示例库单次直出；原始实习业务稿件脱敏不入库，见 [docs/evaluation.md](docs/evaluation.md) |
| **开源 8-brief 端到端预实验** | 8 种风格 Brief（文案 + 封面/支撑图 + ZIP 导出），Codex 真实模型链 | 至少一稿合规可用率<br>初审文案返修均值<br>全链路审核通过包 | **7/8 → 8/8（100%）**<br>**0.5 → 0 次**<br>**7/8 → 8/8** | 含真实失败案例（P04/P05）与耗时权衡（成功包制作阶段耗时中位数 +24%），见 [docs/codex-prepilot-report.md](docs/codex-prepilot-report.md) |
| **CI 确定性硬规则回归** | [evals/brief_cases.yaml](evals/brief_cases.yaml)（4 条冒烟）+ [evals/brief_cases_20.yaml](evals/brief_cases_20.yaml)（20 条中文契约），Mock Provider | 硬规则引擎、软分排序与状态机契约 | **4/4 与 20/20 全通过** | 零费用 CI 确定性回归，仅验证工程契约，不代表真实模型文案质量 |

> [!NOTE]
> 当前版本定位为单用户本地工作台（绑定 `127.0.0.1`），不抓取小红书内容，也不自动发布。仓库默认启用确定性 Mock Provider 以保障零费用开箱运行与 CI 确定性回归；真实业务与 20-brief 评测均通过 `OPENAI_COMPATIBLE_MODEL` 显式接入真实模型运行。

## 核心能力与工作流截图

桌面左侧展示最近 50 条运行，右侧随任务阶段切换到文案审核、素材审核和发布包下载；窄屏支持「返回运行历史」切换，未提交的 Brief 在当前页面会话中保留。

| 创建结构化 Brief | 对比三个文案候选 |
| --- | --- |
| ![创建结构化 Brief](docs/images/brief-create.png) | ![对比三个文案候选](docs/images/candidate-comparison.png) |

**人工选择、版本化返修与硬规则状态追踪**

![人工选择和返修文案](docs/images/copy-review-revision.png)

**审核图片素材并查看提示词约束检查**

![审核图片素材](docs/images/asset-review.png)

**双门禁通过后原子化生成 Markdown / JSON / ZIP 发布包**

![生成最终发布包](docs/images/publication-package.png)

*(界面截图由本地 Mock Provider 流程生成；其中的占位预览图用于演示工作流审核与导出链路，不代表真实图片模型视觉效果。)*

## 为什么做这个项目

单次 Prompt 可以生成一段文案，但无法可靠回答这些工程问题：哪一版合规可用、谁批准了修改、失败后从哪里恢复、取消后的迟到结果是否会污染状态，以及最终交付包对应哪个版本。

本项目把内容生产建模为一个持久化的 Human-in-the-loop 状态机：
- **模型**负责按三种不同叙事角度生成候选与执行定向修复/返修；
- **确定性硬规则**（`content_library/policy.yaml` + `hard_rule_check`）负责守住品牌、标签、长度、场景、转折与禁用硬广词底线；
- **人工审核门禁**负责主观自然度、视觉准确度与最终交付判断；三者职责分离，互不替代。

## 核心流程

```text
Brief
  → queued
  → running
  → copy_review_required
  → image_queued
  → image_running
  → asset_review_required
  → completed
```

`failed` 可以从文案、返修或图片阶段进入，并按失败阶段重试；`canceled` 是终态。

1. 规范化 Brief，并确定内容风格与叙事计划。
2. 从 `content_library/examples.yaml` 按相关性确定性检索正/负示例，固定生成「痛点场景」「前后对比」「发现式体验」三种角度。
3. 执行确定性硬规则检查；失败候选最多自动修复一次。仅合格候选具备推荐资格，再按五维软分排序。
4. 停在 `copy_review_required` 文案审核门禁，由人工选择、版本化返修或批准。
5. 分类图片任务，根据参考素材的角色和风格元数据重写 Prompt，再调用 Mock 或真实图片 Provider。
6. 执行 `prompt_contract_check` 检查提示词约束，并停在 `asset_review_required` 素材审核门禁。
7. 人工通过素材后，原子化生成 Markdown、JSON 和 ZIP 发布包。

## 关键工程设计

### 三候选、外置硬规则与辅助软分

编辑规范外置在 [content_library/policy.yaml](content_library/policy.yaml)（版本号 `2026-07-30.1`），正负示例外置在 [content_library/examples.yaml](content_library/examples.yaml)。标题长度、正文长度、品牌首次完整出现且不重复、必需标签、第一人称、具体场景、发现式转折和禁用硬广/书面词等硬规则决定候选是否有资格被推荐；五维软分只在合格候选间辅助排序，不能覆盖硬规则失败。

### 两个人工审核门禁与版本化修改

流程分别停在 `copy_review_required` 和 `asset_review_required`，两次明确批准后才进入 `completed`。人工返修会创建带 `parent_draft_id` 的新 Draft，不覆盖原候选，最终导出严格引用被批准的具体版本。

### 幂等、阶段级重试、取消优先与启动恢复

- 审核、选择、返修、重试和取消均支持 Idempotency Key，业务变更与幂等记录同事务提交。
- 阶段级重试复用已持久化的成功输出，只重跑失败阶段。
- Worker 通过条件更新认领队列任务，避免并发重复认领或取消后误启动。
- 取消优先于迟到的 Provider 返回；已取消运行不能再写入候选或图片记录。
- 启动恢复会中断过期运行尝试、记录错误原因，并只重新排队受影响阶段。

## 架构与状态机

```mermaid
flowchart LR
    UI[React + Vite] --> API[FastAPI]
    API --> DB[(SQLite + SQLModel)]
    API --> FS[Uploads / Exports]
    Worker[Local Worker] --> DB
    Worker --> Text[Text Provider]
    Worker --> Image[Image Provider]
    Text --> Rules[Hard rules + soft ranking]
    Rules --> CopyGate{Copy review}
    CopyGate --> Image
    Image --> Contract[Prompt contract check]
    Contract --> AssetGate{Asset review}
    AssetGate --> Package[Markdown + JSON + ZIP]
```

工作流状态、阶段尝试、候选、修订、审核动作、参考素材、图片资产、错误、耗时和 Provider/Model 元数据均持久化到 SQLite；服务端保留文件路径，API 对外仅返回受控资源 URL。

完整状态转移约束见 [docs/state-machine.md](docs/state-machine.md)，内容方法论见 [docs/workflow-methodology.md](docs/workflow-methodology.md)。

## Safe Default & Real Providers（安全默认与真实模型接入）

`.env.example` 默认配置 `LLM_PROVIDER=mock` 与 `IMAGE_PROVIDER=mock`，目的是让任何开发者和 CI 都能在**零费用、无 API Key** 的环境下完整体验工作流、验证状态机与确定性硬规则契约。

**真实业务运行与 20-brief 评测均接入真实模型**（通过 `LLM_PROVIDER=openai` 或 `openai-compatible` 与 `OPENAI_COMPATIBLE_MODEL` 显式配置），真实 Provider 必须显式启用，调用失败时**不会静默回退到 Mock**：

```dotenv
LLM_PROVIDER=openai
OPENAI_COMPATIBLE_API_KEY=<your-api-key>
OPENAI_COMPATIBLE_BASE_URL=https://api.openai.com/v1
OPENAI_COMPATIBLE_MODEL=gpt-5.5

IMAGE_PROVIDER=openai
IMAGE_API_KEY=<your-api-key>
IMAGE_BASE_URL=https://api.openai.com/v1
IMAGE_MODEL=gpt-image-1
```

使用真实模型在 20 条脱敏中文 Brief 上复现评测（强制 `--allow-paid-providers` 防误触费用）：

```powershell
$env:LLM_PROVIDER = 'openai'
$env:OPENAI_COMPATIBLE_API_KEY = '<your-api-key>'
$env:OPENAI_COMPATIBLE_MODEL = 'gpt-5.5'
uv run python -m app.evals.briefs real-soft --cases evals/brief_cases_20.yaml --allow-paid-providers
```

### 当前图片链路边界

系统会根据参考素材的角色、标签和选择原因重写图片 Prompt；**当前真实图片接口只接收文字 Prompt，尚未接通参考图片二进制像素输入**。`prompt_contract_check` 检查提示词约束而非图像像素本身，成图质量由 `asset_review_required` 人工审核门禁把关。

## 五分钟本地体验

环境要求：Python 3.11+、[uv](https://docs.astral.sh/uv/) 和 Node.js 22+。

首次安装：

```powershell
uv sync --extra dev
Copy-Item .env.example .env
uv run python -m app.migrate
npm ci --prefix frontend
```

终端 1（后端 API + Local Worker）：

```powershell
uv run python -m uvicorn app.main:app --host 127.0.0.1 --port 8090
```

终端 2（React 工作台）：

```powershell
npm run dev --prefix frontend -- --host 127.0.0.1 --port 5174 --strictPort
```

打开 `http://127.0.0.1:5174`，依次体验：创建 Brief → 对比并选择候选 → 提交返修 → 通过文案 → 审核图片 → 下载发布包。健康检查：`GET http://127.0.0.1:8090/healthz`。

> [!WARNING]
> v1 为单用户本地工作台，无多用户认证边界。请保持前后端绑定在 `127.0.0.1`，不要暴露到 `0.0.0.0`。如需可选的单用户 Bearer Token，可在 `.env` 中配置相同值的 `API_TOKEN` 与 `VITE_API_TOKEN`。

## 测试与回归验证

| 验证项 | 命令 / 覆盖范围 | 说明 |
| --- | --- | --- |
| Python 单元、API 与迁移测试 | `uv run python -m pytest -q -p no:cacheprovider` | 覆盖硬规则、图片约束、状态机、幂等、并发认领、迟到取消、Alembic 迁移、实验框架与 20-brief 契约 |
| 静态检查 | `uv run ruff check app tests migrations scripts` | Python 代码规范检查 |
| Mock 硬规则回归（CI 冒烟） | `uv run python -m app.evals.briefs mock-hard` | 4 条默认用例（`writing`/`speaking`/`commuting`/`tutorial`）全通过 |
| Mock 硬规则契约（20-brief 中文集） | `uv run python -m app.evals.briefs mock-hard --cases evals/brief_cases_20.yaml` | 20 条脱敏中文小红书 Brief 全通过 |
| 前端构建与 Playwright E2E | `npm run build --prefix frontend && npm run test:e2e --prefix frontend` | 验证 Brief 创建、三候选对比、版本返修、双审核门禁与 ZIP 下载主流程 |

完整本地验证命令：

```powershell
uv run python -m pytest -q -p no:cacheprovider
uv run ruff check app tests migrations scripts
uv run python -m app.evals.briefs mock-hard
uv run python -m app.evals.briefs mock-hard --cases evals/brief_cases_20.yaml
npm run build --prefix frontend
npm run test:e2e --prefix frontend
```

Playwright 会在固定 `127.0.0.1` 端口启动前后端，强制使用 Mock Provider，并把数据库、上传和导出隔离到新的系统临时目录，不会修改本地 `xhs_workflow.db`。

## 当前限制

- 单用户本地 SQLite 工作台，不包含多租户权限、Redis、Celery 或分布式 Worker，不适合公网托管
- 不抓取小红书内容，也不自动发布（v1 明确非目标）
- 已完成 20-brief 脱敏人工双评与 8-brief 端到端真实模型预实验，但尚未验证实际公开发布后的点击率、收藏率或转化率
- 参考图片尚未作为二进制输入直传真实图片模型；`prompt_contract_check` 不等于自动成图质检

## 项目结构

```text
app/
  api/           FastAPI 路由与审核操作
  evals/         Mock 回归、真实模型手动评测（briefs.py）与对照实验框架（experiment.py）
  repositories/  运行、候选、素材与步骤持久化
  services/      内容规则、图片规则、Worker、状态与导出逻辑
  workflow/      阶段编排与状态定义
frontend/        React + Vite 工作台与 Playwright E2E 主流程
migrations/      Alembic SQLite 数据库迁移
content_library/ 外置硬规则策略（policy.yaml）与正负示例库（examples.yaml）
evals/           CI 冒烟用例（brief_cases.yaml）、20 条中文复现集（brief_cases_20.yaml）与实验矩阵（experiment_cases.yaml）
docs/            评测报告（evaluation.md）、预实验报告、状态机、工作流方法与界面截图
tests/           单元、API、迁移、实验框架与契约回归测试
```
