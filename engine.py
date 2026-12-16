from __future__ import annotations

from collections import OrderedDict
from io import BytesIO
from typing import Dict, Tuple, Any
import re
import numpy as np
import pandas as pd

DIMENSIONS = OrderedDict([
    ("宏观经济", [
        ("人均GDP（现价美元）", "gdp_pc", "正向", "log"),
        ("GDP年增长率", "gdp_growth", "正向", "linear"),
        ("最终消费支出占GDP比重", "final_consumption_gdp", "正向", "linear"),
        ("GDP总量（现价美元）", "gdp_total", "正向", "log"),
    ]),
    ("微观市场", [
        ("航空客运量", "air_passengers", "正向", "log"),
        ("全球航空承运人起飞架次", "carrier_departures", "正向", "log"),
        ("国际旅游支出", "tourism_expenditure", "正向", "log"),
        ("国际旅游出入境总人次", "tourism_visitors_total", "正向", "log"),
    ]),
    ("技术发展", [
        ("互联网使用率", "internet_use", "正向", "linear"),
        ("高技术出口额（现价美元）", "hightech_exports", "正向", "log"),
        ("科技论文每百万人", "papers_per_million", "正向", "log"),
        ("全要素生产率（TFP）", "tfp", "正向", "linear"),
    ]),
    ("政策法规与外部经营不确定性", [
        ("世界不确定性指数（WUI）", "wui", "负向", "linear"),
        ("能源成本暴露（EnergyCost_6）", "energy_cost_6", "负向", "linear"),
        ("CORSIA覆盖暴露度", "corsia_exposure", "负向", "linear"),
        ("航空运输STRI", "stri_air_0_1", "负向", "linear"),
    ]),
    ("社会文化", [
        ("人口增长率", "population_growth", "正向", "linear"),
        ("基尼系数", "gini", "负向", "linear"),
        ("预期寿命", "life_expectancy", "正向", "linear"),
        ("人口总数", "population_total", "正向", "log"),
    ]),
])

SCHEMES = OrderedDict([
    ("等权重法", "equal"),
    ("熵权法-仅二级指标", "entropy_intra"),
    ("AI-Agent法", "agent"),
    ("熵权法-一二级指标", "two_level_entropy"),
])

WDI_CODES = {
    "gdp_pc": "NY.GDP.PCAP.CD",
    "gdp_growth": "NY.GDP.MKTP.KD.ZG",
    "final_consumption_gdp": "NE.CON.TOTL.ZS",
    "gdp_total": "NY.GDP.MKTP.CD",
    "air_passengers": "IS.AIR.PSGR",
    "carrier_departures": "IS.AIR.DPRT",
    "internet_use": "IT.NET.USER.ZS",
    "hightech_exports": "TX.VAL.TECH.CD",
    "population_growth": "SP.POP.GROW",
    "population_total": "SP.POP.TOTL",
    "gini": "SI.POV.GINI",
}

WDI_LABELS = {
    "gdp_pc": "GDP per capita (current US$)",
    "gdp_growth": "GDP growth (annual %)",
    "final_consumption_gdp": "Final consumption expenditure (% of GDP)",
    "gdp_total": "GDP (current US$)",
    "air_passengers": "Air transport, passengers carried",
    "carrier_departures": "Air transport, registered carrier departures worldwide",
    "internet_use": "Individuals using the Internet (% of population)",
    "hightech_exports": "High-technology exports (current US$)",
    "population_growth": "Population growth (annual %)",
    "population_total": "Population, total",
    "gini": "Gini index",
}

AGENT_NAMES = [
    "Agent A｜航空经济与市场需求",
    "Agent B｜航空制造商市场进入",
    "Agent C｜国际经营风险与长期可持续",
]

# Existing indicators retain the scores in the prior 18-indicator workbook.
# Four new/changed indicators use provisional defaults and remain editable in the template.
DEFAULT_AGENT_SCORES = {
    "人均GDP（现价美元）": (4.5, 4.0, 4.0),
    "GDP年增长率": (3.5, 3.5, 3.5),
    "最终消费支出占GDP比重": (4.0, 4.0, 4.0),
    "GDP总量（现价美元）": (4.5, 4.5, 4.0),
    "航空客运量": (5.0, 5.0, 4.5),
    "全球航空承运人起飞架次": (4.5, 4.5, 4.0),
    "国际旅游支出": (4.0, 4.5, 4.0),
    "国际旅游出入境总人次": (4.0, 4.5, 4.0),
    "互联网使用率": (4.0, 4.0, 4.0),
    "高技术出口额（现价美元）": (4.0, 4.5, 4.0),
    "科技论文每百万人": (3.5, 4.0, 3.5),
    "全要素生产率（TFP）": (4.0, 4.5, 4.5),
    "世界不确定性指数（WUI）": (4.0, 4.5, 5.0),
    "能源成本暴露（EnergyCost_6）": (3.5, 4.0, 5.0),
    "CORSIA覆盖暴露度": (3.5, 4.5, 5.0),
    "航空运输STRI": (4.0, 5.0, 5.0),
    "人口增长率": (4.0, 3.5, 3.5),
    "基尼系数": (3.0, 3.0, 4.0),
    "预期寿命": (3.5, 3.5, 4.5),
    "人口总数": (4.0, 4.0, 3.5),
}

DEFAULT_AGENT_DIMENSION_SCORES = {
    "宏观经济": (4.5, 4.0, 4.0),
    "微观市场": (5.0, 5.0, 4.0),
    "技术发展": (4.0, 4.5, 4.0),
    "政策法规与外部经营不确定性": (3.5, 4.5, 5.0),
    "社会文化": (3.5, 3.5, 4.0),
}

SHEET_ALIASES = {
    "wdi": ["01_WDI原始数据", "WDI原始数据", "Data", "WDI"],
    "tourism": ["02_UN_Tourism数据", "UN_Tourism数据", "UN Tourism", "Tourism"],
    "other": ["03_其他年度指标", "其他年度指标", "Other"],
    "corsia": ["04_CORSIA数据", "CORSIA数据", "CORSIA"],
    "stri": ["05_STRI数据", "STRI数据", "STRI"],
    "country": ["06_国家代码映射", "国家代码映射", "Country_Map"],
    "agent": ["07_Agent评分", "Agent评分", "Agent_Scores"],
}

def _pick_sheet(xl: pd.ExcelFile, aliases: list[str]):
    for name in aliases:
        if name in xl.sheet_names:
            return pd.read_excel(xl, sheet_name=name)
    return None

def _find_wdi_column(df: pd.DataFrame, code: str, label: str | None = None):
    # Accept the custom WDI Data sheet with names containing [CODE], or a bare indicator code.
    for c in df.columns:
        s = str(c)
        if code in s:
            return c
    if label:
        for c in df.columns:
            if str(c).strip().lower().startswith(label.lower()):
                return c
    return None

def _num(s):
    return pd.to_numeric(s, errors="coerce")

def _normalise_long(df: pd.DataFrame, aliases: dict[str, list[str]]) -> pd.DataFrame:
    if df is None:
        return pd.DataFrame()
    out = df.copy()
    rename = {}
    for target, opts in aliases.items():
        for c in out.columns:
            if str(c).strip().lower() in [o.lower() for o in opts]:
                rename[c] = target
                break
    out = out.rename(columns=rename)
    return out


def _read_single_sheet_raw_template(file_bytes: bytes, sheet_name: str):
    """Read the consolidated 5-dimension, 20-indicator wide upload sheet."""
    raw = pd.read_excel(BytesIO(file_bytes), sheet_name=sheet_name, header=2)
    raw.columns = [str(c).strip() for c in raw.columns]

    key_map = {
        "ISO3代码": "iso3",
        "国家中文名": "country_zh",
        "国家英文名": "country_en",
        "年份": "year",
    }
    indicator_map = {
        "人均GDP（现价美元）": "gdp_pc",
        "GDP年增长率": "gdp_growth",
        "最终消费支出占GDP比重": "final_consumption_gdp",
        "GDP总量（现价美元）": "gdp_total",
        "航空客运量": "air_passengers",
        "全球航空承运人起飞架次": "carrier_departures",
        "国际旅游支出": "tourism_expenditure",
        "国际旅游出入境总人次": "tourism_visitors_total_input",
        "互联网使用率": "internet_use",
        "高技术出口额（现价美元）": "hightech_exports",
        "科技论文每百万人": "papers_per_million",
        "全要素生产率（TFP）": "tfp",
        "世界不确定性指数（WUI）": "wui",
        "能源成本暴露（EnergyCost_6）": "energy_cost_6",
        "CORSIA覆盖暴露度": "corsia_exposure_input",
        "航空运输STRI": "stri_air_0_1",
        "人口增长率": "population_growth",
        "基尼系数": "gini",
        "预期寿命": "life_expectancy",
        "人口总数": "population_total",
    }
    required = list(key_map) + list(indicator_map)
    missing = [c for c in required if c not in raw.columns]
    if missing:
        raise ValueError("五维原始数据总表缺少以下字段：" + "、".join(missing))

    base = raw[required].rename(columns={**key_map, **indicator_map}).copy()
    base["iso3"] = base["iso3"].astype(str).str.strip().str.upper()
    base["year"] = _num(base["year"])
    base = base.dropna(subset=["iso3", "year"])
    base["year"] = base["year"].astype(int)
    base = base[base["iso3"].str.fullmatch(r"[A-Z]{3}", na=False)]
    base = base[(base["year"] >= 2000) & (base["year"] <= 2035)]
    if base.duplicated(["iso3", "year"]).any():
        dup = int(base.duplicated(["iso3", "year"]).sum())
        raise ValueError(f"五维原始数据总表存在{dup}条重复的ISO3代码—年份记录，请先去重。")

    for col in indicator_map.values():
        base[col] = _num(base[col])

    # Preserve raw values separately, then apply the established scoring rules.
    base["air_passengers_raw"] = base["air_passengers"]
    base["carrier_departures_raw"] = base["carrier_departures"]
    base["air_passengers"] = base["air_passengers"].where(base["air_passengers"] > 0, np.nan)
    base["carrier_departures"] = base["carrier_departures"].where(base["carrier_departures"] > 0, np.nan)

    base["tourism_visitors_total_raw"] = base["tourism_visitors_total_input"]
    base = base.sort_values(["iso3", "year"]).reset_index(drop=True)
    base["tourism_visitors_valid_years"] = (
        base.groupby("iso3")["tourism_visitors_total_raw"]
            .transform(lambda s: s.rolling(window=5, min_periods=1).count())
    )
    base["tourism_visitors_total"] = (
        base.groupby("iso3")["tourism_visitors_total_raw"]
            .transform(lambda s: s.rolling(window=5, min_periods=3).mean())
    )

    # The input table contains the final per-million indicator. Reconstructing
    # the underlying paper count keeps the existing result-export schema intact.
    base["scientific_papers"] = (
        base["papers_per_million"] * base["population_total"] / 1_000_000
    )
    base["gini_raw"] = base["gini"]
    gini_ref = base.loc[
        base["year"].between(2019, 2023) & base["gini"].notna(),
        ["iso3", "year", "gini"]
    ]
    if len(gini_ref):
        gini_ref = (
            gini_ref.sort_values("year")
            .drop_duplicates("iso3", keep="last")
            .rename(columns={"year": "gini_observation_year", "gini": "gini_window_value"})
        )
        base = base.merge(gini_ref, on="iso3", how="left")
        base["gini"] = base["gini_window_value"]
    else:
        base["gini_observation_year"] = np.nan
        base["gini_window_value"] = np.nan

    base["corsia_exposure_raw"] = base["corsia_exposure_input"]
    base["corsia_exposure"] = base["corsia_exposure_raw"].where(base["corsia_exposure_raw"] > 0, np.nan)
    base["inbound_visitors"] = np.nan
    base["outbound_visitors"] = np.nan
    base["is_proxy"] = np.nan
    base["source_year"] = np.nan
    base["is_estimate"] = np.nan

    base = base.drop(columns=["tourism_visitors_total_input", "corsia_exposure_input"])
    base["year"] = base["year"].astype(int)
    base = base.sort_values(["iso3", "year"]).reset_index(drop=True)

    audit = {sheet_name: raw}
    warnings = [
        "已读取单Sheet五维原始数据总表。国际旅游出入境总人次与科技论文每百万人已按表内说明构造；其余指标保留原始年度值。"
    ]
    return base, audit, warnings

def read_template_workbook(file_bytes: bytes) -> tuple[pd.DataFrame, dict[str, pd.DataFrame], list[str]]:
    """Read the single-workbook template and return merged country-year panel."""
    xl = pd.ExcelFile(BytesIO(file_bytes))
    # Preferred upload format: one wide sheet with row 1 dimension groups,
    # row 2 data sources, row 3 indicator names, and row 4 onward observations.
    for single_name in ["01_五维原始数据", "五维原始数据总表", "五维原始数据"]:
        if single_name in xl.sheet_names:
            return _read_single_sheet_raw_template(file_bytes, single_name)

    warnings: list[str] = []
    wdi = _pick_sheet(xl, SHEET_ALIASES["wdi"])
    if wdi is None:
        raise ValueError("缺少WDI原始数据Sheet。请使用系统提供的标准模板。")
    if not {"Country Code", "Time"}.issubset(set(wdi.columns)):
        raise ValueError("WDI Sheet必须包含Country Code和Time两列，并保留WDI指标代码字段。")

    wdi = wdi.copy()
    wdi["iso3"] = wdi["Country Code"].astype(str).str.strip().str.upper()
    wdi["year"] = _num(wdi["Time"]).astype("Int64")
    wdi = wdi.dropna(subset=["iso3", "year"])
    wdi["year"] = wdi["year"].astype(int)
    wdi = wdi[(wdi["year"] >= 2000) & (wdi["year"] <= 2035)]
    wdi = wdi[wdi["iso3"].str.fullmatch(r"[A-Z]{3}", na=False)]
    wdi = wdi.drop_duplicates(["iso3", "year"], keep="last")

    # Country map: use the uploaded map where available; otherwise WDI English names as fallback.
    country_map = _pick_sheet(xl, SHEET_ALIASES["country"])
    if country_map is not None and len(country_map):
        country_map = _normalise_long(country_map, {
            "iso3": ["iso3", "ISO3", "ISO3代码", "Country Code"],
            "country_zh": ["country_zh", "国家中文名", "中文名"],
            "country_en": ["country_en", "国家英文名", "Country Name", "country"],
        })
        if "iso3" not in country_map:
            country_map["iso3"] = ""
        country_map["iso3"] = country_map["iso3"].astype(str).str.upper().str.strip()
        country_map = country_map.drop_duplicates("iso3")
    else:
        country_map = wdi[["iso3", "Country Name"]].drop_duplicates("iso3").rename(columns={"Country Name":"country_en"})
        country_map["country_zh"] = country_map["country_en"]

    # Restrict the panel to the explicit country mapping to exclude WDI regional aggregates.
    allowed_iso = set(country_map["iso3"].dropna().astype(str).str.upper())
    if allowed_iso:
        wdi = wdi[wdi["iso3"].isin(allowed_iso)].copy()

    base = wdi[["iso3", "year"]].copy()
    base["country_en"] = base["iso3"].map(country_map.set_index("iso3")["country_en"].to_dict())
    base["country_zh"] = base["iso3"].map(country_map.set_index("iso3")["country_zh"].to_dict())
    # For missing map labels, use source English name.
    name_map = wdi.drop_duplicates("iso3").set_index("iso3")["Country Name"].to_dict()
    base["country_en"] = base["country_en"].fillna(base["iso3"].map(name_map))
    base["country_zh"] = base["country_zh"].fillna(base["country_en"])

    for key, code in WDI_CODES.items():
        col = _find_wdi_column(wdi, code, WDI_LABELS.get(key))
        if col is None:
            warnings.append(f"WDI缺少指标字段：{code}（{key}）；对应指标将按缺失处理。")
            base[key] = np.nan
        else:
            base[key] = _num(wdi[col]).values

    tourism = _pick_sheet(xl, SHEET_ALIASES["tourism"])
    if tourism is not None and len(tourism):
        tourism = _normalise_long(tourism, {
            "iso3": ["iso3", "ISO3", "ISO3代码", "Country Code"],
            "year": ["year", "年份", "Time"],
            "country": ["country", "国家名称", "Country Name"],
            "inbound_visitors": ["inbound_visitors", "入境访客总人次", "国际旅游入境人数", "入境人数"],
            "outbound_visitors": ["outbound_visitors", "出境访客总人次", "国际旅游出境人数", "出境人数"],
            "tourism_expenditure": ["tourism_expenditure", "国际旅游支出", "国际旅游支出（现价美元）", "旅游支出"],
        })
        tourism["iso3"] = tourism["iso3"].astype(str).str.upper().str.strip()
        tourism["year"] = _num(tourism["year"]).astype("Int64")
        tourism["year"] = tourism["year"].astype(int)
        for c in ["inbound_visitors", "outbound_visitors", "tourism_expenditure"]:
            if c not in tourism: tourism[c] = np.nan
            tourism[c] = _num(tourism[c])
        tourism = tourism.groupby(["iso3","year"],as_index=False)[["inbound_visitors","outbound_visitors","tourism_expenditure"]].mean()
        base = base.merge(tourism, on=["iso3","year"], how="left")
    else:
        for c in ["inbound_visitors","outbound_visitors","tourism_expenditure"]:
            base[c] = np.nan
        warnings.append("缺少UN Tourism数据Sheet；微观市场中的旅游指标将按缺失处理。")

    other = _pick_sheet(xl, SHEET_ALIASES["other"])
    if other is not None and len(other):
        other = _normalise_long(other, {
            "iso3": ["iso3","ISO3","ISO3代码","Country Code"],
            "year": ["year","年份","Time"],
            "wui": ["wui","世界不确定性指数","WUI"],
            "energy_cost_6": ["energy_cost_6","EnergyCost_6","能源成本暴露（EnergyCost_6）","能源成本暴露"],
            "tfp": ["tfp","TFP水平","全要素生产率（TFP）"],
            "scientific_papers": ["scientific_papers","科技论文篇数","论文数量"],
            "life_expectancy": ["life_expectancy","预期寿命","出生时预期寿命"],
        })
        other["iso3"] = other["iso3"].astype(str).str.upper().str.strip()
        other["year"] = _num(other["year"]).astype("Int64")
        other["year"] = other["year"].astype(int)
        for c in ["wui","energy_cost_6","tfp","scientific_papers","life_expectancy"]:
            if c not in other: other[c] = np.nan
            other[c] = _num(other[c])
        other = other.groupby(["iso3","year"],as_index=False)[["wui","energy_cost_6","tfp","scientific_papers","life_expectancy"]].mean()
        base = base.merge(other, on=["iso3","year"], how="left")
    else:
        for c in ["wui","energy_cost_6","tfp","scientific_papers","life_expectancy"]:
            base[c] = np.nan
        warnings.append("缺少其他年度指标Sheet；WUI、能源成本、TFP、论文和预期寿命将按缺失处理。")

    corsia = _pick_sheet(xl, SHEET_ALIASES["corsia"])
    if corsia is not None and len(corsia):
        corsia = _normalise_long(corsia, {
            "iso3": ["iso3","ISO3","ISO3代码"],
            "year": ["year","年份"],
            "corsia_exposure": ["corsia_exposure","CORSIA覆盖暴露度","暴露度"],
            "data_type": ["data_type","数据类型"],
            "is_proxy": ["is_proxy","代理值标记"],
            "source_year": ["source_year","来源年份"],
        })
        corsia["iso3"] = corsia["iso3"].astype(str).str.upper().str.strip()
        corsia["year"] = _num(corsia["year"]).astype("Int64").astype(int)
        corsia["corsia_exposure_raw"] = _num(corsia.get("corsia_exposure", np.nan))
        corsia["corsia_exposure"] = corsia["corsia_exposure_raw"].where(corsia["corsia_exposure_raw"] > 0, np.nan)
        corsia["is_proxy"] = _num(corsia.get("is_proxy", 0)).fillna(0)
        corsia["source_year"] = _num(corsia.get("source_year", np.nan))
        corsia = corsia.groupby(["iso3","year"],as_index=False).agg({
            "corsia_exposure":"mean","corsia_exposure_raw":"mean","is_proxy":"max","source_year":"max"
        })
        base = base.merge(corsia,on=["iso3","year"],how="left")
    else:
        base["corsia_exposure"] = np.nan
        base["corsia_exposure_raw"] = np.nan
        base["is_proxy"] = np.nan
        base["source_year"] = np.nan
        warnings.append("缺少CORSIA数据Sheet；CORSIA暴露度将按缺失处理。")

    stri = _pick_sheet(xl, SHEET_ALIASES["stri"])
    if stri is not None and len(stri):
        stri = _normalise_long(stri, {
            "iso3": ["iso3","ISO3","ISO3代码"],
            "year": ["year","年份"],
            "stri_air_0_1": ["stri_air_0_1","航空运输STRI","STRI_0_1"],
            "data_status": ["data_status","数据状态"],
            "source": ["source","数据来源"],
            "is_estimate": ["is_estimate","估算标记"],
        })
        stri["iso3"] = stri["iso3"].astype(str).str.upper().str.strip()
        stri["year"] = _num(stri["year"]).astype("Int64").astype(int)
        stri["stri_air_0_1"] = _num(stri.get("stri_air_0_1", np.nan))
        stri["is_estimate"] = _num(stri.get("is_estimate", 0)).fillna(0)
        stri = stri.groupby(["iso3","year"],as_index=False).agg({
            "stri_air_0_1":"mean","is_estimate":"max"
        })
        base = base.merge(stri,on=["iso3","year"],how="left")
    else:
        base["stri_air_0_1"] = np.nan
        base["is_estimate"] = np.nan
        warnings.append("缺少STRI数据Sheet；航空运输STRI将按缺失处理。")

    # Missing-value rules from the established project workflow.
    base["air_passengers_raw"] = base["air_passengers"]
    base["carrier_departures_raw"] = base["carrier_departures"]
    base["air_passengers"] = base["air_passengers"].where(base["air_passengers"] > 0, np.nan)
    base["carrier_departures"] = base["carrier_departures"].where(base["carrier_departures"] > 0, np.nan)
    base["tourism_visitors_total_raw"] = base["inbound_visitors"] + base["outbound_visitors"]
    # Smooth tourism flows with a five-year rolling mean; 2023 therefore uses 2019—2023
    # and requires at least three valid annual observations.
    base = base.sort_values(["iso3","year"]).reset_index(drop=True)
    base["tourism_visitors_valid_years"] = (
        base.groupby("iso3")["tourism_visitors_total_raw"]
            .transform(lambda s: s.rolling(window=5,min_periods=1).count())
    )
    base["tourism_visitors_total"] = (
        base.groupby("iso3")["tourism_visitors_total_raw"]
            .transform(lambda s: s.rolling(window=5,min_periods=3).mean())
    )
    base["papers_per_million"] = base["scientific_papers"] / base["population_total"] * 1_000_000
    base["papers_per_million"] = base["papers_per_million"].replace([np.inf,-np.inf],np.nan)
    base["gini_raw"] = base["gini"]
    # Gini: use the latest available observation within 2019-2023 and preserve its actual observation year.
    gini_ref = base.loc[base["year"].between(2019,2023) & base["gini"].notna(),["iso3","year","gini"]]
    if len(gini_ref):
        gini_ref = gini_ref.sort_values("year").drop_duplicates("iso3",keep="last").rename(columns={"year":"gini_observation_year","gini":"gini_window_value"})
        base = base.merge(gini_ref,on="iso3",how="left")
        base["gini"] = base["gini_window_value"]
    else:
        base["gini_observation_year"] = np.nan
    base["year"] = base["year"].astype(int)
    base = base.sort_values(["iso3","year"]).reset_index(drop=True)

    audit = {
        "WDI原始数据": wdi,
        "UN_Tourism数据": tourism if "tourism" in locals() and tourism is not None else pd.DataFrame(),
        "其他年度指标": other if "other" in locals() and other is not None else pd.DataFrame(),
        "CORSIA数据": corsia if "corsia" in locals() and corsia is not None else pd.DataFrame(),
        "STRI数据": stri if "stri" in locals() and stri is not None else pd.DataFrame(),
        "国家代码映射": country_map,
    }
    return base, audit, warnings

def indicator_names():
    return [x[0] for dim in DIMENSIONS.values() for x in dim]

def _winsor_transform(s: pd.Series, transform: str):
    x = _num(s)
    valid = x.dropna()
    if len(valid) == 0:
        return pd.Series(np.nan, index=s.index), {"p01":np.nan,"p99":np.nan,"min":np.nan,"max":np.nan,"n":0}
    p01, p99 = float(valid.quantile(.01)), float(valid.quantile(.99))
    clipped = x.clip(p01,p99)
    if transform == "log":
        # Scale variables in this framework are non-negative.
        transformed = np.log1p(clipped.clip(lower=0))
    else:
        transformed = clipped
    v = transformed.dropna()
    lo, hi = float(v.min()), float(v.max())
    return transformed, {"p01":p01,"p99":p99,"min":lo,"max":hi,"n":int(valid.size)}

def standardize_panel(panel: pd.DataFrame):
    out = panel.copy()
    params=[]
    for dim, indicators in DIMENSIONS.items():
        for name,key,direction,transform in indicators:
            transformed, p = _winsor_transform(out[key],transform)
            if np.isfinite(p["min"]) and np.isfinite(p["max"]):
                if p["max"] == p["min"]:
                    score = transformed.notna().astype(float)*50
                else:
                    score = (transformed-p["min"])/(p["max"]-p["min"])*100
                if direction == "负向":
                    score = 100-score
            else:
                score = pd.Series(np.nan,index=out.index)
            out[name+"_标准化得分"] = score
            params.append({
                "一级维度":dim,"二级指标":name,"原始字段":key,"指标方向":direction,
                "变换方式":"1%—99%缩尾 + "+("ln(1+x)" if transform=="log" else "直接缩尾"),
                "缩尾下界":p["p01"],"缩尾上界":p["p99"],
                "变换后最小值":p["min"],"变换后最大值":p["max"],
                "有效观测数":p["n"],
            })
    return out, pd.DataFrame(params)

def entropy_weight(values: pd.Series):
    x = _num(values).dropna().clip(lower=0).to_numpy(dtype=float)
    n=len(x)
    if n<=1 or np.isclose(x.sum(),0):
        return {"entropy":1.0,"divergence":0.0,"weight_raw":0.0,"n":n}
    p=x/x.sum()
    plog=np.zeros_like(p)
    mask=p>0
    plog[mask]=p[mask]*np.log(p[mask])
    e=float(-plog.sum()/np.log(n))
    d=max(0.0,1-e)
    return {"entropy":e,"divergence":d,"weight_raw":d,"n":n}

def _normalise_weights(vals: dict[str,float]):
    a=np.array(list(vals.values()),dtype=float)
    if len(a)==0:
        return {}
    if not np.isfinite(a).all() or a.sum()<=0:
        return {k:1/len(vals) for k in vals}
    return {k:float(v/a.sum()) for k,v in vals.items()}

def _normalise_agent_sheet(agent_df: pd.DataFrame | None):
    if agent_df is None or not len(agent_df):
        return pd.DataFrame()
    return _normalise_long(agent_df,{
        "level":["评分层级","层级","level"],
        "dimension":["一级维度","dimension"],
        "indicator":["二级指标","indicator","指标"],
        "agent_a":["Agent A评分","Agent A｜航空经济与市场需求","Agent A"],
        "agent_b":["Agent B评分","Agent B｜航空制造商市场进入","Agent B"],
        "agent_c":["Agent C评分","Agent C｜国际经营风险与长期可持续","Agent C"],
    })

def build_agent_scores(agent_df: pd.DataFrame | None):
    df=_normalise_agent_sheet(agent_df)
    rows=[]
    indicator_rows=df
    if len(df) and "level" in df.columns:
        indicator_rows=df[df["level"].astype(str).isin(["二级指标","indicator","Indicator"])]
    for name in indicator_names():
        hit=indicator_rows[indicator_rows.get("indicator",pd.Series(index=indicator_rows.index,dtype=str)).astype(str)==name] if len(indicator_rows) else pd.DataFrame()
        if len(hit):
            row=hit.iloc[0]
            vals=tuple(_num(pd.Series([row.get("agent_a"),row.get("agent_b"),row.get("agent_c")])).tolist())
            if all(pd.notna(v) and 1<=v<=5 for v in vals):
                rows.append({"二级指标":name,"Agent A评分":vals[0],"Agent B评分":vals[1],"Agent C评分":vals[2],"评分状态":"模板/用户评分"})
                continue
        default=DEFAULT_AGENT_SCORES[name]
        rows.append({"二级指标":name,"Agent A评分":default[0],"Agent B评分":default[1],"Agent C评分":default[2],"评分状态":"默认初始评分"})
    dfout=pd.DataFrame(rows)
    dfout["三Agent平均分"]=dfout[["Agent A评分","Agent B评分","Agent C评分"]].mean(axis=1)
    return dfout

def build_agent_dimension_scores(agent_df: pd.DataFrame | None):
    df=_normalise_agent_sheet(agent_df)
    rows=[]
    dimension_rows=df
    if len(df) and "level" in df.columns:
        dimension_rows=df[df["level"].astype(str).isin(["一级维度","dimension","Dimension"])]
    for dim, default in DEFAULT_AGENT_DIMENSION_SCORES.items():
        hit=dimension_rows[dimension_rows.get("dimension",pd.Series(index=dimension_rows.index,dtype=str)).astype(str)==dim] if len(dimension_rows) else pd.DataFrame()
        if len(hit):
            row=hit.iloc[0]
            vals=tuple(_num(pd.Series([row.get("agent_a"),row.get("agent_b"),row.get("agent_c")])).tolist())
            if all(pd.notna(v) and 1<=v<=5 for v in vals):
                rows.append({"一级维度":dim,"Agent A评分":vals[0],"Agent B评分":vals[1],"Agent C评分":vals[2],"评分状态":"模板/用户评分"})
                continue
        rows.append({"一级维度":dim,"Agent A评分":default[0],"Agent B评分":default[1],"Agent C评分":default[2],"评分状态":"默认初始评分"})
    out=pd.DataFrame(rows)
    out["三Agent平均分"]=out[["Agent A评分","Agent B评分","Agent C评分"]].mean(axis=1)
    return out

def calculate_weights(standardized: pd.DataFrame, agent_df: pd.DataFrame | None = None):
    # Country-level 2019-2023 mean scores are the entropy reference sample.
    score_cols=[name+"_标准化得分" for name in indicator_names()]
    ref=(standardized.loc[standardized["year"].between(2019,2023)]
         .groupby(["iso3","country_zh","country_en"],as_index=False)[score_cols].mean())
    entropy_intra={}
    diag=[]
    for dim, inds in DIMENSIONS.items():
        names=[x[0] for x in inds]
        nvalid=ref[[n+"_标准化得分" for n in names]].notna().sum(axis=1)
        eligible=ref.loc[nvalid>=3]
        stats={n:entropy_weight(eligible[n+"_标准化得分"]) for n in names}
        entropy_intra[dim]=_normalise_weights({n:stats[n]["divergence"] for n in names})
        for n in names:
            diag.append({"计算层级":"二级指标","一级维度":dim,"指标":n,
                         "信息熵":stats[n]["entropy"],"差异系数":stats[n]["divergence"],
                         "熵权":entropy_intra[dim][n],"有效国家数":stats[n]["n"],
                         "维度参考样本国家数":len(eligible)})
    # Dimension entropy uses the common sample meeting 3/4 in all five dimensions.
    common=np.ones(len(ref),dtype=bool)
    for dim,inds in DIMENSIONS.items():
        names=[x[0] for x in inds]
        common &= (ref[[n+"_标准化得分" for n in names]].notna().sum(axis=1)>=3).to_numpy()
    common_ref=ref.loc[common].copy()
    dim_scores={}
    for dim,inds in DIMENSIONS.items():
        names=[x[0] for x in inds]
        vals=common_ref[[n+"_标准化得分" for n in names]].to_numpy(float)
        valid=np.isfinite(vals)
        w=np.array([entropy_intra[dim][n] for n in names])
        denom=(valid*w[None,:]).sum(axis=1)
        numer=np.nansum(vals*w[None,:],axis=1)
        dim_scores[dim]=np.divide(numer,denom,out=np.full(len(vals),np.nan),where=denom>0)
    dim_stats={d:entropy_weight(pd.Series(v)) for d,v in dim_scores.items()}
    dim_entropy=_normalise_weights({d:dim_stats[d]["divergence"] for d in DIMENSIONS})
    for d in DIMENSIONS:
        diag.append({"计算层级":"一级维度","一级维度":d,"指标":"维度综合得分",
                     "信息熵":dim_stats[d]["entropy"],"差异系数":dim_stats[d]["divergence"],
                     "熵权":dim_entropy[d],"有效国家数":dim_stats[d]["n"],
                     "维度参考样本国家数":len(common_ref)})
    agent_scores=build_agent_scores(agent_df)
    agent_intra={}
    for dim, inds in DIMENSIONS.items():
        names=[x[0] for x in inds]
        av=agent_scores.set_index("二级指标").loc[names,"三Agent平均分"].to_dict()
        agent_intra[dim]=_normalise_weights(av)
    agent_dim_scores=build_agent_dimension_scores(agent_df)
    dim_agent_avg=agent_dim_scores.set_index("一级维度")["三Agent平均分"].to_dict()
    dim_agent=_normalise_weights(dim_agent_avg)
    weights={
        "等权重法":({"d":{d:.2 for d in DIMENSIONS}}, {d:{x[0]:.25 for x in inds} for d,inds in DIMENSIONS.items()}),
        "熵权法-仅二级指标":({"d":{d:.2 for d in DIMENSIONS}}, entropy_intra),
        "AI-Agent法":({"d":dim_agent}, agent_intra),
        "熵权法-一二级指标":({"d":dim_entropy}, entropy_intra),
    }
    # Flatten weight table.
    rows=[]
    for scheme,(dim_obj,intra) in weights.items():
        dimw=dim_obj["d"]
        for dim, inds in DIMENSIONS.items():
            for name,_,_,_ in inds:
                rows.append({"赋权方案":scheme,"一级维度":dim,"二级指标":name,
                             "一级维度权重":dimw[dim],"维度内二级权重":intra[dim][name],
                             "最终权重":dimw[dim]*intra[dim][name]})
    weight_df=pd.DataFrame(rows)
    agent_scores["一级维度"]=agent_scores["二级指标"].map({x[0]:d for d,inds in DIMENSIONS.items() for x in inds})
    agent_scores["AI-Agent维度内权重"]=agent_scores.apply(lambda r:agent_intra[r["一级维度"]][r["二级指标"]],axis=1)
    agent_dim_df=agent_dim_scores.copy()
    agent_dim_df["AI-Agent一级维度权重"]=agent_dim_df["一级维度"].map(dim_agent)
    return weights, weight_df, pd.DataFrame(diag), agent_scores, agent_dim_df, len(common_ref)

def score_one_stage(standardized: pd.DataFrame, weights: dict, included: dict[str,list[str]], active_dims: list[str]):
    out=standardized[["iso3","country_zh","country_en","year"]].copy()
    scheme_scores={}
    for scheme,(dim_obj,intra) in weights.items():
        dimw=dim_obj["d"]
        dscore_cols=[]
        for dim in active_dims:
            names=included[dim]
            cols=[n+"_标准化得分" for n in names]
            vals=standardized[cols].to_numpy(float)
            valid=np.isfinite(vals)
            # The dimension is active from its third included indicator; each country needs >=3 valid values.
            nvalid=valid.sum(axis=1)
            w=np.array([intra[dim][n] for n in names],dtype=float)
            denom=(valid*w[None,:]).sum(axis=1)
            numer=np.nansum(vals*w[None,:],axis=1)
            ds=np.divide(numer,denom,out=np.full(len(out),np.nan),where=denom>0)
            ds[nvalid<3]=np.nan
            out[f"{scheme}_{dim}_得分"]=ds
            out[f"{dim}_有效指标数"]=nvalid
            dscore_cols.append(f"{scheme}_{dim}_得分")
        dim_vals=out[dscore_cols].to_numpy(float)
        valid_dim=np.isfinite(dim_vals)
        active_dim_weights=np.array([dimw[d] for d in active_dims],dtype=float)
        if active_dim_weights.sum()<=0:
            active_dim_weights=np.ones(len(active_dims))/len(active_dims)
        else:
            active_dim_weights=active_dim_weights/active_dim_weights.sum()
        denom=(valid_dim*active_dim_weights[None,:]).sum(axis=1)
        numer=np.nansum(dim_vals*active_dim_weights[None,:],axis=1)
        comp=np.divide(numer,denom,out=np.full(len(out),np.nan),where=denom>0)
        comp[valid_dim.sum(axis=1)<len(active_dims)]=np.nan
        out[f"{scheme}_综合得分"]=comp
        out[f"{scheme}_排名"]=pd.Series(comp).rank(method="min",ascending=False).astype("Int64")
        out[f"{scheme}_有效维度数"]=valid_dim.sum(axis=1)
    out["有效二级指标数"]=sum(out.get(d+"_有效指标数",pd.Series(0,index=out.index)) for d in active_dims)
    out["已激活维度数"]=len(active_dims)
    return out

def make_period_score(df: pd.DataFrame, scheme: str, period: str, target_year: int):
    if period=="2023年" or period=="目标年度":
        g=df[df["year"]==target_year].copy()
        g["统计期间"]=f"{target_year}年"
        g["综合得分"]=g[f"{scheme}_综合得分"]
    elif period=="近三年":
        g=df[df["year"].between(target_year-2,target_year)].copy()
        vals=g.groupby(["iso3","country_zh","country_en"],as_index=False).agg(
            综合得分=(f"{scheme}_综合得分","mean"),
            有效年度数=(f"{scheme}_综合得分","count"),
        )
        vals.loc[vals["有效年度数"]<2,"综合得分"]=np.nan
        vals["统计期间"]=f"近三年（{target_year-2}—{target_year}）"
        return vals
    else:
        g=df[df["year"].between(target_year-4,target_year)].copy()
        vals=g.groupby(["iso3","country_zh","country_en"],as_index=False).agg(
            综合得分=(f"{scheme}_综合得分","mean"),
            有效年度数=(f"{scheme}_综合得分","count"),
        )
        vals.loc[vals["有效年度数"]<3,"综合得分"]=np.nan
        vals["统计期间"]=f"近五年（{target_year-4}—{target_year}）"
        return vals
    g["有效年度数"]=g[f"{scheme}_综合得分"].notna().astype(int)
    return g[["iso3","country_zh","country_en","综合得分","有效年度数","统计期间"]]

def calculate_all(standardized: pd.DataFrame, agent_df: pd.DataFrame | None, target_year: int):
    weights, weight_df, entropy_diag, agent_scores, agent_dim, common_n = calculate_weights(standardized,agent_df)
    # Build 20 stages; within each dimension sort indicators by 2023 coverage descending.
    coverage=[]
    target=standardized[standardized["year"]==target_year]
    ordered={}
    for dim, inds in DIMENSIONS.items():
        names=[x[0] for x in inds]
        counts={n:int(target[n+"_标准化得分"].notna().sum()) for n in names}
        ordered[dim]=sorted(names,key=lambda n:(-counts[n],names.index(n)))
        for rank,n in enumerate(ordered[dim],1):
            coverage.append({"一级维度":dim,"二级指标":n,"目标年度有效国家数":counts[n],
                             "目标年度缺失国家数":int(len(target)-counts[n]),
                             "目标年度覆盖率":counts[n]/len(target) if len(target) else np.nan,
                             "维度内覆盖率顺序":rank})
    order_rows=[]
    stage_order=[]
    for d in DIMENSIONS:
        for n in ordered[d]:
            stage_order.append((d,n))
    for global_no,(d,n) in enumerate(stage_order,1):
        order_rows.append({"全局阶段序号":global_no,"一级维度":d,"二级指标":n,
                           "维度顺序":list(DIMENSIONS).index(d)+1,
                           "维度内加入顺序":ordered[d].index(n)+1})
    stage_results={}
    stage_detail=[]
    previous_ranks={}
    for stage_no,(dim,new_name) in enumerate(stage_order,1):
        included={d:[] for d in DIMENSIONS}
        # Rebuild included set up to current stage.
        for d,n in stage_order[:stage_no]:
            included[d].append(n)
        active_dims=[d for d in DIMENSIONS if len(included[d])>=3]
        meta={"阶段序号":stage_no,"新增一级维度":dim,"新增二级指标":new_name,
              "累计纳入二级指标数":stage_no,"已激活维度":"、".join(active_dims),
              "新增维度累计指标数":len(included[dim]),"新增维度本阶段是否激活":len(included[dim])==3}
        stage_results[stage_no]={}
        if not active_dims:
            continue
        for scheme in SCHEMES:
            scores=score_one_stage(standardized,weights,included,active_dims)
            scores["year"]=standardized["year"].values
            for period in ["目标年度","近三年","近五年"]:
                period_df=make_period_score(scores,scheme,period,target_year)
                period_df=period_df.dropna(subset=["综合得分"]).sort_values("综合得分",ascending=False).reset_index(drop=True)
                period_df["排名"]=np.arange(1,len(period_df)+1)
                period_df["阶段序号"]=stage_no
                period_df["阶段名称"]=f"{stage_no:02d}｜{dim}｜{new_name}"
                period_df["新增一级维度"]=dim
                period_df["新增二级指标"]=new_name
                period_df["已激活维度"]=meta["已激活维度"]
                period_df["赋权方案"]=scheme
                key=(period,scheme)
                stage_results[stage_no][key]=period_df
                for _,r in period_df.iterrows():
                    stage_detail.append({
                        "统计期间":period,"赋权方案":scheme,"阶段序号":stage_no,
                        "阶段名称":period_df["阶段名称"].iloc[0],"新增一级维度":dim,
                        "新增二级指标":new_name,"ISO3代码":r["iso3"],
                        "国家中文名":r["country_zh"],"国家英文名":r["country_en"],
                        "综合得分":r["综合得分"],"排名":r["排名"],
                        "有效年度数":r.get("有效年度数",1),"已激活维度":meta["已激活维度"],
                    })
    detail_df=pd.DataFrame(stage_detail)
    if len(detail_df):
        detail_df["上一阶段排名"]=np.nan
        detail_df["相邻阶段名次变化"]=np.nan
        detail_df["上一阶段同样本排名"]=np.nan
        detail_df["本阶段同样本排名"]=np.nan
        detail_df["相邻阶段名次变化_同样本"]=np.nan
        group_cols=["统计期间","赋权方案"]
        for (period_key,scheme_key),g in detail_df.groupby(group_cols):
            stages=sorted(g["阶段序号"].unique())
            for prev_stage,cur_stage in zip(stages[:-1],stages[1:]):
                prev=g[g["阶段序号"]==prev_stage].copy()
                cur=g[g["阶段序号"]==cur_stage].copy()
                prev_map=prev.set_index("ISO3代码")["排名"].to_dict()
                mask=(detail_df["统计期间"]==period_key)&(detail_df["赋权方案"]==scheme_key)&(detail_df["阶段序号"]==cur_stage)
                detail_df.loc[mask,"上一阶段排名"]=detail_df.loc[mask,"ISO3代码"].map(prev_map)
                detail_df.loc[mask,"相邻阶段名次变化"]=detail_df.loc[mask,"上一阶段排名"]-detail_df.loc[mask,"排名"]
                common=sorted(set(prev["ISO3代码"]) & set(cur["ISO3代码"]))
                if common:
                    prev_common=prev[prev["ISO3代码"].isin(common)].copy()
                    cur_common=cur[cur["ISO3代码"].isin(common)].copy()
                    prev_common["same_rank"]=prev_common["综合得分"].rank(method="min",ascending=False)
                    cur_common["same_rank"]=cur_common["综合得分"].rank(method="min",ascending=False)
                    pmap=prev_common.set_index("ISO3代码")["same_rank"].to_dict()
                    cmap=cur_common.set_index("ISO3代码")["same_rank"].to_dict()
                    detail_df.loc[mask,"上一阶段同样本排名"]=detail_df.loc[mask,"ISO3代码"].map(pmap)
                    detail_df.loc[mask,"本阶段同样本排名"]=detail_df.loc[mask,"ISO3代码"].map(cmap)
                    detail_df.loc[mask,"相邻阶段名次变化_同样本"]=detail_df.loc[mask,"上一阶段同样本排名"]-detail_df.loc[mask,"本阶段同样本排名"]
    order_df=pd.DataFrame(order_rows)
    coverage_df=pd.DataFrame(coverage)
    # Final stage scores for annual and period views.
    final={}
    full_final=score_one_stage(standardized,weights,{d:[x[0] for x in DIMENSIONS[d]] for d in DIMENSIONS},list(DIMENSIONS))
    full_final["year"]=standardized["year"].values
    for period in ["目标年度","近三年","近五年"]:
        for scheme in SCHEMES:
            p=make_period_score(full_final,scheme,period,target_year)
            p=p.dropna(subset=["综合得分"]).sort_values("综合得分",ascending=False).reset_index(drop=True)
            p["排名"]=np.arange(1,len(p)+1)
            p["赋权方案"]=scheme
            final[(period,scheme)]=p
    # Summary counts and major economy rankings.
    count_rows=[]
    for stage_no in range(1,21):
        for period in ["目标年度","近三年","近五年"]:
            for scheme in SCHEMES:
                d=stage_results.get(stage_no,{}).get((period,scheme),pd.DataFrame())
                count_rows.append({"阶段序号":stage_no,"统计期间":period,"赋权方案":scheme,"有效国家数":len(d)})
    counts_df=pd.DataFrame(count_rows)
    # Final-stage dimension scores and a compact rank-change wide table.
    final_dim_rows=[]
    for period in ["目标年度","近三年","近五年"]:
        for scheme in SCHEMES:
            p=final[(period,scheme)].copy()
            if period=="目标年度":
                year_df=full_final[full_final["year"]==target_year].copy()
                year_df=year_df.rename(columns={"iso3":"iso3","country_zh":"country_zh","country_en":"country_en"})
                for _,r in p.iterrows():
                    src=year_df[year_df["iso3"]==r["iso3"]]
                    if len(src):
                        rr=src.iloc[0]
                        row={"统计期间":period,"赋权方案":scheme,"iso3":r["iso3"],"country_zh":r["country_zh"],
                             "country_en":r["country_en"],"综合得分":r["综合得分"],"排名":r["排名"]}
                        for d in DIMENSIONS:
                            row[d+"_得分"]=rr.get(f"{scheme}_{d}_得分",np.nan)
                            row[d+"_有效指标数"]=rr.get(d+"_有效指标数",np.nan)
                        final_dim_rows.append(row)
            else:
                # Period-level dimension means use the same valid-year threshold as the composite.
                annual=full_final[full_final["year"].between(target_year-(2 if period=="近三年" else 4),target_year)].copy()
                for _,r in p.iterrows():
                    src=annual[(annual["iso3"]==r["iso3"]) & annual[f"{scheme}_综合得分"].notna()]
                    row={"统计期间":period,"赋权方案":scheme,"iso3":r["iso3"],"country_zh":r["country_zh"],
                         "country_en":r["country_en"],"综合得分":r["综合得分"],"排名":r["排名"],
                         "有效年度数":r.get("有效年度数",np.nan)}
                    for d in DIMENSIONS:
                        vals=src[f"{scheme}_{d}_得分"].dropna()
                        row[d+"_得分"]=vals.mean() if len(vals)>=(2 if period=="近三年" else 3) else np.nan
                        row[d+"_有效指标数"]=src[d+"_有效指标数"].mean() if len(src) else np.nan
                    final_dim_rows.append(row)
    final_detail_df=pd.DataFrame(final_dim_rows)
    wide_rows=[]
    if len(detail_df):
        for (period_key,scheme_key),g in detail_df.groupby(["统计期间","赋权方案"]):
            pivot=g.pivot_table(index=["ISO3代码","国家中文名","国家英文名"],columns="阶段序号",values="排名",aggfunc="first")
            pivot.columns=[f"阶段{int(c):02d}_排名" for c in pivot.columns]
            wide_rows.append(pivot.reset_index().assign(统计期间=period_key,赋权方案=scheme_key))
    rank_wide_df=pd.concat(wide_rows,ignore_index=True) if wide_rows else pd.DataFrame()
    return {
        "weights":weights,"weight_df":weight_df,"entropy_diag":entropy_diag,
        "agent_scores":agent_scores,"agent_dim":agent_dim,"entropy_common_n":common_n,
        "ordered_indicators":ordered,"order_df":order_df,"coverage_df":coverage_df,
        "stage_results":stage_results,"stage_detail":detail_df,"final":final,
        "counts_df":counts_df,"annual_final":full_final,"final_detail":final_detail_df,
        "rank_wide":rank_wide_df,
    }
