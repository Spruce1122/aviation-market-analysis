from __future__ import annotations

import hashlib
import logging
from datetime import datetime
from io import BytesIO
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))

from engine import (
    DIMENSIONS,
    SCHEMES,
    read_template_workbook,
    standardize_panel,
    calculate_all,
)
from exporter import build_results_excel


st.set_page_config(
    page_title="国家航空市场吸引力评价系统",
    page_icon="✈️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container {max-width: 1500px; padding-top: 1.25rem; padding-bottom: 2.5rem;}
    [data-testid="stSidebar"] {background: #f5f7fb; border-right: 1px solid #e7ebf2;}
    [data-testid="stMetric"] {background: #ffffff; border: 1px solid #e7ebf2; border-radius: 12px; padding: 12px 15px;}
    [data-testid="stDataFrame"] {border: 1px solid #e7ebf2; border-radius: 10px;}
    .hero {padding: 1.3rem 1.5rem; border-radius: 16px; background: linear-gradient(115deg,#102b4e,#1c5270); color: white; margin-bottom: 1rem;}
    .hero h1 {font-size: 1.9rem; margin: 0 0 .35rem 0; color: white;}
    .hero p {margin: 0; color: #dbe8f3; font-size: .98rem;}
    .section-note {color: #64748b; font-size: .9rem;}
    .dim-card {border: 1px solid #e6ebf2; border-radius: 12px; padding: 12px 14px; background: white; margin-bottom: .5rem;}
    .dim-title {font-weight: 700; font-size: 1rem; margin-bottom: .25rem;}
    div[data-testid="stAlert"] {border-radius: 10px;}
    </style>
    """,
    unsafe_allow_html=True,
)

SOURCE_LINKS = {
    "UN Tourism": "https://www.untourism.int/tourism-statistics/tourism-statistics-database",
    "Penn World Table 11.0": "https://www.rug.nl/ggdc/productivity/pwt/?lang=en",
    "World Uncertainty Index": "https://worlduncertaintyindex.com/data/",
    "EIA/FRED Brent": "https://fred.stlouisfed.org/series/DCOILBRENTEU",
    "ICAO CORSIA": "https://www.icao.int/CORSIA/CCR",
    "OECD STRI": "https://data-explorer.oecd.org/vis?df%5Bag%5D=OECD.TAD.TPD&df%5Bds%5D=DisseminateFinalDMZ&df%5Bid%5D=DSD_STRI_POLICY%40DF_STRI_POLICY_MAIN",
}

INDICATOR_META = {
    "人均GDP（现价美元）": ("正向", "ln(1+x)", "WDI · NY.GDP.PCAP.CD"),
    "GDP年增长率": ("正向", "线性", "WDI · NY.GDP.MKTP.KD.ZG"),
    "最终消费支出占GDP比重": ("正向", "线性", "WDI · NE.CON.TOTL.ZS"),
    "GDP总量（现价美元）": ("正向", "ln(1+x)", "WDI · NY.GDP.MKTP.CD"),
    "航空客运量": ("正向", "ln(1+x)", "WDI · IS.AIR.PSGR"),
    "全球航空承运人起飞架次": ("正向", "ln(1+x)", "WDI · IS.AIR.DPRT"),
    "国际旅游支出": ("正向", "ln(1+x)", "UN Tourism"),
    "国际旅游出入境总人次": ("正向", "ln(1+x)", "UN Tourism"),
    "互联网使用率": ("正向", "线性", "WDI · IT.NET.USER.ZS"),
    "高技术出口额（现价美元）": ("正向", "ln(1+x)", "WDI · TX.VAL.TECH.CD"),
    "科技论文每百万人": ("正向", "ln(1+x)", "WDI / 项目组计算"),
    "全要素生产率（TFP）": ("正向", "线性", "Penn World Table 11.0"),
    "世界不确定性指数（WUI）": ("负向", "线性", "World Uncertainty Index"),
    "能源成本暴露（EnergyCost_6）": ("负向", "线性", "项目组计算 · EIA/FRED + WDI"),
    "CORSIA覆盖暴露度": ("负向", "线性", "ICAO CORSIA"),
    "航空运输STRI": ("负向", "线性", "OECD STRI"),
    "人口增长率": ("正向", "线性", "WDI · SP.POP.GROW"),
    "基尼系数": ("负向", "线性", "WDI · SI.POV.GINI"),
    "预期寿命": ("正向", "线性", "WDI · SP.DYN.LE00.IN"),
    "人口总数": ("正向", "ln(1+x)", "WDI · SP.POP.TOTL"),
}


def hero(title: str, subtitle: str):
    st.markdown(
        f'<div class="hero"><h1>{title}</h1><p>{subtitle}</p></div>',
        unsafe_allow_html=True,
    )


def clear_analysis_state():
    for key in (
        "calc_result", "standardized", "params", "panel", "audit", "warnings",
        "calculated_target_year", "calculated_digest",
    ):
        st.session_state.pop(key, None)


def read_uploaded_workbook(file_bytes: bytes):
    xl = pd.ExcelFile(BytesIO(file_bytes))
    if "01_五维原始数据" not in xl.sheet_names:
        raise ValueError(
            "上传文件需要包含工作表「01_五维原始数据」。请使用本项目最新的五维单Sheet数据版本。"
        )
    if len(xl.sheet_names) != 1:
        raise ValueError(
            "当前网页采用单Sheet上传口径。请将五个维度的20项指标保留在「01_五维原始数据」一个工作表中。"
        )
    return read_template_workbook(file_bytes)


def make_quality_table(panel: pd.DataFrame, target_year: int):
    rows = []
    target = panel.loc[panel["year"] == target_year]
    total = int(target["iso3"].nunique())
    for dim, indicators in DIMENSIONS.items():
        for name, key, direction, transform in indicators:
            valid = int(target[key].notna().sum())
            rows.append({
                "一级维度": dim,
                "二级指标": name,
                "方向": direction,
                "变换方式": "ln(1+x)" if transform == "log" else "线性",
                "有效国家数": valid,
                "缺失国家数": max(total - valid, 0),
                "覆盖率": valid / total if total else np.nan,
            })
    return pd.DataFrame(rows)


def dimension_coverage(panel: pd.DataFrame, target_year: int):
    target = panel.loc[panel["year"] == target_year]
    rows = []
    all_ok = np.ones(len(target), dtype=bool)
    for dim, indicators in DIMENSIONS.items():
        keys = [x[1] for x in indicators]
        valid_count = target[keys].notna().sum(axis=1)
        all_ok &= (valid_count >= 3).to_numpy()
        rows.append({
            "一级维度": dim,
            "二级指标数": 4,
            "最低有效数": 3,
            "达到门槛国家数": int((valid_count >= 3).sum()),
            "未达到门槛国家数": int((valid_count < 3).sum()),
        })
    return pd.DataFrame(rows), int(all_ok.sum())


def get_source_row(file_bytes: bytes):
    xl = pd.ExcelFile(BytesIO(file_bytes))
    sheet = xl.sheet_names[0]
    header = pd.read_excel(BytesIO(file_bytes), sheet_name=sheet, header=None, nrows=3)
    labels = {}
    if len(header) >= 2:
        for idx in range(4, min(24, header.shape[1])):
            labels[str(header.iloc[2, idx]).strip()] = str(header.iloc[1, idx]).strip()
    return labels


def render_sources():
    st.markdown("**非WDI数据来源**")
    st.markdown(
        "- [UN Tourism旅游统计数据库](https://www.untourism.int/tourism-statistics/tourism-statistics-database)：国际旅游支出、国际旅游出入境总人次。\n"
        "- [Penn World Table 11.0](https://www.rug.nl/ggdc/productivity/pwt/?lang=en)：全要素生产率（TFP）。\n"
        "- [World Uncertainty Index](https://worlduncertaintyindex.com/data/)：世界不确定性指数。\n"
        "- [EIA/FRED布伦特原油价格](https://fred.stlouisfed.org/series/DCOILBRENTEU)与WDI燃料进口占比：EnergyCost_6。\n"
        "- [ICAO CORSIA](https://www.icao.int/CORSIA/CCR)：CORSIA覆盖暴露度。\n"
        "- [OECD STRI](https://data-explorer.oecd.org/)：航空运输STRI。"
    )


def show_welcome():
    hero("国家航空市场吸引力评价系统", "中国商飞 · 海外市场评价与优先级分析")
    st.markdown(
        "系统基于国家—年份数据，对五个一级维度、20项二级指标开展数据检查、标准化、四套赋权、综合评价和逐项加入排名。"
    )
    cards = st.columns(5)
    for col, (dim, inds) in zip(cards, DIMENSIONS.items()):
        col.metric(dim, f"{len(inds)} 项")
    st.divider()
    st.subheader("上传文件格式")
    st.markdown(
        """
        当前系统直接读取最新版单Sheet Excel：

        - **工作表：** `01_五维原始数据`
        - **第1行：** 总表标题与五个一级维度分组
        - **第2行：** 各二级指标数据来源
        - **第3行：** 指标名称
        - **第4行起：** 国家—年份原始数据
        - **识别主键：** ISO3代码 + 年份

        网页直接使用这份数据结构，不再提供空白模板下载。
        """
    )
    st.info("请从左侧上传最新版《国家航空市场吸引力_五维原始数据总表_上传版.xlsx》，然后选择评价年度并点击「开始计算」。")
    render_sources()


def show_overview(panel, result, target_year: int, version: str):
    hero("评价概览", "五维指标体系 · 国家市场吸引力 · 动态优先级")
    years = sorted(panel["year"].unique())
    n_countries = panel["iso3"].nunique()
    n_valid = len(result["final"][("目标年度", "等权重法")]) if result else 0
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("国家数量", f"{n_countries:,}")
    c2.metric("国家—年份记录", f"{len(panel):,}")
    c3.metric("数据年份", f"{min(years)}—{max(years)}")
    c4.metric(f"{target_year}年可排名国家", f"{n_valid:,}" if result else "待计算")

    st.subheader("五维评价框架")
    dim_data = []
    for dim, inds in DIMENSIONS.items():
        dim_data.append({
            "评价维度": dim,
            "二级指标数量": len(inds),
            "指标": "、".join(x[0] for x in inds),
        })
    st.dataframe(pd.DataFrame(dim_data), use_container_width=True, hide_index=True)

    if result is None:
        st.warning("当前文件已完成读取，点击左侧「开始计算」后展示国家排名与权重结果。")
        return

    st.subheader("四套赋权方案的有效国家数")
    scheme_rows = []
    for scheme in SCHEMES:
        for period in ["目标年度", "近三年", "近五年"]:
            scheme_rows.append({
                "赋权方案": scheme,
                "统计期间": period,
                "有效国家数": len(result["final"][(period, scheme)]),
            })
    st.dataframe(pd.DataFrame(scheme_rows), use_container_width=True, hide_index=True)

    scheme = st.selectbox("概览排名采用的赋权方案", list(SCHEMES.keys()), key="overview_scheme")
    top = result["final"][("目标年度", scheme)].head(10).copy()
    st.subheader(f"{target_year}年综合排名 Top 10｜{scheme}")
    if len(top):
        st.dataframe(
            top.rename(columns={"iso3": "ISO3", "country_zh": "国家", "country_en": "英文名"}),
            use_container_width=True,
            hide_index=True,
            column_config={"综合得分": st.column_config.NumberColumn(format="%.2f")},
        )
    st.caption(f"数据版本：{version}。所有排名均依据当前上传文件重新计算。")


def show_upload(panel, target_year: int, warnings: list[str], file_bytes: bytes):
    hero("数据上传与质量检查", "核对国家覆盖、指标缺失与特殊零值处理")
    if warnings:
        for message in warnings:
            st.info(message)

    years = sorted(panel["year"].unique())
    a, b, c, d = st.columns(4)
    a.metric("国家数量", f"{panel['iso3'].nunique():,}")
    b.metric("国家—年份记录", f"{len(panel):,}")
    c.metric("起始年份", str(min(years)))
    d.metric("结束年份", str(max(years)))

    st.subheader(f"{target_year}年二级指标覆盖情况")
    quality = make_quality_table(panel, target_year)
    quality["覆盖率"] = quality["覆盖率"] * 100
    st.dataframe(
        quality,
        use_container_width=True,
        hide_index=True,
        column_config={"覆盖率": st.column_config.NumberColumn(format="%.1f%%")},
    )

    dim_table, all_ok = dimension_coverage(panel, target_year)
    st.subheader("五个一级维度的3/4有效门槛")
    st.dataframe(dim_table, use_container_width=True, hide_index=True)
    st.metric("五个维度均达到3/4门槛的国家数", f"{all_ok:,}")

    corsia_zero = int(panel["corsia_exposure_raw"].eq(0).sum())
    corsia_valid_zero = int(panel["corsia_exposure"].eq(0).sum())
    passenger_zero = int(panel["air_passengers_raw"].eq(0).sum())
    departure_zero = int(panel["carrier_departures_raw"].eq(0).sum())
    stri_zero = int(panel["stri_air_0_1"].eq(0).sum())
    st.subheader("特殊零值处理")
    zero_table = pd.DataFrame([
        ["航空客运量", passenger_zero, 0, "原始0值按缺失处理"],
        ["全球航空承运人起飞架次", departure_zero, 0, "原始0值按缺失处理"],
        ["CORSIA覆盖暴露度", corsia_zero, corsia_valid_zero, "原始0值按缺失处理"],
        ["航空运输STRI", stri_zero, stri_zero, "0值保留为有效观测"],
    ], columns=["指标", "原始数据中的0值数量", "处理后仍为有效0值数量", "处理规则"])
    st.dataframe(zero_table, use_container_width=True, hide_index=True)
    if corsia_zero:
        st.warning(
            f"当前上传文件中仍读取到{corsia_zero}个CORSIA数值0。系统已按规则将这些记录转为缺失值，"
            "不参与标准化、赋权和综合评分；STRI的0值继续保留。"
        )
    else:
        st.success("CORSIA原始数据中未检测到数值0；缺失值保持缺失。")

    with st.expander("查看上传文件的来源行"):
        sources = get_source_row(file_bytes)
        st.dataframe(
            pd.DataFrame([{"指标": k, "Excel第2行来源标注": v} for k, v in sources.items()]),
            use_container_width=True,
            hide_index=True,
        )
    st.caption("系统不对缺失值进行跨国或跨年份插补；计算过程保留原始观测和有效样本口径。")


def show_indicator_setup(panel, target_year: int, file_bytes: bytes):
    hero("指标体系与计算规则", "五个一级维度 · 每个维度四项指标 · 统一3/4准入门槛")
    quality = make_quality_table(panel, target_year)
    quality["覆盖率"] = quality["覆盖率"] * 100
    for idx, (dim, indicators) in enumerate(DIMENSIONS.items(), 1):
        with st.expander(f"{idx}. {dim}｜4项二级指标", expanded=True):
            subset = quality.loc[quality["一级维度"] == dim].copy()
            subset["数据来源"] = [INDICATOR_META[x[0]][2] for x in indicators]
            st.dataframe(
                subset[["二级指标", "方向", "变换方式", "数据来源", "有效国家数", "缺失国家数", "覆盖率"]],
                use_container_width=True,
                hide_index=True,
                column_config={"覆盖率": st.column_config.NumberColumn(format="%.1f%%")},
            )

    st.subheader("固定计算规则")
    st.markdown(
        """
        1. **数据匹配：** 以ISO3代码和自然年份识别国家—年份观测。
        2. **特殊零值：** 航空客运量、全球航空承运人起飞架次、CORSIA覆盖暴露度的原始0值按缺失处理；航空运输STRI的0值保留。
        3. **低频指标：** 国际旅游出入境总人次采用5年滚动均值，至少3个有效年度；基尼系数采用2019—2023窗口内最近可得值，并记录观测年份。
        4. **极端值与变换：** 采用1%和99%分位数缩尾；规模指标采用`ln(1+x)`。
        5. **无量纲化：** 按指标正负方向统一后，使用Min-Max转换为0—100分。
        6. **维度准入：** 每个一级维度至少3/4项二级指标有效；综合排名要求所有已激活维度均达到门槛。
        7. **指标顺序：** 每个维度内按目标年度有效国家数从高到低排列，覆盖较低的指标后置。
        8. **熵权参考样本：** 2019—2023年国家均值；维度内样本至少3项有效，一级维度熵权使用五维共同有效样本。
        """
    )
    st.subheader("数据来源")
    render_sources()
    st.subheader("AI-Agent赋权")
    st.caption(
        "AI-Agent法采用三类评价角色对一级维度和二级指标的固定评分归一化形成权重。"
        "本次单Sheet上传文件不包含可编辑评分表，系统沿用项目预设评分，不调用在线大模型。"
    )


def show_rankings(result, target_year: int):
    hero("权重与综合评价", "查看四套赋权方案下的国家综合得分与五维表现")
    period = st.selectbox("统计期间", ["目标年度", "近三年", "近五年"], key="rank_period")
    scheme = st.selectbox("赋权方案", list(SCHEMES.keys()), key="rank_scheme")
    final = result["final"][(period, scheme)].copy()
    st.metric("符合评价准入条件的国家数", f"{len(final):,}")
    if final.empty:
        st.warning("当前统计期间没有国家满足五维综合评分条件。")
        return

    left, right = st.columns([1, 1])
    with left:
        top_n = st.selectbox("显示排名范围", [10, 20, 30, 50, "全部"], index=1)
    with right:
        query = st.text_input("搜索国家（中文名、英文名或ISO3）", placeholder="例如：中国 / China / CHN")
    display = final.copy()
    if query.strip():
        q = query.strip().lower()
        mask = (
            display["iso3"].astype(str).str.lower().str.contains(q, na=False)
            | display["country_zh"].astype(str).str.lower().str.contains(q, na=False)
            | display["country_en"].astype(str).str.lower().str.contains(q, na=False)
        )
        display = display.loc[mask]
    if top_n != "全部" and not query.strip():
        display = display.head(int(top_n))
    st.dataframe(
        display.rename(columns={"iso3": "ISO3", "country_zh": "国家", "country_en": "英文名"}),
        use_container_width=True,
        hide_index=True,
        column_config={"综合得分": st.column_config.NumberColumn(format="%.2f")},
    )
    st.download_button(
        "下载当前排名CSV",
        data=display.to_csv(index=False).encode("utf-8-sig"),
        file_name=f"{target_year}_{period}_{scheme}_国家排名.csv",
        mime="text/csv",
    )

    st.divider()
    st.subheader("国家五维得分")
    options = final["iso3"].tolist()
    chosen = st.selectbox(
        "选择国家",
        options,
        format_func=lambda x: f"{final.loc[final['iso3'] == x, 'country_zh'].iloc[0]}（{x}）",
        key="rank_country",
    )
    detail = result["final_detail"]
    row = detail.loc[
        (detail["统计期间"] == period)
        & (detail["赋权方案"] == scheme)
        & (detail["iso3"] == chosen)
    ]
    if not row.empty:
        r = row.iloc[0]
        dimension_scores = pd.DataFrame({
            "一级维度": list(DIMENSIONS.keys()),
            "得分": [r.get(dim + "_得分", np.nan) for dim in DIMENSIONS],
            "有效二级指标数": [r.get(dim + "_有效指标数", np.nan) for dim in DIMENSIONS],
        })
        st.bar_chart(dimension_scores.set_index("一级维度")["得分"], y_label="标准化得分（0—100）")
        st.dataframe(
            dimension_scores,
            use_container_width=True,
            hide_index=True,
            column_config={"得分": st.column_config.NumberColumn(format="%.2f")},
        )


def show_stages(result):
    hero("逐项指标加入分析", "按覆盖率顺序逐步纳入20项指标，观察评价范围和国家排名变化")
    period = st.selectbox("统计期间", ["目标年度", "近三年", "近五年"], key="stage_period")
    scheme = st.selectbox("赋权方案", list(SCHEMES.keys()), key="stage_scheme")
    counts = result["counts_df"]
    c = counts.loc[
        (counts["统计期间"] == period) & (counts["赋权方案"] == scheme)
    ].sort_values("阶段序号")
    st.subheader("20阶段有效国家数")
    st.line_chart(c.set_index("阶段序号")["有效国家数"], y_label="有效国家数")

    order = result["order_df"].merge(
        result["coverage_df"], on=["一级维度", "二级指标"], how="left"
    )
    st.subheader("指标加入顺序")
    st.dataframe(order, use_container_width=True, hide_index=True)

    detail = result["stage_detail"]
    detail = detail.loc[
        (detail["统计期间"] == period) & (detail["赋权方案"] == scheme)
    ].copy()
    if detail.empty:
        st.warning("当前样本未形成可展示的逐阶段排名。")
        return

    stage_no = st.slider("选择阶段", 1, 20, 20, key="stage_no")
    stage = detail.loc[detail["阶段序号"] == stage_no].copy()
    meta = order.loc[order["全局阶段序号"] == stage_no]
    if not meta.empty:
        m = meta.iloc[0]
        a, b, ccol = st.columns(3)
        a.metric("当前阶段", f"{stage_no}/20")
        b.metric("新增指标", str(m["二级指标"]))
        ccol.metric("目标年度有效国家数", int(m["目标年度有效国家数"]))
    st.subheader(f"第{stage_no}阶段国家排名")
    st.dataframe(stage.head(30), use_container_width=True, hide_index=True)

    st.subheader("单个国家的阶段排名轨迹")
    countries = sorted(detail["ISO3代码"].dropna().unique())
    selected = st.selectbox("选择国家", countries, key="stage_country")
    one = detail.loc[detail["ISO3代码"] == selected].sort_values("阶段序号")
    if not one.empty:
        chart = one[["阶段序号", "排名"]].drop_duplicates().set_index("阶段序号")
        st.line_chart(chart, y_label="排名")
        st.caption("排名数字越小，表示综合名次越靠前。各阶段的有效国家范围会随新增指标和维度准入条件变化。")
        cols = [
            "阶段序号", "阶段名称", "新增二级指标", "综合得分", "排名",
            "上一阶段排名", "相邻阶段名次变化", "上一阶段同样本排名",
            "本阶段同样本排名", "相邻阶段名次变化_同样本", "有效年度数",
        ]
        st.dataframe(one[[x for x in cols if x in one.columns]], use_container_width=True, hide_index=True)


def show_export(panel, standardized, params, result, target_year: int, version: str):
    hero("结果导出", "下载完整评价底稿，保留原始数据、处理过程和排名结果")
    st.markdown(
        "完整结果文件包含计算说明、原始数据、标准化数据、标准化参数、指标覆盖率、四套权重、"
        "AI-Agent评分、熵权诊断、指标加入顺序、国家年度得分、最终排名和20阶段排名变化。"
    )
    payload = build_results_excel(
        panel, standardized, params, result, target_year, version
    )
    st.download_button(
        "下载完整评价结果Excel",
        data=payload,
        file_name=f"国家航空市场吸引力评价结果_{target_year}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        type="primary",
    )
    st.success("完整Excel计算底稿已生成。")


def main():
    with st.sidebar:
        st.markdown("## ✈️ 航空市场吸引力")
        st.caption("五维20指标 · 国家市场动态评价")
        uploaded = st.file_uploader(
            "上传最新版五维原始数据（.xlsx）",
            type=["xlsx"],
            help="上传单Sheet版本：01_五维原始数据。",
        )
        page = st.radio(
            "功能导航",
            [
                "评价概览",
                "数据上传与质量检查",
                "指标体系与计算规则",
                "权重与综合评价",
                "逐项指标加入分析",
                "结果导出",
            ],
        )
        version = st.text_input("数据版本名称", value="当前上传数据")
        if uploaded is not None:
            st.success(f"已选择：{uploaded.name}")
        st.divider()
        st.caption("上传文件仅在当前会话内存中处理。")

    if uploaded is None:
        show_welcome()
        return

    file_bytes = uploaded.getvalue()
    digest = hashlib.sha256(file_bytes).hexdigest()
    if st.session_state.get("file_digest") != digest:
        clear_analysis_state()
        st.session_state["file_digest"] = digest
        try:
            st.session_state["panel"], st.session_state["audit"], st.session_state["warnings"] = read_uploaded_workbook(file_bytes)
        except Exception as exc:
            st.session_state.pop("file_digest", None)
            logging.getLogger("market_attractiveness").exception("Workbook validation failed")
            st.error(f"上传文件未通过结构检查：{exc}")
            st.info("请上传包含单一工作表「01_五维原始数据」的最新版五维原始数据总表。")
            return

    panel = st.session_state["panel"]
    audit = st.session_state["audit"]
    warnings = st.session_state["warnings"]
    years = sorted(panel["year"].dropna().astype(int).unique().tolist())
    if not years:
        st.error("上传文件中没有有效的国家—年份数据。请检查ISO3代码和年份。")
        return

    default_year = 2023 if 2023 in years else max(years)
    with st.sidebar:
        target_year = st.selectbox(
            "评价年度",
            years,
            index=years.index(default_year),
        )
        run_clicked = st.button("开始计算", type="primary", use_container_width=True)

    if st.session_state.get("calculated_target_year") != int(target_year):
        st.session_state.pop("calc_result", None)

    if run_clicked:
        try:
            with st.spinner("正在执行数据标准化、四套赋权和20阶段排名……"):
                standardized, params = standardize_panel(panel)
                result = calculate_all(standardized, None, int(target_year))
            st.session_state["standardized"] = standardized
            st.session_state["params"] = params
            st.session_state["calc_result"] = result
            st.session_state["calculated_target_year"] = int(target_year)
            st.session_state["calculated_digest"] = digest
            st.session_state["version"] = version
            history = st.session_state.setdefault("version_history", [])
            if not history or history[-1].get("digest") != digest or history[-1].get("target_year") != int(target_year):
                history.append({
                    "version": version,
                    "filename": uploaded.name,
                    "target_year": int(target_year),
                    "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "digest": digest,
                    "rankings": {
                        scheme: result["final"][("目标年度", scheme)][
                            ["iso3", "country_zh", "排名", "综合得分"]
                        ].copy()
                        for scheme in SCHEMES
                    },
                })
                st.session_state["version_history"] = history[-10:]
            st.success("计算完成。")
        except Exception:
            logging.getLogger("market_attractiveness").exception("Evaluation failed")
            st.error("本次计算未完成，请检查数据质量和指标覆盖情况。详细诊断已记录在应用日志中。")

    result = st.session_state.get("calc_result")
    if result is not None and st.session_state.get("calculated_digest") != digest:
        result = None

    if page == "评价概览":
        show_overview(panel, result, int(target_year), version)
    elif page == "数据上传与质量检查":
        show_upload(panel, int(target_year), warnings, file_bytes)
    elif page == "指标体系与计算规则":
        show_indicator_setup(panel, int(target_year), file_bytes)
    elif page == "权重与综合评价":
        if result is None:
            st.info("请先点击左侧「开始计算」。")
        else:
            show_rankings(result, int(target_year))
    elif page == "逐项指标加入分析":
        if result is None:
            st.info("请先点击左侧「开始计算」。")
        else:
            show_stages(result)
    elif page == "结果导出":
        if result is None:
            st.info("请先点击左侧「开始计算」。")
        else:
            show_export(
                panel, st.session_state["standardized"], st.session_state["params"],
                result, int(target_year), version,
            )


if __name__ == "__main__":
    main()
