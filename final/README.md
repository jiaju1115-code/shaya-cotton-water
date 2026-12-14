# 沙雅县棉田蓝水节省潜力与农业节水技术

**优先用 397 mm 方案做小区试验。** 相对同样 12 次的 400 mm 分灌对照，模拟全年平均节蓝水 1.15%，约 64.95 m³/ha，少灌 32.51 m³/ha。397 mm 组在生理反馈模型中 25 年保产，AquaCrop 7.3 修补版有 2 年减产。没有得到可以向农户承诺的稳产节水率。

[核心成果摘要](reports/核心成果摘要.md) · [完整中文报告](reports/沙雅县棉田蓝水节省潜力与农业节水技术.md) · [Word](reports/沙雅县棉田蓝水节省潜力与农业节水技术.docx) · [PDF](reports/沙雅县棉田蓝水节省潜力与农业节水技术.pdf) · [参数与推导](methods.md) · [交付状态](完成情况.md)

## 先看哪一组

| 比较 | 文件 | 解读 |
|---|---|---|
| 分灌参照，每季真正灌 12 次 | [五目标和七档约束](tables/pulse_objectives.csv) · [全部入选方案](tables/pair_results.csv) · [逐年](tables/pair_annual.csv) | 年均最低蓝水日程为 389 mm，独立模型未能逐年保产 |
| 原模板，135 天有水 | [目标索引](tables/selection.csv) · [汇总](tables/summary.csv) · [逐年](tables/annual.csv) | 原模板若按同样方式重建反馈基准，保产统一日程降幅可达 9.09%，不直接移作分灌结果 |
| 跨版本 | [历次结果](tables/历次研究对照.csv) · [极端日程和分期缺水](tables/models.csv) | 前期是生育季，本轮是生育季加季间补水的全年 |
| 实施与核查 | [分次灌水表](tables/分次灌水日历_mm.csv) · [旧模板及动态日历](tables/灌水日历.csv) · [分灌逐日](tables/pulse_daily.csv.gz) · [原模板逐日](tables/daily.csv.gz) | 年积日转公历已处理闰年。冻结参数见 [frozen.json](tables/frozen.json) |
| 技术与经济 | [独立及组合](tables/pulse_factorial.csv) · [主筛分解](tables/mechanisms.csv) · [收入](tables/pulse_income.csv) · [补偿预算](tables/pulse_budget.csv) | noGain 按持平产量，expected 按模拟产量平均补偿，minimum 为逐年兜底后平均 |
| 风险 | [分灌独立模型](tables/pulse_models.csv) · [全年水盐](tables/pulse_salt.csv) · [参数敏感性](tables/pulse_sensitivity.csv) · [气象分组](tables/pulse_climate.csv) | 同一田块条件下的情景回放，非外部田间验证 |
| 证据 | [来源](data/sources.csv) · [试验日程](data/trials.csv) · [其他田间证据](data/evidence.csv) · [逐点检验](tables/validation.csv) · [误差](tables/scores.csv) | D 与 W 的处理量按原表重建。取值冲突与替代结果单列 |

### 常用编号

| 编号 | 含义 |
|---|---|
| pulse | 分灌参照，400 mm，每 9 天一次 |
| plain-16786 | 分灌库仅调水，400 mm |
| film-17465 | 398 mm 扩膜试验 |
| both-19101 | 优先试验，397 mm，扩膜与缩小表层湿润区 |
| both-12082 | 389 mm，分灌库内反馈模型严格保产的最小蓝水 |
| both-12885 | 387 mm，全年最少灌水 |
| both-7832 | 400 mm，最低蓝足迹、最低总足迹和示例最大部分净收益 |
| both-11977 | 382 mm，每年减产不超过 3% |
| single_plain、both_22385、plain_19988 | 原模板参照、336 mm 探索方案、398 mm 仅调水备选 |
| PI_both_0、roll_both | 原模板组的逐年预知天气方案和三日滚动组合 |

## 从干净环境运行

建议 Python 3.12，实测 3.12.5。命令从仓库根目录执行。Windows 可直接调用虚拟环境的 Python。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r final/requirements.txt
.\.venv\Scripts\python.exe -B -X utf8 final/run.py check
```

Linux 或 macOS 将解释器改为 `.venv/bin/python`。已安装依赖时直接使用下列入口。

```bash
python -B -X utf8 final/run.py check
python -B -X utf8 final/run.py report
python -B -X utf8 final/run.py rebuild
python -B -X utf8 final/run.py full
```

四个入口任选其一。check 离线回读年表，重算关键日程，检查因果性、储水、水盐、单位、价格及筛选约束。report 先检查，再重画全部 PNG/SVG 并生成 Word 和 Markdown。rebuild 在已提交独立模型输出的基础上重算本轮搜索、其余实验与报告，不运行前两个版本的历史搜索。full 还从 [公开镜像](https://github.com/javad-rzvn/fao-AquaCrop/tree/e253f7143ac753f83fff19048b983f46e655290f) 和 [发布资产](https://github.com/KUL-RSDA/AquaCrop/releases/tag/v7.3_typofix) 获取外部源和参数并运行 AquaCrop 对照。外部软件和原论文均未打包。使用者应遵守对应来源的许可与用途限制。

- full 的两个压缩包通过 ac73.py 内的 SHA-256 核对，仅提取所需文件。离线可事先放到 final/cache/python73.zip 和 final/cache/GUI_AC7.3.zip。网络、发布平台或文件哈希改变时不要关闭校验，用 check 或 rebuild 复核存档。缓存只由本次运行使用，不接收他人的 pickle。
- 出图需本机有微软雅黑或 Noto Sans CJK SC 等中文字体。Word 正文小四，西文 Times New Roman、中文宋体。随附 PDF 由 WPS 导出，脚本不依赖办公软件。PDF 和摘要为定稿快照，修改模型后应同时更新文字和 PDF。稿件保留了本版数值解释，代码仅自动更新数据表、公式检查和图像，不会自动改写科研结论。
- 入口在子进程设置数值计算单线程。完整复算会替换 final/tables、figures、reports 中的同名生成物，并在忽略的 cache 中保存搜索池及外部程序工作文件。实际种子与阈值见 [design.json](design.json)，代码版本以 Git 提交为准。只读调用前期函数和输入。

## 模块与结果阅读

1. inputs.py、plant.py 实现同源边界、生理反馈和周期示踪。ac73.py、validate.py 进行独立实现、分期对照及跨试验检验。
2. decision.py 在训练与验证段冻结控制参数。search.py 和 practical.py 做原模板组离散和局部搜索。evaluate.py 汇总并重算。paired.py、near.py 另建分灌组和邻域搜索。challenge.py 保留反例筛选和全部日程。
3. uncertainty.py、water_salt.py、finance.py、operating.py、summary_tables.py 生成敏感性、质量账、经济比较、下界及各版本汇总。verify.py 验收，plots.py 和 write.py 生成图文。
4. 分灌库的配水在 pair_calendar.csv，列 1 至 169 为播种后天数。原模板库按年压缩在 pulses.csv，每项为生育日/水深，旧浮点日程从冻结日历读入。front 和 pulse_front 只保留非支配点。过大的搜索池不上传，可用固定种子生成。表中的空白可能表示不可行、基准零产或没有正节水量，不能按零处理。

| 变量 | 单位与意义 |
|---|---|
| I、winterI、IA | mm，生育季、冬春、全年进田灌水 |
| S0、S、DP、DA | mm，季初、季末储水，季内和全年深排 |
| E、T、ET、offE | mm，季内蒸发、蒸腾、蒸散和季外蒸发 |
| BE、BT、GE、GT、offBE | mm，蓝绿蒸发和蒸腾、季间蓝水蒸发 |
| B、G、BA、GA | mm，生育季和全年蓝绿水蒸散，乘 10 为 m³/ha |
| Y、M、HI、CC、K1…4 | t/ha 籽棉、t/ha 干物质、收获指数、最大冠层、各期平均气孔供水系数 |
| WF、BWF、GWF | m³/t，全年消耗性足迹、蓝足迹、绿足迹 |
| save、loss、dB、dI | 前两列是百分数，后两列是年少耗蓝水、年少灌水 m³/ha，正值表示减产或节省 |
| delta、fee、passNonY | 元/ha 收益变化、年增量成本，产量以外的主筛条件是否通过 |

图 1—3 分别取自 models、validation、stress。图 4、5、8、9 来自 pair_results。图 6 用 bounds 和 pulse_bounds，图 7 用两库前沿，图 10 用 pulse_daily，图 11 用 pair_annual、pulse_sensitivity，图 12 用 pulse_income 和 pulse_budget。完整计算路径见 [plots.py](plots.py)。
