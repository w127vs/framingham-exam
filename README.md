# Framingham 十年冠心病風險預測

以 `TenYearCHD` 為結果變項的期末考專案：資料檢視、清理、建模、用 autoresearch 嘗試改進，最後做成互動網頁報告。

**報告網頁**：<https://w127vs.github.io/framingham-exam/>（原始檔為根目錄的 [index.html](index.html)）

## 資料來源

- 檔案：`data/framingham.csv`，4240 列 × 16 欄，SHA-256 `2c0e57dc0361b420becf1facec0a054af06c420eae0ae2faf0fdc8591fadb018`。原始檔只有 CR 換行，本專案不修改它。
- 欄位定義：[FraminghamHeartStudy-description.pdf](https://pengdsci.github.io/datasets/FraminghamHeartStudy/FraminghamHeartStudy-description.pdf)。
- 資料檔的授權條款：未驗證。

## 主要結果

最終模型是 logistic regression（基準模型）；補值與標準化放在 pipeline 內。

| 項目 | 結果 |
|---|---|
| 清理 | `glucose` < 50 的 13 筆改為缺值，其餘可疑值保留 |
| 訓練資料／test set | 3392 筆（CHD=1 515）／848 筆（CHD=1 129） |
| 5-fold CV AUC | 0.736（標準差 0.005） |
| **test AUC** | **0.702（95% CI 0.653–0.749）** |
| 敏感度／特異度（閾值 0.151） | 0.620（0.532–0.703）／0.677（0.644–0.713） |

autoresearch 試了 4 輪（衍生特徵、正則化、spline、隨機森林），CV AUC 都沒有超過基準。test set 只評估一次。

**限制**：沒有外部驗證、未評估模型校準；glucose 保留原值的敏感度分析未完成；清理規則是看過全部資料後決定的。

## 重跑指令

環境：Windows 11、Python 3.15.3、scikit-learn 1.10.0、pandas 3.1.2、numpy 2.5.5、Node.js 24（瀏覽器測試用，另需 Edge 或 Chrome）。其他版本未驗證。

```bash
pip install scikit-learn==1.10.0 pandas==3.1.2 numpy==2.5.5
export PYTHONIOENCODING=utf-8          # PowerShell：$env:PYTHONIOENCODING="utf-8"

python scripts/q1_report.py            # 第 1 題描述性統計（另存新版號，不覆寫）
python scripts/q2_clean.py             # 第 2 題清理，輸出到 QC/
python scripts/q3_split.py             # 切分訓練資料與 test set
python scripts/evaluate.py             # 訓練資料 5-fold CV AUC
python scripts/q4_report.py            # 產生 index.html
node scripts/q4_browser_test.mjs index.html <截圖資料夾>   # 資料夾需先建立
```

`scripts/q3_test_eval.py`（test set 評估）在結果檔已存在時會拒絕執行，這是刻意的；結果見 [reports/q3_test_結果.txt](reports/q3_test_結果.txt)。

## 目錄

| 路徑 | 內容 |
|---|---|
| `data/` | 原始資料（唯讀） |
| `QC/` | 清理後資料、切分結果、修改紀錄 |
| `scripts/` | 各題程式 |
| `reports/` | 各題報告與 test 結果 |
| `autoresearch/` | autoresearch 逐次紀錄 |
| `answers.md` | 各題文字回答 |
| `logs/執行紀錄.md` | 每一題的指令、輸出與未驗證事項 |
