# Task-02 交接说明（组员 A → 组长）

- **投递人**：YuZhai-24（GitHub 账号，原名 tuanyuan8，已改名）
- **接收人**：LiCHenXi-06（组长）
- **日期**：2026-12-10
- **分支**：`feature/risk-functions`
- **关联 Issue**：[#1 Task-02: 函数级风险指标与高风险函数排名](https://github.com/LiCHenXi-06/reposcope-opensource-analysis/issues/1)

---

## 一、进度总览

| # | 提交 | 类型 | 内容 | 状态 |
|---|---|---|---|---|
| 1 | `10fd145` | feat | 函数级风险分数、风险等级、风险排序 | ✅ 已推送 |
| 2 | `009536e` | test | 风险等级边界、排序稳定性、空列表等 16 个测试 | ✅ 已推送 |
| 3 | 本次 | docs | 本说明文档 | ✅ 本轮 |

当前分支相对 `main`：`git log --oneline origin/main..HEAD` 共 2 个代码提交 + 本次文档提交，满足"至少 3 次有意义的提交"。

---

## 二、已经做完的内容

### 1. 仓库协作准备

| 事项 | 状态 |
|---|---|
| 接受仓库邀请 | ✅（此前邀请未接受，导致 push 403，现已解决） |
| 创建自己的 Issue | ✅ #1 |
| 从 `main` 切出功能分支 | ✅ `feature/risk-functions` |
| 本地环境 `.venv` + `pip install -e .` | ✅ |

### 2. 代码：风险指标（提交 1，`feat`）

只改了 `src/reposcope/static.py`（+54 / −2），**没有动 `cli.py`**（避免和其他成员冲突）。

新增 3 个公开函数：

| 函数 | 作用 |
|---|---|
| `score_risk(complexity, loc)` | 计算 `complexity * 3 + loc // 10` |
| `classify_risk(complexity, loc)` | 返回 `high` / `medium` / `low` |
| `rank_risky_functions(rows, limit=None)` | 风险排序：分数降序 → 复杂度降序 → 路径与起始行升序 |

每条函数记录新增 `risk_score`、`risk_level` 两个字段。阈值提成模块级常量：

```python
RISK_COMPLEXITY_WEIGHT = 3      # 复杂度权重
RISK_LINE_DIVISOR = 10          # 行数除数
HIGH_RISK_COMPLEXITY = 15
HIGH_RISK_LINES = 80
MEDIUM_RISK_COMPLEXITY = 8
MEDIUM_RISK_LINES = 40
```

判定规则（OR 关系，边界含等号）：

| 条件 | 等级 |
|---|---|
| 复杂度 ≥ 15 **或** 物理行数 ≥ 80 | `high` |
| 复杂度 ≥ 8 **或** 物理行数 ≥ 40 | `medium` |
| 其余 | `low` |

### 3. 测试：16 个新测试（提交 2，`test`）

`tests/test_static.py` 从 2 个测试扩到 18 个（全仓 6 → 22）。

| 测试类 | 数量 | 覆盖点 |
|---|---:|---|
| `StaticAnalysisTests` | 3 | 原有 2 个 + 校验真实分析出的记录带 `risk_score` / `risk_level` |
| `RiskScoreTests` | 6 | 分数公式；high 边界（15 / 15−1）；high 按行数（80 / 79）；medium 边界（8 / 7）；medium 按行数（40 / 39）；极小函数判 low |
| `RankRiskyFunctionsTests` | 9 | 分数降序；同分比复杂度；再同分比路径/行号；键完全相同的稳定性；`limit` 截断；`limit=0` 与超长 `limit`；负数 `limit` 抛 `ValueError`；空列表；未预计算分数的旧数据；不修改入参顺序 |

任务要求的三项验收点都能对上：

1. **三个等级的边界测试** → `RiskScoreTests` 6 个用例，每个阈值都测了"恰好等于"和"差一"。
2. **排序稳定性测试** → 同分比复杂度、再比路径/行号，键完全相同时保持输入顺序。
3. **空函数列表测试** → `test_empty_list_returns_empty_list`（含 `limit` 变体）。

---

## 三、还没做的内容

| 事项 | 状态 | 备注 |
|---|---|---|
| `docs/函数风险分析.md`（指标设计说明） | ❌ 未开始 | 与本文档分开写，讲算法与设计理由 |
| 在 `psf/requests` 上实跑，产出 Top 10 | ❌ 未开始 | 需要真实数据 |
| 3 个高风险函数人工核查 + ≥1 个误报 | ❌ 未开始 | 报告核心素材 |
| 发起 Pull Request | ❌ 未发起 | 等实跑与核查完再开，避免反复被打回 |
| 截图、日志、`个人提交说明.md`、300 字总结 | ❌ 未开始 | 12/20 打包 |

---

## 四、需要组长配合 / 留意的地方

**1. `cli.py` 需要加两列（该文件归你，我没动）**

```python
FUNCTION_FIELDS = ["path", "function", "line", "end_line", "loc", "arg_count", "complexity"]
```

不改的话 `functions.csv` **不会**出现 `risk_score` / `risk_level`，功能在最终报告里体现不出来。建议追加两列：

```python
FUNCTION_FIELDS = [..., "complexity", "risk_score", "risk_level"]
```

**2. 统计口径（评审时免得来回问）**

- `loc` = `end_line - line + 1`，是**物理行**（含 `def` 行、空行、注释），不是逻辑行。
- 等级判定用 `>=`，边界值归入更高一级。
- 嵌套函数单独成一条记录；父函数复杂度**不含**子函数体（沿用原有实现，未改动）。

**3. 排序可复现**

同分函数按 `-complexity → path → line` 依次比较，输入顺序不影响输出，满足"排名结果可复现"。

---

## 五、如何验证

```cmd
git fetch origin
git switch feature/risk-functions
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e .
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

预期：`Ran 22 tests ... OK`。

也可以只跑本次相关的测试：

```cmd
.venv\Scripts\python.exe -m unittest tests.test_static -v
```

---

## 六、已知风险与未决问题

| 问题 | 影响 | 处理 |
|---|---|---|
| `cli.py` 未接入新字段 | 中：`functions.csv` 缺列 | 已在本文第四节点名，等组长整合 |
| 还没在真实仓库上验证过 | 中：阈值是否合理未知 | 下一轮实跑 `psf/requests` 后人工核查 |
| 本机 DNS 被污染，git 直连 GitHub 不稳定 | 无（与仓库无关） | 本仓库单独配本地代理 |
