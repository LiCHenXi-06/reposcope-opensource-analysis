# Task-02 交接说明（组员 A → 组长）

- **投递人**：YuZhai-24（GitHub 账号）
- **接收人**：LiCHenXi-06（组长）
- **日期**：2026-12-11
- **分支**：`feature/risk-functions` → **Pull Request [#2](https://github.com/LiCHenXi-06/reposcope-opensource-analysis/pull/2)**
- **关联 Issue**：[#1 Task-02: 函数级风险指标与高风险函数排名](https://github.com/LiCHenXi-06/reposcope-opensource-analysis/issues/1)

---

## 一、进度总览

| # | 提交 | 类型 | 内容 |
|---|---|---|---|
| 1 | `10fd145` | feat | 风险分数、风险等级、风险排序函数 |
| 2 | `009536e` | test | 16 个新测试（边界 / 排序稳定性 / 空列表等） |
| 3 | `e38be40` | docs | 本说明文档 |
| 4 | `5990f27` | docs | `docs/函数风险分析.md`（实跑 + Top 10 + 人工核查 + 局限） |
| 5 | 本次 | fix | 排序改为等级优先，补充「长函数 vs 复杂函数」回归测试（评审意见） |
| 6 | 本次 | docs | 同步更新排序说明、Top 10 与结论 |

**PR #2 已发起并已按评审意见修改**，CI（Python 3.10 / 3.11 / 3.12）全绿。

---

## 二、已经做完的内容

### 1. 仓库协作准备

| 事项 | 状态 |
|---|---|
| 接受仓库邀请 | ✅ |
| 创建自己的 Issue | ✅ #1 |
| 从 `main` 切出功能分支 | ✅ `feature/risk-functions` |
| 本地环境 `.venv` + `pip install -e .` | ✅ |

### 2. 代码：风险指标（`feat`）

只改 `src/reposcope/static.py`（+54 / −2），**未动 `cli.py`**（按分工由队长整合）。

| 函数 | 作用 |
|---|---|
| `score_risk(complexity, loc)` | `complexity * 3 + loc // 10` |
| `classify_risk(complexity, loc)` | `high` / `medium` / `low` |
| `rank_risky_functions(rows, limit=None)` | 等级降序（high > medium > low）→ 分数降序 → 复杂度降序 → 行数降序 → 路径与行号升序 |

每条函数记录新增 `risk_score`、`risk_level`。阈值提为模块级常量：

```python
RISK_COMPLEXITY_WEIGHT = 3
RISK_LINE_DIVISOR = 10
HIGH_RISK_COMPLEXITY = 15
HIGH_RISK_LINES = 80
MEDIUM_RISK_COMPLEXITY = 8
MEDIUM_RISK_LINES = 40
```

| 条件 | 等级 |
|---|---|
| 复杂度 ≥ 15 **或** 物理行数 ≥ 80 | `high` |
| 复杂度 ≥ 8 **或** 物理行数 ≥ 40 | `medium` |
| 其余 | `low` |

### 3. 测试：17 个新测试（`test`）

`tests/test_static.py`：2 → 19 个；全仓 6 → 23 个。

| 测试类 | 数量 | 覆盖点 |
|---|---:|---|
| `StaticAnalysisTests` | 3 | 原有 2 个 + 校验真实分析结果带风险字段 |
| `RiskScoreTests` | 6 | 分数公式；四组阈值边界（等于 / 差一） |
| `RankRiskyFunctionsTests` | 10 | 等级优先、三级排序、稳定性、`limit` 三种边界、空列表、旧数据兼容、不改入参 |

### 4. 实跑与人工核查（`docs/函数风险分析.md`）

在 `psf/requests@76dfda3` 上运行：

| 文件数 | 函数数 | high | medium | low |
|---:|---:|---:|---:|---:|
| 37 | 711 | 10 | 28 | 673 |

- 前 10 名排名表已写入文档；
- 人工核查 3 个函数（`_encode_files`、`HTTPAdapter.send`、`build_digest_header`），
  逐个拆出复杂度来自哪些 `if` / `for` / `except`，并对照源码判断风险等级是否合理；
- 找到 1 个典型误报 `Session.request`（复杂度 5、行数 97 被判 `high`，等级优先排序后
  位列第 10/711，仍属「仅凭长度入榜」的误报，97 行里 43 行是 docstring）。

---

## 三、还没做的内容

| 事项 | 状态 | 截止 |
|---|---|---|
| 截图（7 张）、`logs/`、`个人提交说明.md`、300 字总结、打包 zip | ❌ 未开始 | 12/20 交组长 |

代码、测试、文档三块已经完成，剩下的只有材料整理。

---

## 四、需要组长配合 / 留意的地方

**1. `cli.py` 需要加两列（该文件归你，我没动）**

```python
FUNCTION_FIELDS = ["path", "function", "line", "end_line", "loc", "arg_count", "complexity"]
```

不改的话 `functions.csv` 不输出 `risk_score` / `risk_level`，功能在报告里体现不出来：

```python
FUNCTION_FIELDS = [..., "complexity", "risk_score", "risk_level"]
```

**2. 统计口径**

- `loc` = `end_line - line + 1`，**物理行**（含 `def`、docstring、空行）。
- 等级判定用 `>=`，边界值归入更高一级。
- 嵌套函数单独成条；父函数复杂度不含子函数体。

**3. 已按评审意见处理的点**

`risk_level` 用阈值 OR 判定、`risk_score` 用加权和，两者口径不同，初版会出现
"等级 high、排名 27" 的矛盾。评审后已改为**等级优先排序**（high > medium > low，
档内再比分数、复杂度、行数），并补了「低复杂度长函数 vs 高复杂度短函数」回归测试：
现在 `high` 一定排在 `medium` 之前，`Session.request` 升到第 10 名。
等级定义本身保持不变。

---

## 五、如何验证

```cmd
git fetch origin
git switch feature/risk-functions
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e .
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

预期：`Ran 23 tests ... OK`。

---

## 六、已知风险与未决问题

| 问题 | 影响 | 处理 |
|---|---|---|
| `cli.py` 未接入新字段 | 中：`functions.csv` 缺列 | 已在第四节点名，组长合并后自行接入 |
| 物理行含注释导致长度虚高 | 低：文档齐全的项目偏高 | 建议后续改 SLOC |
| 材料包（截图/日志/zip） | — | 已单独生成并交付 |
