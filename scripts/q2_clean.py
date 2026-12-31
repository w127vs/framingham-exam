"""第 2 題：資料清理。

決定：glucose < 50 改為缺值（NA），其餘可疑值一律保留；不做任何補值。
輸出：
  QC/framingham_clean_v1.csv  清理後資料
  QC/逐格修改明細.csv          清理前後逐格比對出的差異
  QC/查核清單.csv              每一個可疑值的決定與理由
  QC/資料修改紀錄.md            修改摘要

原始資料只讀取，不寫入。「列號」為資料列號（不含標題列，從 1 起算）。
"""

import csv
import hashlib
import io
from pathlib import Path

根目錄 = Path(__file__).resolve().parent.parent
原始檔 = 根目錄 / "data" / "framingham.csv"
輸出夾 = 根目錄 / "QC"
原始雜湊 = "2c0e57dc0361b420becf1facec0a054af06c420eae0ae2faf0fdc8591fadb018"
遺漏 = "NA"


def 雜湊(路徑):
    return hashlib.sha256(路徑.read_bytes()).hexdigest()


def 數(文字):
    return None if 文字 == 遺漏 else float(文字)


def 讀原始資料():
    # 原始檔只有 CR 換行；splitlines() 可正確切分
    行 = 原始檔.read_bytes().decode("utf-8").splitlines()
    欄 = 行[0].split(",")
    列 = [dict(zip(欄, 一行.split(","))) for 一行 in 行[1:]]
    return 欄, 列


def 寫csv(路徑, 表頭, 資料, 編碼="utf-8-sig"):
    緩衝 = io.StringIO()
    寫手 = csv.writer(緩衝, lineterminator="\n")
    寫手.writerow(表頭)
    寫手.writerows(資料)
    路徑.write_bytes(緩衝.getvalue().encode(編碼))


def 大於(值, 門檻):
    return 值 is not None and 值 > 門檻


# ---- 可疑值規則：(編號, 欄位, 說明, 條件, 決定, 理由) ----
# 條件傳入「一列原始資料」
極端值規則 = [
    ("A1", "totChol", "totChol 高於 450 但低於 600",
     lambda r: 大於(數(r["totChol"]), 450) and 數(r["totChol"]) < 600,
     "保留", "偏高，但臨床上可能出現"),
    ("A2", "totChol", "totChol ≥600",
     lambda r: 數(r["totChol"]) is not None and 數(r["totChol"]) >= 600,
     "保留", "可能為家族性高膽固醇血症（本資料無法確認）"),
    ("A3", "sysBP", "sysBP 高於 250",
     lambda r: 大於(數(r["sysBP"]), 250),
     "保留", "受試者 64 歲、有高血壓且未服藥，sysBP 295／diaBP 135 與其他欄位一致"),
    ("A4", "diaBP", "diaBP 高於 130",
     lambda r: 大於(數(r["diaBP"]), 130),
     "保留", "同列 sysBP 皆在 200 以上且 prevalentHyp＝1，彼此一致"),
    ("A5", "BMI", "BMI 高於 50",
     lambda r: 大於(數(r["BMI"]), 50),
     "保留", "重度肥胖是可能的，且同列有高血壓"),
    ("A6", "heartRate", "heartRate 高於 130",
     lambda r: 大於(數(r["heartRate"]), 130),
     "保留", "可能為心搏過速（例如心律不整）"),
    ("A7", "cigsPerDay", "cigsPerDay 高於 60",
     lambda r: 大於(數(r["cigsPerDay"]), 60),
     "保留", "極端但可能，且 currentSmoker＝1"),
    ("A8", "glucose", "glucose 低於 50",
     lambda r: 數(r["glucose"]) is not None and 數(r["glucose"]) < 50,
     "改為缺值",
     "臨床上低於 50 通常伴隨低血糖症狀，且無法回查確認。"
     "限制：glucose 整體分布偏低，<50 不一定是錯誤"),
    ("A9", "glucose", "glucose 高於 300",
     lambda r: 大於(數(r["glucose"]), 300),
     "保留", "同列 diabetes＝1，彼此一致"),
    ("A10", "sysBP", "脈壓（sysBP − diaBP）大於 120",
     lambda r: 數(r["sysBP"]) - 數(r["diaBP"]) > 120,
     "保留", "收縮壓大於舒張壓，沒有邏輯矛盾"),
]


def 血壓偏高(r):
    return 數(r["sysBP"]) >= 140 or 數(r["diaBP"]) >= 90


不一致規則 = [
    ("B10", "prevalentHyp", "prevalentHyp＝0 但血壓 ≥140/90",
     lambda r: r["prevalentHyp"] == "0" and 血壓偏高(r),
     "保留", "單次量測偏高不等於已診斷高血壓"),
    ("B11", "prevalentHyp", "prevalentHyp＝1、未服藥且血壓 <140/90",
     lambda r: r["prevalentHyp"] == "1" and r["BPMeds"] == "0" and not 血壓偏高(r),
     "保留", "可能是血壓波動或非藥物控制"),
    ("B12", "glucose", "diabetes＝0 但 glucose ≥126",
     lambda r: r["diabetes"] == "0" and 數(r["glucose"]) is not None and 數(r["glucose"]) >= 126,
     "保留", "可能未空腹或尚未診斷"),
    ("B13", "glucose", "diabetes＝1 但 glucose <126",
     lambda r: r["diabetes"] == "1" and 數(r["glucose"]) is not None and 數(r["glucose"]) < 126,
     "保留", "可能是治療後血糖受控"),
]


def 完整列數(欄, 列):
    return sum(all(r[c] != 遺漏 for c in 欄) for r in 列)


def 遺漏統計(欄, 列):
    各欄 = {c: sum(r[c] == 遺漏 for r in 列) for c in 欄}
    return 各欄, sum(各欄.values()), len(列) - 完整列數(欄, 列)


def main():
    assert 雜湊(原始檔) == 原始雜湊, "原始資料 SHA-256 不符，停止執行"
    欄, 原始 = 讀原始資料()
    清理後 = [dict(r) for r in 原始]

    查核 = []
    各項筆數 = []
    for 編號, 欄位, 說明, 條件, 決定, 理由 in 極端值規則 + 不一致規則:
        命中 = [i for i, r in enumerate(原始) if 條件(r)]
        各項筆數.append((編號, 說明, len(命中), 決定, 理由))
        for i in 命中:
            r = 原始[i]
            if 決定 == "改為缺值":
                清理後[i][欄位] = 遺漏
            查核.append([編號, i + 1, 欄位, 說明, r[欄位], 清理後[i][欄位], 決定, 理由,
                       r["age"], r["sysBP"], r["diaBP"], r["BPMeds"],
                       r["prevalentHyp"], r["diabetes"], r["glucose"]])

    # 同一格若依其他規則改為缺值，原本標「保留」的列要一併註明，避免前後矛盾
    for q in 查核:
        if q[6] == "保留" and q[4] != q[5]:
            q[6] = "依 A8 改為缺值"
            q[7] += "；本格另依 A8 改為缺值"

    # 修改明細由清理前後實際逐格比對產生，不依賴上面的規則
    理由表 = {(q[1], q[2]): (q[0], q[7]) for q in 查核 if q[6] == "改為缺值"}
    明細 = []
    for i, (前, 後) in enumerate(zip(原始, 清理後), start=1):
        for c in 欄:
            if 前[c] != 後[c]:
                編號, 理由 = 理由表[(i, c)]
                明細.append([i, c, 前[c], 後[c], 編號, 理由])

    輸出夾.mkdir(exist_ok=True)
    清理檔 = 輸出夾 / "framingham_clean_v1.csv"
    寫csv(清理檔, 欄, [[r[c] for c in 欄] for r in 清理後], 編碼="utf-8")
    寫csv(輸出夾 / "逐格修改明細.csv",
         ["列號", "欄位", "原值", "新值", "規則編號", "理由"], 明細)
    寫csv(輸出夾 / "查核清單.csv",
         ["規則編號", "列號", "欄位", "可疑情況", "原值", "清理後值", "決定", "理由",
          "age", "sysBP", "diaBP", "BPMeds", "prevalentHyp", "diabetes", "glucose（原值）"],
         查核)

    前各欄, 前格, 前列 = 遺漏統計(欄, 原始)
    後各欄, 後格, 後列 = 遺漏統計(欄, 清理後)
    前完整, 後完整 = 完整列數(欄, 原始), 完整列數(欄, 清理後)

    文 = [
        "# 資料修改紀錄（第 2 題）",
        "",
        f"- 原始資料：`data/framingham.csv`（SHA-256 `{原始雜湊}`），未修改",
        "- 清理程式：`scripts/q2_clean.py`",
        f"- 清理後資料：`QC/framingham_clean_v1.csv`（SHA-256 `{雜湊(清理檔)}`；換行字元為 LF）",
        "- 逐格修改明細：`QC/逐格修改明細.csv`",
        "- 查核清單：`QC/查核清單.csv`（每個可疑值的決定與理由）",
        "- 列號為資料列號（不含標題列，從 1 起算）",
        "",
        "## 清理前後比較",
        "",
        "| 項目 | 清理前 | 清理後 |",
        "|---|---|---|",
        f"| 資料列數 | {len(原始)} | {len(清理後)} |",
        f"| 欄數 | {len(欄)} | {len(欄)} |",
        f"| 完整列數 | {前完整} | {後完整} |",
        f"| 至少一欄遺漏的列數 | {前列} | {後列} |",
        f"| 遺漏儲存格 | {前格} | {後格} |",
        f"| glucose 遺漏筆數 | {前各欄['glucose']} | {後各欄['glucose']} |",
        "",
        f"修改儲存格共 {len(明細)} 格。沒有刪除任何列或欄，沒有補值。",
        "",
        "## 各可疑情況的決定",
        "",
        "同一列可能同時符合多項，各項筆數不可直接相加。",
        "",
        "| 編號 | 可疑情況 | 筆數 | 決定 | 理由 |",
        "|---|---|---|---|---|",
    ]
    文 += [f"| {a} | {b} | {c} | {d} | {e} |" for a, b, c, d, e in 各項筆數]
    文 += [
        "",
        "## 遺漏值",
        "",
        "原有的遺漏值全部維持 `NA`（包含 currentSmoker＝1 但 cigsPerDay 遺漏者）。"
        "補值留到第 3 題放在模型 pipeline 內做，避免資料洩漏。",
        "",
        "## 限制與後續",
        "",
        "- 可疑值無法回查原始紀錄，是否為輸入錯誤未驗證。",
        "- 臨床理由為本分析的判斷，未查文獻確認。",
        "- glucose 整體分布偏低，可能與年代、檢體種類或是否空腹有關（未驗證），"
        "因此 glucose <50 不一定是錯誤。",
        "- 第 1 題曾建議先保留 glucose <50 並標記；本題最後決定改為缺值，以本紀錄為準。",
        "- 清理後資料不加標記欄，避免建模時被當成特徵；標記見查核清單（規則編號 A8）。",
        "- 敏感度分析（保留 glucose <50 原值並比較結果）留到第 3 題，尚未執行。",
        "",
    ]
    (輸出夾 / "資料修改紀錄.md").write_bytes("\n".join(文).encode("utf-8"))

    print(f"資料列數 {len(清理後)}，欄數 {len(欄)}")
    for 編號, 說明, 筆數, 決定, _ in 各項筆數:
        print(f"{編號}｜{說明}｜{筆數} 筆｜{決定}")
    print(f"查核清單 {len(查核)} 筆；修改儲存格 {len(明細)} 格")
    print(f"完整列數：清理前 {前完整}，清理後 {後完整}")
    print(f"遺漏儲存格：清理前 {前格}，清理後 {後格}")
    print(f"至少一欄遺漏的列：清理前 {前列}，清理後 {後列}")
    print(f"glucose 遺漏：清理前 {前各欄['glucose']}，清理後 {後各欄['glucose']}")
    print(f"清理後 CSV SHA-256：{雜湊(清理檔)}")
    assert 雜湊(原始檔) == 原始雜湊, "原始資料 SHA-256 改變"
    print("原始資料 SHA-256 執行前後皆相符")


if __name__ == "__main__":
    main()
