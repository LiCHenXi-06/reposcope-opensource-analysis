# RepoScope：开源 Python 仓库演化与代码质量分析器

RepoScope 是一个轻量级课程项目。它读取一个 Git 仓库的历史提交，并分析当前
Python 源码，生成 CSV、JSON、Markdown 和图表，用于研究开源项目的演化规律和
潜在维护热点。

## 选题价值

- 对应课程推荐的“分析开源软件历史提交信息”方向。
- 实际使用 Git、GitHub、GitPython、pytest、GitHub Actions 和 matplotlib。
- 项目规模可控，但需求、设计、实现、测试和实验分析都有足够内容。
- 结果可复现，论文中能放入真实表格和折线图，不必编造数据。

## 功能

1. 统计提交次数、作者、月度提交趋势和变更文件。
2. 统计文件新增/删除行数，并识别高频变更文件。
3. 使用 Python AST 分析类、函数、函数长度和圈复杂度。
4. 结合历史变更频率与静态复杂度，生成维护热点排名。
5. 输出 `commits.csv`、`files.csv`、`functions.csv`、`hotspots.csv`、
   `summary.json`、`report.md` 和 PNG 图表。
6. 在 `functions.csv` 中输出函数风险分数与 `high` / `medium` / `low` 风险等级。

## 环境准备

需要 Python 3.10+ 和 Git。先确认：

```powershell
python --version
git --version
```

如果提示找不到命令，先安装 Python 和 Git，并在安装时把二者加入 `PATH`。

### 一键配置 Windows 环境

Windows 用户可以直接双击项目根目录的 `setup-environment.cmd`。脚本会：

1. 按当前用户安装 Python 3.12.10 和最新版 Git for Windows。
2. 把 Python、Git 加入当前用户的 `PATH`。
3. 创建 `.venv` 并安装 RepoScope 与 pytest。
4. 运行编译检查、单元测试，下载 `requests` 并执行第一次分析。

脚本不会修改系统级配置，也不需要管理员权限。下载文件保存在
`.setup-cache`，已加入 `.gitignore`，不会提交到 GitHub。

## 安装

在项目根目录执行：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

macOS/Linux 激活虚拟环境的命令是 `source .venv/bin/activate`。

## 运行测试

```powershell
python -m unittest discover -s tests -v
python -m compileall src
```

如果安装了 pytest，也可以直接用 `python -m pytest` 运行同一组测试。

可选代码检查：

```powershell
python -m ruff check .
```

## 分析示例仓库

推荐分析 `requests`，它的代码量适中，历史数据也足够丰富：

在存放项目的上级目录中，从 GitHub 获取两个仓库：

```powershell
git clone https://github.com/LiCHenXi-06/reposcope-opensource-analysis.git
git clone https://github.com/psf/requests.git
cd reposcope-opensource-analysis
```

项目目录不依赖某台电脑上的本地名称。进入克隆后的仓库根目录，即可运行：

```powershell
python -m reposcope analyze ..\requests --output results --top 20
```

安装成功后也可以直接运行：

```powershell
reposcope analyze ..\requests --output results --top 20
```

打开 `results/report.md` 查看自动生成摘要，打开 PNG 图片查看趋势。论文中的
表格应重新排版，图表应写明数据来源、采集日期和样本范围。

Windows 下也可以完成仓库下载后，直接双击 `run-analysis.cmd`。

### 按月份范围分析

使用 `--since` 和 `--until` 只分析指定月份范围，首尾月份都包含在内：

```powershell
python -m reposcope analyze ..\requests --output results-2023 --since 2023-01 --until 2023-12
```

参数必须是 `YYYY-MM`，且 `--since` 不能晚于 `--until`。只指定一个边界也可以，
例如 `--since 2023-01` 表示分析该月及之后的历史。

## 项目结构

```text
src/reposcope/
  history.py       Git 历史采集与聚合
  static.py        Python AST 静态分析
  hotspots.py      热点排名
  charts.py        图表生成
  report.py        CSV、JSON、Markdown 输出
  cli.py           命令行入口
tests/             单元测试
docs/              报告模板与完成指南
```

## 算法说明

热点分数定义为：

```text
score = 10 * 文件在历史中被提交的次数 + 当前文件的最大圈复杂度
```

该定义只是一个可解释的启发式指标，不表示代码一定有缺陷。论文中必须明确
说明指标含义、局限和验证方法，不能把相关性直接解释为因果关系。

## 提交到 GitHub

组长先创建空仓库，再执行：

```powershell
git init
git add .
git commit -m "feat: initialize repository analyzer"
git branch -M main
git remote add origin https://github.com/<你的账号>/<仓库名>.git
git push -u origin main
```

之后每位成员使用独立分支和 Pull Request。
