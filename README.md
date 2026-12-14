# 沙雅县棉花水足迹与分期灌溉优化

## 最终研究结果

**棉田逐年保产时，最多能减少多少蓝水消耗？** 以 2000—2024 年相同天气和 400 mm、12 次分灌情景比较，生理反馈模型里仅调整日程年均节蓝水 **0.07%**。扩大膜面并缩小表层湿润带的假设成立时，当前找到的最佳固定方案为 **2.39%**。独立作物模型没有确认其逐年保产。现阶段没有可以向农户承诺的稳产节水比例。

**优先做 397 mm 小区试验。** 在 12 次分灌中调整 3 次剂量，同时检验膜面与湿润带。模型年均少耗蓝水 64.95 m³/ha，少灌 32.51 m³/ha。独立对照在 2005 和 2019 年出现约 1% 的减产。要先核查实收产量、播前墒情、排盐和成本，再讨论推广。

[简短摘要](final/reports/核心成果摘要.md) · [中文报告](final/reports/沙雅县棉田蓝水节省潜力与农业节水技术.md) · [Word](final/reports/沙雅县棉田蓝水节省潜力与农业节水技术.docx) · [PDF](final/reports/沙雅县棉田蓝水节省潜力与农业节水技术.pdf) · [逐日日程](final/tables/分次灌水日历_mm.csv) · [复现说明及结果索引](final/README.md) · [完成情况](final/完成情况.md)

| 版本 | 用途 | 入口 |
|---|---|---|
| 成员 A 与成员 B | 原模型和四期灌水方案 B193 | [原始复现入口](reproduce.py) |
| potential | 在原模型下探索日程、先知条件、反馈与理论下界 | [第二阶段](potential/README.md) |
| final | 增加作物反馈、独立实现、分灌对照、跨季水盐和经济分析 | [最终研究](final/README.md) |

前期 12.85% 是预知天气时的生育期结果。原 400 mm 文件有 135 个实际灌水日。新一轮保留该比较，另建 12 次分灌的生产参照，按全年核算。两组对照不能直接互换。分灌参照仍需当地田间记录核实。

在仓库根目录安装依赖后可离线核验，无需重跑历史实验。

```bash
python -m pip install -r final/requirements.txt
python -B -X utf8 final/run.py check
```

## 扩展研究

[蓝水节省潜力再评估](potential/README.md) 扩大四期搜索范围，将日程细化到 169 天，并检验固定日程、因果动态控制和抑蒸情景。逐年提前知道天气、按原模板供水能力、保产且不透支末储水时，当前找到的日程平均少耗蓝水 12.85%。额外要求不加灌并保护前三期后，逐年方案平均降幅缩至 0.84%。田间最大值仍未确定。

可查看 [中文研究总结](potential/reports/中文研究总结.md)、[七档约束结果](potential/published/七档蓝水节省率_百分数.csv)、[逐年核算](potential/published/关键方案逐年核算.csv) 和 [逐日对照表](potential/published/逐日灌溉对照.csv)。根目录原复现命令保持不变，扩展入口为 `python -B potential/run_all.py`。

## 初版的 229 个日程

在 1 公顷棉田上，同样灌水 400 mm，什么时候灌更有利于兼顾产量和耗水？本项目将成员 A 的逐日作物模型和成员 B 的蓝绿水核算、分期灌溉优化连成一套可离线复现的 Python 程序。使用沙雅县代表点 2000—2024 年的 [NASA POWER](https://power.larc.nasa.gov/) 逐日气象，各年从相同的初始土壤储水量独立起算。所有产量均指籽棉。

**主要结果**　2015 年的 32 个等水量日程中，有 7 个相对基准同时增产并减少蓝水消耗。B146 增产 0.49%，蓝水消耗降低 1.33%。若每年减产都不能超过 3%，固定日程 B193 在 25 个模拟年均达标，平均少耗蓝水 3.62%。在初版候选中，没有一个替代日程能在所有年份同时不减产且少耗蓝水。上述结果只用于筛选田间试验方案。

## 复现

本研究用 Python 3.12.5 验证。建议在虚拟环境中安装锁定版本。绘图需要一款可用中文字体，例如微软雅黑、黑体或 Noto Sans CJK SC。

```bash
git clone https://github.com/jiaju1115-code/shaya-cotton-water.git
cd shaya-cotton-water
python -m venv .venv
```

在 Windows PowerShell 中运行 `.\.venv\Scripts\Activate.ps1`，在 macOS 或 Linux 中运行 `source .venv/bin/activate`，再执行以下命令。

```bash
python -m pip install -r requirements.txt
python -B -X utf8 reproduce.py --rerun-a --compare
```

程序先核验 A 的 11 个固定文件并运行单元测试，再于副本重算 A 的原情景，接着完成 B 的 229 个日程 × 25 年模拟、优化、敏感性分析和绘图。最后读回 967,525 条逐日记录，检查水量守恒、产量约束和非支配解，并对照 [43 份参考文件的 SHA-256](checks/study_sha256.json)。依赖安装好后无需联网。

- 运行 `python -B reproduce.py` 可以跳过 A 原脚本的单独复跑和逐字节比较，仍会调用 A 的计算核心并执行数值检查。跨平台浮点差异可能影响严格哈希比对。
- 单独执行 `python -B -m pytest -q` 可快速检查核心公式。可选的 `python -B -m member_b.audit --calibrate` 会在副本中重做耗时的参数搜索。
- 所有新产物写入被 Git 忽略的 `build/`。A 的历史脚本会在执行时写文件，请使用统一入口，保留 `member_a/` 中的参考文件。

## 代码与证据

| 目录或入口 | 内容 |
| --- | --- |
| [member_a](member_a/) | 逐日气象、[作物模型](member_a/run_model.py)、[参数搜索](member_a/calibrate.py)、原图表脚本及核对用结果 |
| [member_b](member_b/) | [模型适配](member_b/adapter.py)、[分源水量平衡](member_b/balance.py)、[日程设计](member_b/design.py)、[方案筛选](member_b/analysis.py)、[敏感性分析](member_b/sensitivity.py)与[结果复核](member_b/verify.py) |
| [实验设置](configs/experiment.json) · [数据字典](docs/数据字典.md) | 管理期、初始水源比例、产量约束、字段和单位 |
| [示例表](examples/) | [2015 年分期结果](examples/reference_stages.csv)、[当年约束解](examples/reference_solutions.csv)、[跨年固定日程](examples/robust_same_template.csv)、[逐年比较](examples/paired_calendars.csv) |
| `build/data/` · `build/outputs/` | 日程模板、逐日分源表、季节汇总、帕累托前沿、推荐日程与参数检验 |
| `build/figures/` · `build/audit/` | 11 组 PNG 和 SVG 图、原模型复跑对照、读回检查和结果摘要 |

## 核算与解释

1. **成员 A** 依据 [FAO-56](https://www.fao.org/4/x0490e/x0490e00.htm) 计算参考蒸散，分别模拟土壤蒸发和作物蒸腾，借鉴 [AquaCrop 的生物量计算思路](https://www.fao.org/aquacrop/overview/calculation-scheme/en/)估算籽棉产量。这里使用自建模型，生育期为年积日 100—268。
2. **成员 B** 每日将有效降水和灌溉计入不同来源的储水，按混合比例分摊蒸发、蒸腾和深层渗漏。参考[分源水量平衡](https://doi.org/10.1016/j.advwatres.2019.05.012)和[水足迹核算手册](https://ayhoekstra.nl/pubs/Hoekstra-et-al-2011-TheWaterFootprintAssessmentManual.pdf)，蓝水消耗为来自灌溉及地下水的蒸散量，消耗性水足迹为 10 × 全季蒸散量（mm）÷ 籽棉产量（t/ha），单位 m³/t。灰水未核算。
3. **优化** 固定各期内施水日期与相对权重，改变苗、蕾、花铃、吐絮四期的水量，在候选中筛选高产、低蓝水消耗和低单位水足迹的非支配方案。分别在减产不超过 0%、1%、3%、5% 时选出蓝水消耗最低的日程，再以各年同一基准复核。候选集内最优不保证全局最优。
4. **基准核对** `I400_N12` 的 N12 是原模型标签，实际生成 11 个轮灌块。历史 `member_a/results/daily_2015_400_12.csv` 对应 450 mm。程序重建 400 mm 基准，输出至 `build/data/corrected_daily_2015_400_12.csv`。2015 年基准 ET 为 571.43 mm，籽棉产量 5.8428 t/ha，消耗性水足迹 978.01 m³/t。
5. **适用边界** 初始 300 mm 储水暂按绿水、蓝水各半分配。蓝绿份额受初始来源假设影响。灌入量、蒸散消耗与渠首取水要分别理解。模型缺少独立田间验证，未覆盖盐分淋洗、输水损失和经济补偿。
