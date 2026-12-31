"""第 3 題：切出 test set。

以 TenYearCHD 分層，切出 20% 作為 test set，random_state 固定為 42。
輸入：QC/framingham_clean_v1.csv
輸出：QC/q3_train.csv、QC/q3_test.csv
直接依原始文字列寫出，不改任何數值格式，缺值維持 NA。
"""

import hashlib
import sys
from pathlib import Path

from sklearn.model_selection import train_test_split

根目錄 = Path(__file__).resolve().parent.parent
來源 = 根目錄 / "QC" / "framingham_clean_v1.csv"
訓練檔 = 根目錄 / "QC" / "q3_train.csv"
測試檔 = 根目錄 / "QC" / "q3_test.csv"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    行 = 來源.read_bytes().decode("utf-8").splitlines()
    表頭, 資料 = 行[0], 行[1:]
    位置 = 表頭.split(",").index("TenYearCHD")
    結果 = [int(一行.split(",")[位置]) for 一行 in 資料]

    訓練索引, 測試索引 = train_test_split(
        list(range(len(資料))), test_size=0.2, stratify=結果, random_state=42)
    assert not set(訓練索引) & set(測試索引)
    assert len(訓練索引) + len(測試索引) == len(資料)

    for 名稱, 路徑, 索引 in [("訓練資料", 訓練檔, sorted(訓練索引)),
                         ("test set", 測試檔, sorted(測試索引))]:
        內容 = "\n".join([表頭] + [資料[i] for i in 索引]) + "\n"
        路徑.write_bytes(內容.encode("utf-8"))
        陽性 = sum(結果[i] for i in 索引)
        print(f"{名稱}：{len(索引)} 筆，CHD=1 {陽性} 筆（{陽性 / len(索引):.2%}）")
        print(f"  {路徑.name} SHA-256：{hashlib.sha256(路徑.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
