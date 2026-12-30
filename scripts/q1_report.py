# 第 1 題：產生互動式 HTML 描述性統計報告（只讀取原始資料，不修改）
import hashlib
import json
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "framingham.csv"
OUT_DIR = ROOT / "reports"
EXPECTED_SHA = "2c0e57dc0361b420becf1facec0a054af06c420eae0ae2faf0fdc8591fadb018"
DEFINITION_URL = "https://pengdsci.github.io/datasets/FraminghamHeartStudy/FraminghamHeartStudy-description.pdf"

# 欄位說明（依欄位定義檔翻譯）
LABELS = {
    "male": "性別（欄名 male；推定 1＝男，定義檔未明寫編碼）",
    "age": "檢查時年齡（歲）",
    "education": "教育程度（1 高中肄業、2 高中/GED、3 大學肄業/職校、4 大學）",
    "currentSmoker": "檢查時是否吸菸",
    "cigsPerDay": "每日吸菸支數",
    "BPMeds": "檢查時是否使用降血壓藥",
    "prevalentStroke": "是否已有中風（0＝無）",
    "prevalentHyp": "是否已有高血壓",
    "diabetes": "是否糖尿病",
    "totChol": "總膽固醇（mg/dL）",
    "sysBP": "收縮壓（mmHg）",
    "diaBP": "舒張壓（mmHg）",
    "BMI": "身體質量指數（kg/m²）",
    "heartRate": "心率（次/分）",
    "glucose": "血糖（mg/dL）",
    "TenYearCHD": "十年冠心病風險（反應變數）",
}

# 合理範圍：本分析自行設定的查核門檻，不是定義檔內容；可在報告中調整
RANGES = {
    "age": (18, 100),
    "cigsPerDay": (0, 60),
    "totChol": (100, 450),
    "sysBP": (80, 250),
    "diaBP": (40, 130),
    "BMI": (15, 50),
    "heartRate": (40, 130),
    "glucose": (50, 300),
}


def main():
    sha_before = hashlib.sha256(RAW.read_bytes()).hexdigest()
    if sha_before != EXPECTED_SHA:
        raise SystemExit(f"原始資料 SHA-256 不符，停止執行：{sha_before}")

    text = pd.read_csv(RAW, dtype=str, keep_default_na=False)
    df = text.apply(pd.to_numeric, errors="coerce")
    n = len(df)

    # 遺漏值的表示方式
    tokens = {}
    for col in text:
        for value, count in text[col][df[col].isna()].value_counts().items():
            tokens[value] = tokens.get(value, 0) + int(count)
    negatives = int((df < 0).sum().sum())

    summary = []
    for col in df:
        s = df[col]
        g0, g1 = s[df.TenYearCHD == 0], s[df.TenYearCHD == 1]
        summary.append({
            "col": col, "label": LABELS[col], "n": int(s.count()),
            "miss": int(s.isna().sum()), "missPct": float(s.isna().mean() * 100),
            "mean": float(s.mean()), "sd": float(s.std()), "min": float(s.min()),
            "q1": float(s.quantile(0.25)), "med": float(s.median()),
            "q3": float(s.quantile(0.75)), "max": float(s.max()),
            "mean0": float(g0.mean()), "mean1": float(g1.mean()),
            "miss0": int(g0.isna().sum()), "miss1": int(g1.isna().sum()),
        })

    out_of_range = {c: int(((df[c] < lo) | (df[c] > hi)).sum()) for c, (lo, hi) in RANGES.items()}

    d = df
    high_bp = (d.sysBP >= 140) | (d.diaBP >= 90)
    checks = [
        ("currentSmoker＝1 但 cigsPerDay＝0", (d.currentSmoker == 1) & (d.cigsPerDay == 0), "邏輯矛盾"),
        ("currentSmoker＝0 但 cigsPerDay＞0", (d.currentSmoker == 0) & (d.cigsPerDay > 0), "邏輯矛盾"),
        ("currentSmoker＝1 但 cigsPerDay 遺漏", (d.currentSmoker == 1) & d.cigsPerDay.isna(), "遺漏（吸菸者支數不明）"),
        ("sysBP ≤ diaBP", d.sysBP <= d.diaBP, "邏輯矛盾"),
        ("BPMeds＝1 但 prevalentHyp＝0", (d.BPMeds == 1) & (d.prevalentHyp == 0), "與定義矛盾（接受治療即屬高血壓）"),
        ("prevalentHyp＝0 但 sysBP≥140 或 diaBP≥90", (d.prevalentHyp == 0) & high_bp, "需查核（140/90 為本分析假設的門檻）"),
        ("prevalentHyp＝1、BPMeds＝0 且血壓＜140/90", (d.prevalentHyp == 1) & (d.BPMeds == 0) & ~high_bp, "需查核（定義檔未完整列出判定條件）"),
        ("diabetes＝0 但 glucose≥126", (d.diabetes == 0) & (d.glucose >= 126), "需查核（126 為本分析假設的門檻；是否空腹不明）"),
        ("diabetes＝1 但 glucose＜126", (d.diabetes == 1) & (d.glucose < 126), "需查核（可能是治療後血糖受控）"),
    ]
    contradictions = [
        {"name": name, "count": int(mask.sum()), "kind": kind,
         "rows": [int(i) + 1 for i in d.index[mask]]}
        for name, mask, kind in checks
    ]

    now = datetime.now().astimezone()
    meta = {
        "sha": sha_before, "bytes": RAW.stat().st_size, "rows": n, "cols": df.shape[1],
        "generated": now.strftime("%Y-%m-%d %H:%M:%S %z"),
        "anyMissRows": int(df.isna().any(axis=1).sum()),
        "missCells": int(df.isna().sum().sum()),
        "duplicates": int(text.duplicated().sum()),
        "tokens": tokens, "negatives": negatives,
        "chd0": int((df.TenYearCHD == 0).sum()), "chd1": int((df.TenYearCHD == 1).sum()),
        "definition": DEFINITION_URL,
    }

    # 版本號遞增，不覆寫舊版報告
    OUT_DIR.mkdir(exist_ok=True)
    version = 1
    while (OUT_DIR / f"q1_描述性統計_v{version}.html").exists():
        version += 1
    meta["version"] = f"v{version}"

    payload = {
        "meta": meta, "summary": summary, "ranges": RANGES, "contradictions": contradictions,
        "data": {c: [None if pd.isna(v) else float(v) for v in df[c]] for c in df},
    }
    template = (Path(__file__).parent / "q1_template.html").read_text(encoding="utf-8")
    out = OUT_DIR / f"q1_描述性統計_v{version}.html"
    out.write_text(template.replace("__PAYLOAD__", json.dumps(payload, ensure_ascii=False)), encoding="utf-8")

    if hashlib.sha256(RAW.read_bytes()).hexdigest() != EXPECTED_SHA:
        raise SystemExit("警告：原始資料在執行過程中被變更")

    print(f"資料列數 {n}，欄數 {df.shape[1]}；完全重複列 {meta['duplicates']}")
    print(f"遺漏儲存格 {meta['missCells']}；至少一欄遺漏的列 {meta['anyMissRows']}")
    print(f"遺漏值表示方式：{tokens}；負值個數 {negatives}")
    print("各欄遺漏筆數：", {r["col"]: r["miss"] for r in summary if r["miss"]})
    print("超出合理範圍筆數：", out_of_range)
    for c in contradictions:
        print(f"矛盾檢查｜{c['name']}：{c['count']}")
    print(f"TenYearCHD＝0：{meta['chd0']}；＝1：{meta['chd1']}")
    print(f"報告已寫入 {out.relative_to(ROOT).as_posix()}（產生時間 {meta['generated']}）")
    print("原始資料 SHA-256 執行前後皆相符")


if __name__ == "__main__":
    main()
