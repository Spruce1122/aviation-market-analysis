# 部署说明

本项目是 `aviation-market-analysis` 仓库中的独立Streamlit子应用，原有根目录ASK/RPK应用保持不变。

## Streamlit Community Cloud

创建一个新应用并使用以下设置：

- Repository：`Spruce1122/aviation-market-analysis`
- Branch：`feature/market-attractiveness-app`
- Main file path：`market_attractiveness/app.py`
- Python：3.12

仓库根目录的`requirements.txt`已包含Streamlit、Pandas、NumPy和OpenPyXL等依赖。部署成功后，商飞用户通过新应用网址访问。

## 本地运行

在仓库根目录执行：

```bash
pip install -r requirements.txt
streamlit run market_attractiveness/app.py
```

## 数据模板

网页左侧下载`国家航空市场吸引力_数据更新模板.xlsx`。所有五维20项指标集中在`01_五维原始数据`一个Sheet；第1行为标题和维度分组，第2行为来源，第3行为指标名，第4行起为国家—年份原始值。数据以ISO3代码和年份匹配。

## 部署边界

当前版本上传文件和计算结果仅保存在当前Streamlit会话内存中。正式交付商飞前，应在其认可的内部服务器或受控云环境部署，并配置企业访问控制、日志留存和数据保密策略。
