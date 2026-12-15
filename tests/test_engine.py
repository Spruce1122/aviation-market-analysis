from io import BytesIO
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from openpyxl import Workbook

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import engine


def make_single_sheet_bytes():
    wb = Workbook()
    ws = wb.active
    ws.title = "01_五维原始数据"
    ws.append(["国家航空市场吸引力评价系统｜五维原始数据总表"])
    ws.append(["识别字段", "国家代码表", "WDI", "WDI"] + ["WDI"] * 20)
    headers = [
        "ISO3代码", "国家中文名", "国家英文名", "年份",
        "人均GDP（现价美元）", "GDP年增长率", "最终消费支出占GDP比重", "GDP总量（现价美元）",
        "航空客运量", "全球航空承运人起飞架次", "国际旅游支出", "国际旅游出入境总人次",
        "互联网使用率", "高技术出口额（现价美元）", "科技论文每百万人", "全要素生产率（TFP）",
        "世界不确定性指数（WUI）", "能源成本暴露（EnergyCost_6）", "CORSIA覆盖暴露度", "航空运输STRI",
        "人口增长率", "基尼系数", "预期寿命", "人口总数",
    ]
    ws.append(headers)
    for year, corsia, stri in [(2021, 0, 0), (2022, 0.25, 0), (2023, 0.3, 0.1)]:
        ws.append([
            "AAA", "测试国", "Testland", year,
            10000 + year, 2.0, 65.0, 1e9,
            100000, 1000, 200000, 50000 + year,
            70.0, 1000000, 150.0, 1.1,
            0.2, 3.0, corsia, stri,
            1.0, 35.0, 75.0, 1000000,
        ])
    bio = BytesIO()
    wb.save(bio)
    return bio.getvalue()


def test_twenty_indicators_and_dimension_order():
    assert sum(len(v) for v in engine.DIMENSIONS.values()) == 20
    assert list(engine.DIMENSIONS.keys()) == [
        "宏观经济", "微观市场", "技术发展", "政策法规与外部经营不确定性", "社会文化"
    ]


def test_single_sheet_upload_and_zero_rules():
    panel, audit, warnings = engine.read_template_workbook(make_single_sheet_bytes())
    assert len(panel) == 3
    assert panel["iso3"].nunique() == 1
    assert panel["corsia_exposure_raw"].eq(0).sum() == 1
    assert panel.loc[panel["corsia_exposure_raw"].eq(0), "corsia_exposure"].isna().all()
    assert panel.loc[panel["stri_air_0_1"].eq(0), "stri_air_0_1"].notna().all()
    assert panel["tourism_visitors_total"].notna().sum() == 1
    assert "01_五维原始数据" in audit


def test_uploaded_user_workbook_structure_and_corsia_handling():
    sample = Path("/mnt/data/国家航空市场吸引力_五维原始数据总表_上传版(1).xlsx")
    if not sample.exists():
        return
    panel, audit, warnings = engine.read_template_workbook(sample.read_bytes())
    assert panel["iso3"].nunique() == 181
    assert panel["year"].min() == 2000
    assert panel["year"].max() == 2025
    assert panel.loc[panel["corsia_exposure_raw"].eq(0), "corsia_exposure"].isna().all()
    assert panel["corsia_exposure"].eq(0).sum() == 0
    assert panel.loc[panel["stri_air_0_1"].eq(0), "stri_air_0_1"].notna().all()
    standardized, params = engine.standardize_panel(panel)
    assert len(params) == 20
    result = engine.calculate_all(standardized, None, 2023)
    assert len(result["order_df"]) == 20
    assert len(result["weight_df"]) == 80
    assert len(result["stage_detail"]) > 0
    assert set(result["weight_df"]["赋权方案"].unique()) == set(engine.SCHEMES.keys())
    for scheme in engine.SCHEMES:
        assert len(result["final"][("目标年度", scheme)]) > 0
        assert len(result["final"][("近三年", scheme)]) > 0
        assert len(result["final"][("近五年", scheme)]) > 0
