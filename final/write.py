from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH as AL
from docx.enum.table import WD_TABLE_ALIGNMENT as TA, WD_CELL_VERTICAL_ALIGNMENT as VA
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement as E
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from lxml import etree as L
import csv, re, statistics

wd=Path(__file__).resolve().parent
name='沙雅县棉田蓝水节省潜力与农业节水技术'
outputs=wd/'tables'
rep=wd/'reports';rep.mkdir(exist_ok=True)
cache=wd/'cache';cache.mkdir(exist_ok=True)
gh='https://github.com/jiaju1115-code/shaya-cotton-water'
def read(file):
    with (outputs/file).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def select(file,**kw):
    return [r for r in read(file+'.csv') if all(str(v)==str(r[k]) for k,v in kw.items())]
sm={r['plan']:r for r in read('pair_results.csv')}
arch={r['plan']:r for r in read('summary.csv')}
md=[]
doc=Document()
sec=doc.sections[0]
sec.page_width=Inches(8.27); sec.page_height=Inches(11.69)
sec.left_margin=sec.right_margin=Inches(.885)
sec.top_margin=sec.bottom_margin=Inches(.85)
sec.footer_distance=Inches(.46)
prop=doc.core_properties
prop.title=name
prop.author='沙雅县棉花水足迹研究小组'
prop.last_modified_by=prop.author
prop.subject='2000—2024 年典型棉田逐日模拟与灌溉日程比较'
prop.keywords='沙雅县, 籽棉, 蓝绿水足迹, 分期灌溉'
prop.comments=''
def el(tag,**kv):
    x=E('w:'+tag)
    for key,v in kv.items(): x.set(qn('w:'+key),str(v))
    return x
for e in sec._sectPr.xpath('./w:docGrid'):e.getparent().remove(e)
def font(obj,size=12,bold=False,cjk='宋体',color='000000'):
    ft=obj.font
    ft.name='Times New Roman'; ft.size=Pt(size)
    ft.bold=bold; ft.italic=False; ft.color.rgb=RGBColor.from_string(color)
    rpr=obj._element.get_or_add_rPr()
    fam=rpr.rFonts
    for attr in list(fam.attrib):
        if 'theme' in attr.lower(): del fam.attrib[attr]
    for a in ('ascii','hAnsi','cs'):fam.set(qn('w:'+a),'Times New Roman')
    fam.set(qn('w:eastAsia'),cjk)
    for sp in rpr.xpath('./w:spacing'):rpr.remove(sp)
    return obj
def style(st,size,bold,before,after,leading=1.1,cjk='宋体',color='000000'):
    if st not in doc.styles:doc.styles.add_style(st,WD_STYLE_TYPE.PARAGRAPH)
    x=doc.styles[st]
    font(x,size,bold,cjk,color)
    pf=x.paragraph_format
    pf.space_before=Pt(before);pf.space_after=Pt(after);pf.line_spacing=leading
    pf.widow_control=True
    for z in x.element.xpath('./w:pPr/w:pBdr/w:bottom'):z.set(qn('w:val'),'nil')
    return x
style('Normal',12,False,0,6,1.18)
style('Title',19,True,0,10,1.1,'宋体')
style('Heading 1',15,True,10,6,1.1,'宋体')
style('Caption',11,True,4,4,1.05,'宋体')
style('表内数据',11,False,0,0,1.04)
style('表注',10.5,False,5,5,1.05)
style('Footnote Text',9.5,False,0,1,1.0)
style('Footer',10.5,False,0,0)
for nm in ('Footnote Reference','Hyperlink'):
    if nm not in doc.styles:doc.styles.add_style(nm,WD_STYLE_TYPE.CHARACTER)
doc.styles['Footnote Reference'].font.superscript=True
doc.styles['Hyperlink'].font.color.rgb=RGBColor.from_string('084F89')
doc.styles['Hyperlink'].font.underline=True
def para(txt,sty='Normal',align=AL.JUSTIFY,keep=False,new=False):
    md.append(({'Title':'# ','Heading 1':'## ','Caption':'### '}.get(sty,''))+re.sub(r'\[(\d+)\]',r'[^\1]',txt))
    p=doc.add_paragraph(style=sty)
    p.alignment=align
    pf=p.paragraph_format
    pf.keep_with_next=keep; pf.keep_together=True
    if new:pf.page_break_before=True; pf.space_before=Pt(0)
    for seg in re.split(r'(\*\*.*?\*\*|\[\d+\])',txt):
        if not seg:continue
        if re.fullmatch(r'\[\d+\]',seg):
            rr=p.add_run(style='Footnote Reference')
            rr._r.append(el('footnoteReference',id=seg[1:-1]))
        elif seg.startswith('**'):
            r=p.add_run(seg[2:-2]);r.bold=True
        else:p.add_run(seg)
    return p
def head(t,new=False):return para(t,'Heading 1',AL.LEFT,True,new)
def cap(t):return para(t,'Caption',AL.LEFT,True)
def table(headers,data,widths,textcols):
    assert sum(widths)==468
    md.append('| '+' | '.join(s.replace('\n',' ') for s in headers)+' |\n|'+'|'.join(['---']*len(headers))+'|\n'+'\n'.join('| '+' | '.join(row)+' |' for row in data))
    tb=doc.add_table(rows=0,cols=len(headers))
    tb.autofit=False;tb.alignment=TA.CENTER
    for j,w in enumerate(widths):tb.columns[j].width=Pt(w)
    pr=tb._tbl.tblPr
    bd=el('tblBorders')
    for side in ['top','left','bottom','right','insideH','insideV']:
        bd.append(el(side,val='single',sz=5,color='D9D9D9'))
    pr.append(bd)
    margin=el('tblCellMar')
    for side,v in [('top',58),('left',85),('bottom',58),('right',85)]:
        margin.append(el(side,w=v,type='dxa'))
    pr.append(margin)
    for i,row in enumerate([headers]+data):
        rr=tb.add_row()
        props=rr._tr.get_or_add_trPr()
        props.append(el('cantSplit'))
        if not i:props.append(el('tblHeader'))
        for j,val in enumerate(row):
            c=rr.cells[j];c.width=Pt(widths[j])
            c.vertical_alignment=VA.CENTER
            bg='E0EDF7' if i==0 else ('F4F8FB' if i%2==0 else 'FFFFFF')
            c._tc.get_or_add_tcPr().append(el('shd',val='clear',fill=bg))
            p=c.paragraphs[0];p.style='表内数据'
            p.alignment=AL.LEFT if j in textcols else AL.RIGHT
            p.paragraph_format.keep_with_next=not i
            font(p.add_run(str(val)),10.5 if not i else 11,not i,'宋体' if i==0 else '宋体')
    return tb
footer=sec.footer.paragraphs[0];footer.style='Footer';footer.alignment=AL.CENTER
rd=footer.add_run();rd._r.append(el('fldChar',fldCharType='begin'))
code=el('instrText');code.set(qn('xml:space'),'preserve');code.text=' PAGE '
rd._r.append(code);rd._r.append(el('fldChar',fldCharType='separate'))
footer.add_run('1');footer.add_run()._r.append(el('fldChar',fldCharType='end'))

def pic(stem,w=6.35):
    path=next((wd/'figures').glob(stem+'_*.png'))
    md.append(f'![图 {stem}](../figures/{path.name})')
    p=doc.add_paragraph();p.alignment=AL.CENTER;p.paragraph_format.keep_with_next=True
    p.paragraph_format.space_after=Pt(0);p.paragraph_format.line_spacing=1.
    p.add_run().add_picture(str(path),width=Inches(w))
def tip(t):para(t,'表注')
def num(v,dec=2):
    a=float(v)
    if abs(a)<0.5*10**(-dec):a=0.
    return f'{a:,.{dec}f}'.replace('-','−')
def rate(v):return num(v)+'%'

def grid(header,rows,widths):
    table(header,rows,widths,{0})
def fig(i,title,ref,w=6.27):
    pic(f'{i:02}',w)
    tip('图 '+str(i)+'　'+title+'。数据来自'+ref+'。')
base='pulse';combo='both-19101';best='both-12082';film='film-17465'
para(name,'Title',AL.CENTER,True)
para('**目前没有足够证据承诺沙雅县棉田在不减产条件下能稳定节省某个比例的蓝水。** 用同一套气象资料，把每季 400 mm 分成 12 次灌入，先规定每年都要保产，再比较可操作的日程。只改日期和剂量，年均少耗蓝水 0.07%。如果扩展膜面并缩小表层湿润带的假设成立，模型内降幅可达 2.39%。独立作物模型仍在部分年份给出减产。')
para('**建议保留现行供水保障，先做 397 mm 小区对照。** 它沿用 12 个灌水日期，仅调整其中三次的水量，同时试验覆膜与湿润带调整。模拟年均少耗蓝水 64.95 m³/ha，少灌 32.51 m³/ha。另一套作物模型在 2005、2019 两年给出约 1% 的减产，值得先查清风险。')
cap('表 1　相对 400 mm 分灌对照的主要结果')
rows=[]
for k,label in [(base,'12 次对照'),('plain-16786','仅调日程'),(film,'扩大膜面'),(combo,'同日组合'),(best,'节蓝水最多'),('both-11977','允许减产 3%')]:
    r=sm[k];rows.append([label,num(r['I'],0),num(r['save']),num(r['dB']),num(r['dI']),num(r['Y']),num(r['WF'],1)])
grid(['情景','季灌水\nmm','节蓝水\n%','少耗蓝水\nm³/ha','全年少灌\nm³/ha','产量\nt/ha','水足迹\nm³/t'],rows,[97,54,58,71,70,49,69])
tip('数据来自 25 年生理反馈模型配对结果。节蓝水率按同年比率取平均。蓝水为灌溉来源的蒸散，足迹为每吨籽棉分摊的全年蓝绿蒸散。以下年均值均按 2000—2024 年等权计算。')
head('为什么前期的节水幅度大得多')
para('同样写作 400 mm，旧项目把水分到 135 天，另一个对照只在 12 天灌水。前者反复湿润表土，改变了蒸发、深层排水和基准产量。旧模型的 12.85% 还假设年初已经知道整季天气。更换生理模型后，若沿用旧模板，统一日程加两项技术可得到 9.09%。但同一方案改与分灌对照比较，平均减产 16.53%。')
para('因此，两套对照都应保留。原模板能够解释前期结果，分次对照更适合检验已有轮灌设备还有多少改进余地。两者都没有使用具体农户的真实水表记录。')

head('1　衡量一块棉田究竟省了多少水',True)
para('棉田的灌水量、实际消耗量和每吨棉花的用水量可能朝不同方向变化。灌溉进入土壤后，一部分蒸发或经植株蒸腾，一部分留在土中或排出根层。研究分别计量这几笔水，把灌溉来源称为蓝水，把降雨来源称为绿水。1 mm 水深在 1 ha 上对应 10 m³。')
para('沿用沙雅代表点 25 年逐日气象，每季从年内第 100 天至第 268 天，依次为苗期 26 天、蕾期 33 天、花铃期 76 天和吐絮期 34 天。核算从播种到次年播种前，含冬春补水。未纳入渠道输配、地下水上升和区域回归水。田块少消耗一立方米，不据此认定流域可重新分配一立方米。[1]')
head('2　缺水怎样影响产量')
para('原模型先规定叶片遮住地面的比例，再累计每日蒸腾估算产量。两块田只要标准化蒸腾总量接近，即使缺水发生在不同阶段，产量也可能相近。为了检验延迟灌水的风险，新模型让缺水先影响叶片和花铃，再影响当日及以后的耗水。')
para('苗期由温度和水分共同控制出苗，蕾期跟踪叶量和花蕾潜力。持续缺水会促使叶片早衰，复水后只能从残存叶量继续生长。花铃期按存活叶量、授粉水分和冷热限制累计可结铃的位置。开花窗口关闭后，晚水可以帮助现有棉铃充实，却无法重新开放早已错过的花期。最终产量取决于累积干物质和真正进入收获部分的比例。[2]')
fig(1,'原模板缩放的产量响应及前期极端延迟日程下的冠层覆盖','三模型同年回放')
para('极端日程下，反馈模型花铃期平均冠层从 72.9% 降到 54.9%，AquaCrop 从 81.0% 降到 60.5%。原模型两者都固定为 87.6%。叶量的差异还会改变土壤受光面积，使作物与土壤对水的竞争延续到后期。')

head('3　独立模型和田间试验给出的检验',True)
para('独立对照使用 AquaCrop 7.3 的公开 Python 源码镜像与发布包中的日历型棉花文件。[3] 统一生育季、最大根深、田持和萎蔫点。该实现自行计算冠层、干物质、收获指数和盐分，保留其气象及土层算法。原发布程序被系统拦截，源码镜像有一处漏传时间变量，按另一调用补齐。该版本未经上游逐字节核验。')
para('极端延迟灌水时，反馈模型平均增产 16.02%，但仅 20 年保产，2022 年减产 12.95%。AquaCrop 平均增产 17.75%，25 年都未减产。独立实现并未否定晚水补偿，反而提示棉花参数、早期土壤储水和开花窗口会左右结论。')
para('为检验绝对量，取南疆农一师 2019 年三组处理检查产量标度，保留原参数。用 2020 年三组及阿瓦提 2019 年未深松对照检查迁移性。依文献日期和剂量重建灌溉，但气象仍为沙雅代表点，缺少原地逐日土壤与气象配套记录。[4]')
fig(2,'七组田间观测与模拟的对应关系，虚线表示完全相等','文献原表与相同日程模拟')
cap('表 2　四组迁移检验的误差')
grid(['模型','产量偏差','产量 MAE','产量 RMSE','蒸散偏差','蒸散 MAE','蒸散 RMSE'],
[[n]+[num(select('scores',model=k,split='transfer',target=v)[0][c]) for v in ['Y','ET'] for c in ['bias','MAE','RMSE']] for k,n in [('original','原模型'),('feedback','生理反馈'),('AC73','AquaCrop')]],[75,57,67,76,57,63,73])
tip('产量单位为 t/ha，蒸散为 mm。偏差为模拟减观测，MAE 表示不计正负的平均误差，RMSE 更重视大误差。资料来自田间对照表与模拟结果。')
para('反馈模型的绝对误差大于原模型。2019 年试验从 330 增至 378 mm，实收从 6.57 降到 6.07 t/ha，反馈模型从 5.35 升到 6.54。频次与定额同时变化，三套模型均未正确还原这一排序。下文按相对响应筛选，无法据此给出可靠的增产承诺。')

head('4　水应该留给哪个生育阶段',True)
para('只有把同一阶段少灌的水在后期补回，才容易区分缺水时点与缺水总量的影响。以下用原模板做机理试验，停灌和集中补水仅用于诊断生理响应，不要求满足后文的设备限制。')
fig(3,'分期减水与吐絮期补水后的籽棉产量','分期停灌、减半和等量补回试验')
para('花铃期灌水减半后，平均产量从 4.84 降至 2.80 t/ha，等量补回只能恢复到 3.54。相反，蕾期减半再补回达到 5.26。南疆田间研究也观察到蕾期轻亏有一定补偿，而开花受损更难弥补。[5] 这里的补偿幅度仍依赖产量结构。')
para('连续 21 天调走 42 mm 与每隔三天分散调走同量水，均在后期补回，产量分别为 4.94 和 4.82 t/ha。两组缺水日期也不同，不能断言持续缺水较轻。模型仍可能高估晚期补灌，尤其在缺少落铃率观测时。')
head('5　从蒸发表面入手')
para('在同样的根区供水量下，可以减小水暴露于空气的面积。新疆试验比较了一膜四行和一膜六行，几何覆盖分别为 75% 和 83%。滴灌常见表层湿润比例约 30% 至 40%。我们把这两个量作为可在田间测量的试验条件。[6]')
para('先假定旧模型的有效抑蒸强度 0.70 对应 75% 的几何覆盖，再按面积折算到 83%。潜在蒸发的透过比例由 0.30 变为 0.225。另将表层湿润区从 40% 缩到 30%，同量灌水集中进入该区。干湿两部分单独计算蒸发，整块根区只收一次水。实际蒸发和总耗水均由模型重算。')
para('沙雅双膜试验记录了土壤水盐和产量变化，但不能据此确定蒸发降幅。阿瓦提 40 cm 深松的累计土壤蒸发少了 17.5%，总蒸散反而多了 6.0%。水可转给根系和蒸腾。因缺少本地温度和根系资料，未把双膜或深松直接折算成节水率。[7]')

head('6　把下一季需要的水算回来',True)
para('每年直接从 300 mm 土壤储水开始会漏算冬春补水。为此，在一米土柱中每天按来源追踪初始水、当季雨和新增灌溉。把季间降雨和蒸发计入后，用灌溉补到下一季的起始状态，再另计淋洗。每年末蓝绿水比例传到下一年。前 24 个季间按实际相邻年份衔接，最后一段接回 2000 年春，求使 25 年首尾水源比例一致的循环初值。')
fig(4,'从播种到次年播前的平均水量收支，季末存水属于跨季转移','分灌基准和 397 mm 组合的年度水账')
para('400 mm 分灌对照季末余水 135.71 mm，跨季毛雨只有 15.43 mm。估计休闲期蒸发 20.97 mm，恢复储水需要 169.83 mm，再加 24.08 mm 淋洗，全年进田约 593.90 mm。冬春补水影响蓝水来源，也会改变实际少灌的数量。')
cap('表 3　生育期蒸散的来源及全年水量变化（mm）')
fields=['initET','rainET','newET','S','DP','winterI']
grid(['方案','季初水消耗','当季雨消耗','当季灌水消耗','末储水','季内渗漏','冬春灌水'],
     [[n]+[num(sm[k][j],1) for j in fields] for k,n in [(base,'400 分灌'),(combo,'397 组合'),(best,'389 组合')]],[71,74,74,84,48,58,59])
tip('前三列之和为生育期蒸散。季初储水同时含往年降雨和灌溉，不能全算为绿水。数据来自年度来源示踪。')
head('降雨的替代空间有多大')
para('按原模板，全年可入土的雨平均为 67.86 mm，其中 63.53 mm 已经蒸散。即使消除全部绿水渗漏，额外可用也只有 4.33 mm。连未入土降雨也收回，上限为 7.08 mm，且要假定每一滴都能一对一替代蓝水。实际将季内毛雨全部入土后，原模板全年蓝水仅少约 0.36 mm。')
para('分灌对照全年绿水蒸散为 65.11 mm，397 mm 组合为 64.73 mm。后者没有靠额外降雨获益。流域外集雨和排水回用缺少汇水面积、原用途、盐度及储存损失信息，未计入新增供水。')

head('7　约束如何改变搜索结果',True)
para('对每个候选，先检查每一年是否达到同年参考产量、季末储水和淋洗要求，再比较耗水。季内总量不超过 400 mm，单次 22.5 至 42 mm，至少间隔 4 天，首水不晚于第 55 天，末水不晚于第 153 天。分灌对照另设最长 11 天。前三阶段平均气孔供水系数和冠层覆盖分别最多低于同年对照 0.03 和 0.05。上述范围是工程与农艺情景，不能当作已核实的当地设备能力。')
para('先穷举四期离散剂量，再以三个独立起点生成日期和剂量，用单次移动、交换配水逐步细化到 1 天和 1 mm。原模板主库共评估 129,017 个候选，另测 23,744 个短间隔组合。分灌另评估 85,452 个候选，含重复点和基准附近的微调。')
fig(5,'同一分灌参照下的措施与目标比较，前四项各自重新优化日程','分灌约束筛选表')
cap('表 4　原模板参照下，不同信息和控制方式的回放')
grid(['策略','季灌水 mm','节蓝水 %','最差减产 %','达标年数'],
[[n,num(arch[k]['I'],1),num(arch[k]['save']),num(arch[k]['worst']),num(arch[k]['pass0'],0)] for k,n in [
('plain_669','四期定额'),('plain_23243','逐日统一'),('both_22385','逐日统一加两项技术'),
('stage_plain','分期阈值'),('roll_both','滚动控制加两项技术'),('PI_both_0','逐年先知加两项技术')]],[156,82,73,87,70])
tip('达标包括产量和非产量约束，最差减产为负表示最不利年份仍增产。表中预知天气和事后选择的日程不代表实时控制。')
para('若取消前三阶段的全部容差，原模板主库未找到逐年满足设备与严格保产条件的固定方案。将末水收紧到第 149 天，保留原容差，最佳已知降幅从 9.09% 降至 7.58%。')

head('8　允许减产后，还有多少空间',True)
para('允许减产是逐年上限。减产 3% 一栏要求 25 年中的每一年都不超过 3%，丰年不能抵消歉年的失败。分灌情景的当前最佳已知结果见表 5。')
cap('表 5　分灌参照下，以最小全年蓝水为目标的候选')
rows=[]
for r in select('pulse_objectives',objective='BA'):
    rows.append([r['cap']+'%',num(r['I'],0),num(float(r['BA'])*10,1),num(r['dB']),num(r['save']),num(r['worst']),num(r['delta'],0)])
grid(['减产上限','季灌水\nmm','年蓝水\nm³/ha','少耗蓝水\nm³/ha','降幅 %','最差减产\n%','收益差\n元/ha'],rows,[70,57,75,74,55,75,62])
tip('结果由同年配对后平均。收益差采用第 12 节的示例价格和技术费用。全部水深和农业收益均按田块口径。')
fig(6,'同一减产上限下，不同参照和信息条件的节蓝水潜力','两组搜索结果')
para('允许少量减产不一定划算。从严格保产到放宽 1%，全年每公顷多省 38.18 m³ 蓝水，但示例净收益从增加 164 元变为减少 252 元。放宽到 10% 后，选择的方案最差实际减产 6.82%，显示灌水间隔、季末储水和阶段性限制也在起作用。')
head('为什么仍不能证明全局最优')
para('即使假设每天都能保持最大叶量，每份蒸腾能够形成的籽棉仍有上限。先把达到目标产量所需的蒸腾集中到单位产量需水最少的日期，再假设所有入土雨都能替代灌溉，忽略土壤蒸发，就得到一个偏低但有效的理论下界。分灌严格保产时下界为 2,400.46 m³/ha，当前方案为 5,515.80 m³/ha，两者相差 3,115.34 m³/ha。57.52% 只是均量比的宽松上限，不可作为生产指标。')

head('9　少灌水、少消耗和高收益的取舍',True)
para('同时列出产量和全年蓝水，可以检查是否还有别的日程既能增产又能少耗水。图 7 的连线只保留当前候选中没有被其他点同时超越的方案。它展示的是平均量，一些满足逐年约束的点在平均量上未必占优。')
fig(7,'两组设备和产量约束下的已知产量与蓝水前沿','全库非支配点与入选日程')
cap('表 6　分灌严格保产时，五个目标对应的最佳已知结果')
grid(['主要目标','季灌水\nmm','年少灌\nm³/ha','少耗蓝水\nm³/ha','蓝足迹\nm³/t','总足迹\nm³/t','收益差\n元/ha'],
     [[n]+[num(sm[k][j],0 if j=='I' else 1) for j in ['I','dI','dB','BWF','WF','delta']] for k,n in [
     (best,'少耗蓝水'),('both-12885','少灌水'),('both-7832','足迹与收益')]],[96,51,62,73,61,62,63])
tip('蓝足迹、消耗性总足迹和示例部分净收益三个目标独立筛选后选中同一日程。全年少灌目标包含跨季补水。数据来自分灌五目标结果表。')
fig(8,'单位产品蓝绿水消耗，分母为各年籽棉产量','分灌方案逐年足迹')
para('追求最低足迹时，模型年均产量达到 6.63 t/ha。分摊到每吨的耗水降到 951.72 m³，但每公顷只少耗 9.93 m³ 蓝水。若管理目标是减少棉田总消耗，单看产品足迹容易高估贡献。')

head('10　先做哪一个田间试验',True)
para('**优先检验 397 mm 组合。** 在同一田块并排保留 400 mm 分灌对照。两者都按 9 天间隔操作，397 mm 组在第 53、62 天各多灌 1 mm，在第 80 天少灌 5 mm。试验组同步检查膜面是否能由 75% 增至 83%，表层实际湿润带能否从 40% 缩至 30%，且深层根系没有因此失水。')
cap('表 7　从播种第 1 天计的灌水日和单次剂量（mm）')
cal={r['plan']:r for r in read('pair_calendar.csv')}
days=[d for d in range(1,170) if float(cal[base][str(d)])>0]
grid(['生育日']+list(map(str,days)),[[n]+[str(int(float(cal[k][str(i)]))) for i in days] for k,n in [(base,'对照'),(combo,'试验')]],[60]+[34]*12)
tip('由逐日日历压缩，未列日期均为零。该方案以播前接近田持为前提。缺墒、出苗不齐或盐分上升时停止照表试验，优先按现场农技要求保苗和洗盐。')
fig(9,'蓝水消耗减少的分项来源，负号表示多耗','蓝水来源逐日示踪')
para('397 mm 方案的生育期土壤蒸发少耗蓝水 131.3 m³/ha。植株多蒸腾 57.8 m³/ha 蓝水，休闲季又多蒸发 8.5 m³/ha 蓝水，净节省约 65 m³/ha。全年深层排水增加约 36 m³/ha，绿水蒸散少了约 4 m³/ha。因此，实际灌水的减少量只有蓝水消耗降幅的一半。')
para('对照不改灌水日期和剂量，只扩大膜面少耗蓝水约 15.2 m³/ha，只缩湿润带约 11.3，两者同时实施约 23.1。仅按 397 mm 调水约 41.4，但只有 1 年符合全部严格条件。三项联合得到 64.95，较三项单独效果之和低约 3 m³/ha。水量效果有重叠，技术的另一项作用是帮助调水后维持产量。')
para('若调整滴灌带成本过高，可先试 398 mm 扩膜方案，全年少耗 54.97 m³/ha 蓝水。若追求最大降幅，389 mm 方案需要 13 次灌水，且在独立模型中有 8 年减产。三种方案都需要田间核实。')

head('11　跨年、跨模型和盐分风险',True)
para('397 mm 组合在改进模型中 25 年均保产，年均产量从 6.23 增至 6.39 t/ha。蓝水节省率中间 80% 的年份范围约为 0.53% 至 1.67%，最小值为 2020 年的 0.50%。按同季降雨排序，较干 7 年平均节省 0.95%，较湿 7 年为 1.36%。')
para('把相同日程送入独立模型，覆盖抑制按最接近的整百分数 77% 测试，未模拟湿润带缩窄。25 年平均增产 1.25%，但 2005 和 2019 年分别减产 1.04% 和 0.99%。原模型不改技术时最差减产 0.66%，加入相同的膜面情景后方能逐年保产。')
fig(10,'2005 年的分灌过程、土壤储水和植株变化，虚线划分生育阶段','反馈模型日值，年份由独立模型的不利结果选定')
para('进一步选出 188 个在技术效果减半时仍能通过两套产量检查的候选。用独立模型先检验共同的不利年 2005，全部出现减产，幅度为 0.14% 至 1.46%。这个反例足以排除它们的逐年保产承诺。该筛查没有用单年结果替代完整候选的 25 年平均。')
para('**反馈控制也不能消除风险。** 按 2000—2014 年调参，2015—2019 年选择规则，冻结后回放 2020—2024 年。统一土壤阈值、分期阈值、考虑近期降雨和三日滚动控制在无技术加成时分别节省 1.24%、−0.31%、−0.32% 和 −1.31%。这些比较沿用原模板参照。')
para('滚动控制只用此前三天的蒸发需求和降雨作短期外推。配合两项技术时，留出五年平均节省 5.31%，均达标。但同样的控制与分灌基准比较，25 年平均减产 10.74%，部分间隔过长。没有真实预报档案，且历史年份曾参与前期设计，属于内部时间检验。')

head('11.1　补水和淋洗能否抵消节水',True)
fig(11,'不同年份的降幅与改变假设后的达标年数','完整天气序列与参数压力测试')
para('397 mm 方案在 24 组参数与结构条件的 600 个年份组合中有 546 个同时达标，389 mm 方案为 443 个。这些条件没有概率权重。若技术作用减半，397 mm 方案仍节省 0.93%，25 年均达标。若作用完全消失，虽仍少耗 0.73%，却有 24 年减产。播前少存 30 mm 时，模型甚至出现出苗失败。零产基准不计算相对减产率，失败年保留。')
para('沙雅海楼试验一次冬灌达 360 mm。水可以带盐进入，也能通过渗漏带盐离开。仅维持水量不代表盐分安全。主筛以灌溉水电导率 1.5 dS/m 为情景，按 FAO 普通地面灌溉关系预留约 4.05% 的淋洗分数。因滴灌湿润体并不均匀，另用完全混合盐质量账作压力测试。[8]')
cap('表 8　不同来水盐度下，完全混合压力测试的结果')
salt=read('pulse_salt.csv')
def saltrow(k,v):
    return [r for r in salt if r['plan']==k and r['rule']=='mix' and float(r['ECw'])==v]
grid(['灌溉水电导率\ndS/m','对照加洗\nmm','397 加洗\nmm','全年少灌\nm³/ha','蓝水少耗\nm³/ha'],[[str(ec)]+[num(statistics.mean(float(r[field]) for r in saltrow(k,ec))) for k,field in [(base,'extra'),(combo,'extra'),(combo,'dI'),(combo,'dB')]] for ec in [.5,1.5,3.]],[113,86,86,92,91])
tip('加洗为主筛之外每年另加的等额水深。数据来自盐质量压力试验，假定盐分充分混合且排水通畅。用饱和水量稀释所得电导率仅作筛查，不能代替根区实测值。')
para('在中间水质情景下，主筛洗盐量不足以通过完全混合检验。对照与试验若都补足，年灌水分别达到 667.68 和 659.17 mm。两者之间仍有差额，但都高于只按淋洗分数估算的用水。若试验地相对对照另需超过 3.25 mm 的额外淋洗，主筛下的少灌收益就会被抵消。')
para('计算假设盐不随蒸散离开，未联立模拟盐分对连续多年产量的损害。缺少当地排水盐度、地下水埋深和盐带位置时，不能据表 8 直接开出冬灌定额。')

head('12　农户收益与补偿',True)
para('农户是否愿意采用方案，取决于售棉收入、按量少交的水费和新增成本。用新疆 2025 年 11 月一周机采籽棉均价 6.21 元/kg，以及于田县经济作物水价 0.1471 元/m³ 举例。后者仅为异地参照。若按亩收费且无法退费，边际水费节约取零。[9]')
para('地膜升级按年增 300 元/ha，湿润带改造按年增 180 元/ha，含设备折旧和维护。当地实际差价未知。新疆地方机采棉原地膜费曾约 62 元/亩，阿克苏对符合条件的加厚高强地膜有过 30 元/亩补贴。扩大膜面未必符合资格，未预先扣减。[10]')
fig(12,'收益变化及按每公顷预算可支持的蓝水节省，右图计入模拟产量差','分灌方案部分预算和补偿筛选')
cap('表 9　不同收入假设下的年增量（元/ha，末列为元/m³ 蓝水）')
inc={r['plan']:r for r in read('pulse_income.csv')}
grid(['方案','技术费','节省水费','净收益差','保产补偿','补偿单价'],[[n,num(inc[k]['fee'],0),num(float(sm[k]['dI'])*.1471),num(inc[k]['delta']),num(inc[k]['noGain']),num(inc[k]['flat_dB'])] for k,n in [(film,'398 覆膜'),(combo,'397 组合'),(best,'389 组合')]], [90,60,82,81,78,77])
tip('净收益差计入模拟增产。保产补偿假设产量刚好与对照持平，以技术费扣实际水费节省计算。未计无法核实的额外作业成本。')
para('397 mm 组合若实现模型产量，扣除技术费后平均多得 531 元/ha，不需补偿。若只保产，按量水费只省 4.78 元/ha，最低补偿约 475 元/ha。技术费 480 元需增产约 77 kg/ha 才能自行回本。若允许减产 3%，最佳节蓝水方案平均少得 797 元/ha，每少耗一立方米蓝水至少补 3.56 元。')
para('建议先按同田对照核验产量、节水和盐分，再取新增成本减去新增售棉收入及水费节约的正部作为最低补偿。预算有限时，在通过验收的组合中按单位补偿取得的实测节水量排序。按年兜底与多年平均结算要分开，不能把田块蒸散差直接作为可交易水权。')

head('13　研究结论与实施边界',True)
cap('表 10　前期研究和本轮主要结果对照')
grid(['阶段及方案','参照','节蓝水率','结论适用范围'],[
['原 B193','原模型 400','3.62%','生育期，平均减产 1.60%'],
['逐年先知','原模型 400','12.85%','生育期，依赖极端延迟'],
['保护前三期','原模型 400','0.84%','逐年先知，总量受限'],
['统一固定日程','原模型 400','0.05%','保护前三期的固定方案'],
['额外抑蒸假设','原模型 400','3.50%','潜在蒸发额外降低 15%'],
['336 mm 组合','原模板全年','9.09%','反馈模型，最长间隔 21 天'],
['389 mm 组合','分灌全年','2.39%','反馈模型，13 次灌水'],
['397 mm 试验','分灌全年','1.15%','保留日期，独立模型两年减产']
],[114,91,72,191])
tip('前五行引用历史成果，后三行来自本轮配对试验。不同核算边界、模型及比较对象之间不能直接相减。')
para('**生产决策应先确认现行日程。** 如果田间已是分次滴灌，不应拿日均摊水的结果作为实施目标。本轮没有找到能够在三套模型、所有年份与水盐假设下保证不减产的正节水方案。继续扩大启发式搜索不能弥补田间证据的缺口。')
para('**优先开展小区验证。** 以现行灌溉为对照，在同一土类中随机重复布置 397 mm 组合、398 mm 扩膜和只调水三个处理。同步记录滴头流量、湿润带宽度、苗数、叶面积、落铃、蒸发与蒸腾、根区水盐、季末储水、冬灌排盐和实际收购单。分开记录材料、人工、电费和地膜回收。')
para('只有在不增加盐害风险、实收产量稳定且取水与消耗均能核实时，才讨论扩大面积。若仍然出现频次与产量的反向响应，应优先用同地实测重新标定冠层、根区与生殖发育。')
head('参考文献与数据说明')
para('引用采用页下注。完整题录、原文链接、试验处理和提取位置随文提供。模型边界、参数依据、无解情景和下界推导另见方法附录。对照表保留计算精度，正文四舍五入可能造成末位差异。','表注')
tip('主要资料包括 FAO AquaCrop 7.3、FAO 灌溉排水文集第 29 与 56 号、杜江涛等南疆滴灌试验、王亮等阿瓦提深松试验、沙雅冬灌与双膜试验、新疆财政厅和于田县公开价格资料。')
md.append('[方法与参数附录](../methods.md) · [文献登记](../data/sources.csv) · [田间证据](../data/evidence.csv) · [逐日日程](../tables/分次灌水日历_mm.csv)')

doc.save(cache/'body.docx')
W='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
R='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
PR='http://schemas.openxmlformats.org/package/2006/relationships'
CT='http://schemas.openxmlformats.org/package/2006/content-types'
def xml(z):return L.tostring(z,encoding='UTF-8',xml_declaration=True,standalone=True)
notes=L.Element('{'+W+'}footnotes',nsmap={'w':W,'r':R})
links=L.Element('{'+PR+'}Relationships',nsmap={None:PR})
for num,kind in [(-1,'separator'),(0,'continuationSeparator')]:
    n=el('footnote',id=num,type=kind);notes.append(n)
    p=el('p');n.append(p);ppr=el('pPr');p.append(ppr)
    ppr.append(el('spacing',before=0,after=0,line=240,lineRule='auto'))
    r=el('r');p.append(r);r.append(el(kind))
def note(num,parts):
    n=el('footnote',id=num);notes.append(n)
    p=el('p');n.append(p)
    pp=el('pPr');p.append(pp);pp.append(el('pStyle',val=doc.styles['Footnote Text'].style_id))
    rr=el('r');p.append(rr)
    rp=el('rPr');rr.append(rp);rp.append(el('rStyle',val=doc.styles['Footnote Reference'].style_id))
    rr.append(el('footnoteRef'))
    for part in parts:
        if isinstance(part,tuple):
            s,href=part
            id='rId'+str(len(links)+1)
            L.SubElement(links,'{'+PR+'}Relationship',Id=id,Type=RT.HYPERLINK,Target=href,TargetMode='External')
            par=el('hyperlink');par.set(qn('r:id'),id);p.append(par)
        else:s=part;par=p
        r=el('r');par.append(r);pr=el('rPr');r.append(pr)
        if isinstance(part,tuple):pr.append(el('rStyle',val='Hyperlink'))
        pr.append(el('rFonts',ascii='Times New Roman',hAnsi='Times New Roman',eastAsia='宋体'))
        pr.append(el('sz',val=19))
        t=el('t');t.set(qn('xml:space'),'preserve');t.text=s;r.append(t)
with (wd/'data/sources.csv').open(encoding='utf8') as f:
    refs={r['id']:r for r in csv.DictReader(f)}
sources=[]
for group in ['H NASA','AC AQ AN','AP AM','D W','L','F G C','S T','SW R Q','P V','M J']:
    parts=[' ']
    for key in group.split():
        rec=refs[key]
        parts+= [(rec['source'],rec['url']),'。']
    sources.append(parts)
md.append("## 引用资料")
for i,parts in enumerate(sources,1):
    note(i,parts)
    md.append('[^'+str(i)+']: '+''.join(s if isinstance(s,str) else '['+s[0]+']('+s[1]+')' for s in parts))
(rep/(name+'.md')).write_text('\n\n'.join(md)+'\n',encoding='utf8')
with ZipFile(cache/'body.docx') as z:files={f:z.read(f) for f in z.namelist()}
rels=L.fromstring(files['word/_rels/document.xml.rels'])
L.SubElement(rels,'{'+PR+'}Relationship',Id='rIdStudyFootnotes',Type=RT.FOOTNOTES,Target='footnotes.xml')
types=L.fromstring(files['[Content_Types].xml'])
L.SubElement(types,'{'+CT+'}Override',PartName='/word/footnotes.xml',ContentType='application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml')
files.update({'word/_rels/document.xml.rels':xml(rels),'[Content_Types].xml':xml(types),'word/footnotes.xml':xml(notes),'word/_rels/footnotes.xml.rels':xml(links)})
with ZipFile(rep/(name+'.docx'),'w',compression=ZIP_DEFLATED) as z:
    for f,v in files.items():z.writestr(f,v)
print('DOCX',len(doc.tables),'tables',len(doc.paragraphs),'paragraphs',sum(len(re.findall('[一-龥]',p.text)) for p in doc.paragraphs),'Chinese characters')
