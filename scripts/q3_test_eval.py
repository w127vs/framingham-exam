"""第 3 題：最終模型在 test set 上的一次性評估。

- 以全部訓練資料訓練 model.py 的模型，對 test set 評估。
- 95% 信賴區間：對 test set 做 percentile bootstrap（2000 次，random_state=42）。
- 主要閾值只用訓練資料決定：5-fold out-of-fold 預測機率的 Youden's J 最大處；
  另列閾值 0.5 供對照。
- 結果檔已存在時拒絕執行，避免重複評估 test set。
"""

import hashlib
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score, roc_curve
from sklearn.model_selection import StratifiedKFold, cross_val_predict

from model import build_model

根目錄 = Path(__file__).resolve().parent.parent
訓練檔 = 根目錄 / "QC" / "q3_train.csv"
測試檔 = 根目錄 / "QC" / "q3_test.csv"
結果檔 = 根目錄 / "reports" / "q3_test_結果.txt"
預測檔 = 根目錄 / "reports" / "q3_test_預測值.csv"
雜湊表 = {
    訓練檔: "34c446a503230e3ee0e940aff11f9b1124ad0fd62dd2d015a973232522677c18",
    測試檔: "9abdc0b6f509a7549010af6bc71d0db7355d4afbe6c7ffefcdfa772ea1506929",
}
結果欄 = "TenYearCHD"
種子 = 42
重抽次數 = 2000


def 敏感特異(y, p, 閾值):
    判陽 = p >= 閾值
    tp = int((判陽 & (y == 1)).sum())
    fn = int((~判陽 & (y == 1)).sum())
    tn = int((~判陽 & (y == 0)).sum())
    fp = int((判陽 & (y == 0)).sum())
    return tp / (tp + fn), tn / (tn + fp), tp, fn, tn, fp


def 評估(訓練, 測試):
    """回傳（輸出文字行, 測試預測機率）。"""
    X, y = 訓練.drop(columns=結果欄), 訓練[結果欄].to_numpy()
    X測, y測 = 測試.drop(columns=結果欄), 測試[結果欄].to_numpy()

    切分 = StratifiedKFold(n_splits=5, shuffle=True, random_state=種子)
    oof = cross_val_predict(build_model(), X, y, cv=切分,
                            method="predict_proba")[:, 1]
    偽陽率, 真陽率, 閾值們 = roc_curve(y, oof)
    主閾值 = float(閾值們[np.argmax(真陽率 - 偽陽率)])

    模型 = build_model().fit(X, y)
    p = 模型.predict_proba(X測)[:, 1]
    閾值清單 = [("Youden（由訓練資料決定）", 主閾值), ("0.5（對照）", 0.5)]

    亂數 = np.random.default_rng(種子)
    抽樣 = {"AUC": []}
    for 名, _ in 閾值清單:
        抽樣[名 + "敏感度"], 抽樣[名 + "特異度"] = [], []
    while len(抽樣["AUC"]) < 重抽次數:
        i = 亂數.integers(0, len(y測), len(y測))
        if y測[i].min() == y測[i].max():
            continue
        抽樣["AUC"].append(roc_auc_score(y測[i], p[i]))
        for 名, t in 閾值清單:
            敏, 特 = 敏感特異(y測[i], p[i], t)[:2]
            抽樣[名 + "敏感度"].append(敏)
            抽樣[名 + "特異度"].append(特)

    def 區間(鍵):
        低, 高 = np.percentile(抽樣[鍵], [2.5, 97.5])
        return f"95% CI {低:.6f}–{高:.6f}"

    行 = [
        f"訓練資料 {len(y)} 筆（CHD=1 {int(y.sum())}）；test set {len(y測)} 筆（CHD=1 {int(y測.sum())}）",
        f"test AUC：{roc_auc_score(y測, p):.6f}（{區間('AUC')}）",
        f"bootstrap {重抽次數} 次，random_state={種子}",
    ]
    for 名, t in 閾值清單:
        敏, 特, tp, fn, tn, fp = 敏感特異(y測, p, t)
        行 += [
            f"閾值 {名}＝{t:.6f}",
            f"  敏感度 {敏:.6f}（{區間(名 + '敏感度')}）",
            f"  特異度 {特:.6f}（{區間(名 + '特異度')}）",
            f"  TP={tp} FN={fn} TN={tn} FP={fp}",
        ]
    return 行, p


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if 結果檔.exists() or 預測檔.exists():
        sys.exit("test set 已評估過，拒絕再次執行")
    for 檔, 值 in 雜湊表.items():
        assert hashlib.sha256(檔.read_bytes()).hexdigest() == 值, f"{檔.name} 雜湊不符"

    測試 = pd.read_csv(測試檔)
    行, p = 評估(pd.read_csv(訓練檔), 測試)

    pd.DataFrame({"y": 測試[結果欄], "預測機率": p}).to_csv(
        預測檔, index=False, lineterminator="\n", encoding="utf-8")
    結果檔.write_bytes(("\n".join(行) + "\n").encode("utf-8"))
    print("\n".join(行))


if __name__ == "__main__":
    main()
