"""第 3 題：評估程式（寫好後不可再修改）。

只用訓練資料做分層 5-fold 交叉驗證，指標為 ROC AUC，印出平均與標準差。
模型由 model.py 的 build_model() 提供。

防呆：
- 訓練檔 SHA-256 必須與切分時相同。
- 執行期間（含匯入 model.py）禁止開啟 test set 與未切分的資料檔。
"""

import hashlib
import sys
from pathlib import Path

根目錄 = Path(__file__).resolve().parent.parent
訓練檔 = 根目錄 / "QC" / "q3_train.csv"
訓練雜湊 = "34c446a503230e3ee0e940aff11f9b1124ad0fd62dd2d015a973232522677c18"
禁止檔名 = ("q3_test", "framingham_clean", "framingham.csv")
結果欄 = "TenYearCHD"
折數 = 5
亂數種子 = 42


def 攔截開檔(事件, 參數):
    if 事件 == "open" and 參數 and isinstance(參數[0], (str, bytes, Path)):
        名稱 = str(參數[0]).lower()
        if any(字 in 名稱 for 字 in 禁止檔名):
            raise RuntimeError(f"交叉驗證期間禁止讀取：{參數[0]}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.addaudithook(攔截開檔)

    import pandas as pd
    from sklearn.model_selection import StratifiedKFold, cross_val_score

    if hashlib.sha256(訓練檔.read_bytes()).hexdigest() != 訓練雜湊:
        sys.exit("訓練資料 SHA-256 不符，停止執行")

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from model import build_model

    資料 = pd.read_csv(訓練檔)
    X = 資料.drop(columns=結果欄)
    y = 資料[結果欄]

    切分 = StratifiedKFold(n_splits=折數, shuffle=True, random_state=亂數種子)
    分數 = cross_val_score(build_model(), X, y, cv=切分, scoring="roc_auc",
                         error_score="raise")

    print(f"訓練資料 {len(資料)} 筆，CHD=1 {int(y.sum())} 筆")
    print("各折 AUC：" + ", ".join(f"{值:.6f}" for 值 in 分數))
    print(f"CV AUC 平均：{分數.mean():.6f}")
    print(f"CV AUC 標準差：{分數.std():.6f}")


if __name__ == "__main__":
    main()
