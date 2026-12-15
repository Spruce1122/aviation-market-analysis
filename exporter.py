from io import BytesIO
import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from engine import DIMENSIONS, SCHEMES, indicator_names

def build_results_excel(panel, standardized, params, results, target_year: int, version: str):
    notes=pd.DataFrame([
        ["数据版本",version],
        ["评价年度",target_year],
        ["指标体系","五个一级维度、20项二级指标。宏观→微观→技术→政策→社会文化。"],
        ["有效门槛","每个一级维度至少3/4项二级指标有效；综合排名要求所有已激活维度均有效。"],
        ["零值处理","航空客运量、全球航空承运人起飞架次和CORSIA暴露度原始0值按缺失处理；STRI的0值保留为有效值。"],
        ["低频指标","国际旅游出入境总人次采用5年滚动均值，窗口至少3个有效年度；2023年对应2019—2023年。基尼系数采用2019—2023窗口内最近可得值，并保留实际观测年份。"],
        ["标准化","1%/99%缩尾；规模指标ln(1+x)；正负方向统一；Min-Max转换为0—100分。"],
        ["赋权方案","等权重法、修订熵权法、AI-Agent法、纯两级熵权法。"],
        ["熵权参考样本","2019—2023国家均值；维度内样本要求本维度至少3项有效；一级熵权采用五维共同有效样本。"],
        ["AI-Agent权重","按系统预设的三个Agent对一级维度和二级指标的1—5分评分归一化；当前单Sheet上传文件不包含可编辑Agent评分表。"],
        ["逐项加入顺序","五个维度按宏观、微观、技术、政策、社会文化；维度内按目标年度有效国家数从高到低。"],
        ["阶段排名","某维度累计纳入3项指标后激活；国家在已激活维度中至少3项有效才参与当阶段排名。"],
        ["名次变化","相邻阶段名次变化=上一阶段排名−本阶段排名；正值表示上升。另计算共同国家样本内的名次变化。"],
        ["期间评分","近三年至少2个年度有效；近五年至少3个年度有效；对有效年度得分取均值。"],
        ["注意","输出表保留原始值、处理值、观测年份和数据状态，便于审计追溯。"],
    ],columns=["项目","说明"])

    # User-friendly labels for raw/standardized data.
    raw=panel.copy().rename(columns={
        "iso3":"ISO3代码","country_zh":"国家中文名","country_en":"国家英文名","year":"年份",
        "gdp_pc":"人均GDP（现价美元）","gdp_growth":"GDP年增长率",
        "final_consumption_gdp":"最终消费支出占GDP比重","gdp_total":"GDP总量（现价美元）",
        "air_passengers":"航空客运量_评分用值","air_passengers_raw":"航空客运量_WDI原始值",
        "carrier_departures":"全球航空承运人起飞架次_评分用值","carrier_departures_raw":"起飞架次_WDI原始值",
        "tourism_expenditure":"国际旅游支出","inbound_visitors":"国际旅游入境人数",
        "outbound_visitors":"国际旅游出境人数","tourism_visitors_total":"国际旅游出入境总人次",
        "internet_use":"互联网使用率","hightech_exports":"高技术出口额（现价美元）",
        "scientific_papers":"科技论文篇数","papers_per_million":"科技论文每百万人",
        "tfp":"全要素生产率（TFP）","wui":"世界不确定性指数（WUI）",
        "energy_cost_6":"能源成本暴露（EnergyCost_6）","corsia_exposure":"CORSIA覆盖暴露度_评分用值",
        "corsia_exposure_raw":"CORSIA覆盖暴露度_原始值","stri_air_0_1":"航空运输STRI",
        "population_growth":"人口增长率","gini":"基尼系数_评分用值","gini_raw":"基尼系数_WDI原始值",
        "gini_observation_year":"基尼系数_观测年份","life_expectancy":"预期寿命",
        "population_total":"人口总数","is_proxy":"CORSIA代理值标记","source_year":"CORSIA来源年份",
        "is_estimate":"STRI估算标记",
    })
    std=standardized.copy().rename(columns={
        "iso3":"ISO3代码","country_zh":"国家中文名","country_en":"国家英文名","year":"年份"
    })
    # Indicator coverage counts for the selected year.
    target=standardized[standardized["year"]==target_year]
    cov=[]
    for dim,inds in DIMENSIONS.items():
        for name,key,direction,transform in inds:
            n=int(target[name+"_标准化得分"].notna().sum())
            cov.append({"一级维度":dim,"二级指标":name,"指标方向":direction,
                        f"{target_year}年有效国家数":n,"目标年度缺失国家数":len(target)-n,
                        "目标年度覆盖率":n/len(target) if len(target) else None})
    coverage=pd.DataFrame(cov)
    # Add actual ranking detail and final ranking summary.
    final_detail=results["final_detail"].copy()
    if len(final_detail):
        final_detail=final_detail.rename(columns={"iso3":"ISO3代码","country_zh":"国家中文名","country_en":"国家英文名"})
    stage_detail=results["stage_detail"].copy()
    wide=results["rank_wide"].copy()
    counts=results["counts_df"].copy()
    annual=results["annual_final"].copy().rename(columns={"iso3":"ISO3代码","country_zh":"国家中文名","country_en":"国家英文名","year":"年份"})
    agent_scores=results["agent_scores"].copy()
    agent_dim=results["agent_dim"].copy()
    weights=results["weight_df"].copy()
    entropy=results["entropy_diag"].copy()
    order=results["order_df"].merge(results["coverage_df"],on=["一级维度","二级指标"],how="left")

    sheets=[
        ("00_计算说明",notes),
        ("01_原始数据",raw),
        ("02_标准化数据",std),
        ("03_标准化参数",params),
        ("04_指标覆盖率",coverage),
        ("05_四套方案权重",weights),
        ("06_AI-Agent评分",agent_scores),
        ("07_AI-Agent一级评分",agent_dim),
        ("08_熵权计算诊断",entropy),
        ("09_指标加入顺序",order),
        ("10_国家年度得分",annual),
        ("11_最终排名与维度得分",final_detail),
        ("12_20阶段逐项排名",stage_detail),
        ("13_阶段排名变化宽表",wide),
        ("14_各阶段有效国家数",counts),
    ]
    bio=BytesIO()
    with pd.ExcelWriter(bio,engine="openpyxl") as writer:
        for name,df in sheets:
            df.to_excel(writer,sheet_name=name,index=False,startrow=2)
    bio.seek(0)
    wb=load_workbook(bio)
    for ws,(name,df) in zip(wb.worksheets,sheets):
        ws.freeze_panes="A4"
        ws.auto_filter.ref=ws.dimensions
        ws.sheet_view.showGridLines=False
        ws.cell(1,1,f"国家航空市场吸引力评价｜{name}")
        ws.cell(1,1).font=Font(name="微软雅黑",size=14,bold=True,color="FFFFFF")
        ws.cell(1,1).fill=PatternFill("solid",fgColor="1F4E78")
        ws.merge_cells(start_row=1,start_column=1,end_row=1,end_column=max(1,ws.max_column))
        ws.row_dimensions[1].height=26
        ws.cell(2,1,"自动生成的计算底稿；请保留原始来源和观测年份以便追溯。")
        ws.cell(2,1).font=Font(name="微软雅黑",size=9,color="666666",italic=True)
        ws.merge_cells(start_row=2,start_column=1,end_row=2,end_column=max(1,ws.max_column))
        for cell in ws[3]:
            cell.font=Font(name="微软雅黑",size=9,bold=True,color="FFFFFF")
            cell.fill=PatternFill("solid",fgColor="4472C4")
            cell.alignment=Alignment(horizontal="center",vertical="center",wrap_text=True)
        ws.row_dimensions[3].height=32
        for col in range(1,ws.max_column+1):
            header=str(ws.cell(3,col).value or "")
            width=16
            if any(k in header for k in ["指标","维度","说明","来源","口径","名称"]): width=28
            if "国家中文名" in header: width=16
            if "国家英文名" in header: width=22
            if any(k in header for k in ["得分","权重","覆盖率","变化"]): width=18
            ws.column_dimensions[get_column_letter(col)].width=width
    out=BytesIO()
    wb.save(out)
    out.seek(0)
    return out.getvalue()
