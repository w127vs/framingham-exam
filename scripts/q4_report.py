# 第 4 題：產生最終互動網頁報告（只讀取資料與既有輸出，不訓練模型、不重新評估）
# 用法：python scripts/q4_report.py
import hashlib
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/w127vs/framingham-exam/blob/main/"
RAW = ROOT / "data" / "framingham.csv"
CLEAN = ROOT / "QC" / "framingham_clean_v1.csv"
LOOP = ROOT / "autoresearch" / "loop-261231-1015"
RESULT = ROOT / "reports" / "q3_test_結果.txt"
PRED = ROOT / "reports" / "q3_test_預測值.csv"
TEMPLATE = ROOT / "scripts" / "q4_template.html"
OUTPUTS = [ROOT / "index.html", ROOT / "reports" / "q4_最終報告_v1.html"]
RAW_SHA = "2c0e57dc0361b420becf1facec0a054af06c420eae0ae2faf0fdc8591fadb018"
OUTCOME = "TenYearCHD"

checks = []  # 與先前記錄的輸出比對結果


def check(name, actual, expected):
    """數字與既有輸出不一致就停止，不產生報告。"""
    if actual != expected:
        raise SystemExit(f"數字不一致｜{name}：計算值 {actual}，既有輸出 {expected}")
    checks.append(f"相符｜{name}｜{actual}")


def link(path, start_text, end_text=None):
    """依程式內容找出行號，回傳 GitHub 連結（顯示文字含檔名與行號）。"""
    lines = (ROOT / path).read_text(encoding="utf-8").splitlines()
    start = next(i for i, s in enumerate(lines) if s.strip().startswith(start_text))
    end = start
    if end_text:
        end = next(i for i in range(start, len(lines)) if lines[i].strip().startswith(end_text))
    a, b = start + 1, end + 1
    rng, anchor = (f"{a}", f"L{a}") if a == b else (f"{a}–{b}", f"L{a}-L{b}")
    plain = "?plain=1" if path.endswith(".html") else ""
    return {"text": f"{path} 第 {rng} 行", "url": f"{REPO}{path}{plain}#{anchor}"}


def own(tag):
    return link("scripts/q4_report.py", f"# <資料:{tag}>", f"# </資料:{tag}>")


def draw(tag):
    return link("scripts/q4_template.html", f"// <繪圖:{tag}>", f"// </繪圖:{tag}>")


# <資料:共用>
def load():
    if hashlib.sha256(RAW.read_bytes()).hexdigest() != RAW_SHA:
        raise SystemExit("原始資料 SHA-256 不符，停止執行")
    return pd.read_csv(RAW), pd.read_csv(CLEAN)
# </資料:共用>


# <資料:遺漏>
def missing_data(raw):
    miss = raw.isna().sum()
    miss = miss[miss > 0].sort_values(ascending=False)
    check("原始遺漏儲存格", int(miss.sum()), 645)
    check("至少一欄遺漏的列", int(raw.isna().any(axis=1).sum()), 582)
    check("glucose 遺漏", int(miss["glucose"]), 388)
    return [{"name": c, "n": int(v), "pct": v / len(raw) * 100} for c, v in miss.items()]
# </資料:遺漏>


# <資料:分布>
def distribution_data(raw, clean):
    """每欄每個數值在 CHD=0／1 的筆數（彙總資料，不含逐列紀錄）。"""
    out = {}
    for name, df in (("raw", raw), ("clean", clean)):
        out[name] = {}
        for col in df.columns:
            table = df.dropna(subset=[col]).groupby([col, OUTCOME]).size().unstack(fill_value=0)
            out[name][col] = [[float(v), int(r.get(0, 0)), int(r.get(1, 0))] for v, r in table.iterrows()]
    return out
# </資料:分布>


# <資料:清理>
def cleaning_data(raw, clean):
    diff = (raw != clean) & ~(raw.isna() & clean.isna())
    check("修改儲存格", int(diff.values.sum()), 13)
    check("修改欄位", [c for c in raw.columns if diff[c].any()], ["glucose"])
    rows = []
    for label, func in [
        ("資料列數", len),
        ("完整列數", lambda d: len(d.dropna())),
        ("至少一欄遺漏的列數", lambda d: int(d.isna().any(axis=1).sum())),
        ("遺漏儲存格", lambda d: int(d.isna().values.sum())),
        ("glucose 遺漏筆數", lambda d: int(d["glucose"].isna().sum())),
        ("glucose < 50 筆數", lambda d: int((d["glucose"] < 50).sum())),
    ]:
        rows.append([label, func(raw), func(clean)])
    table = {r[0]: r[1:] for r in rows}
    check("完整列數（清理前後）", table["完整列數"], [3658, 3646])
    check("遺漏儲存格（清理前後）", table["遺漏儲存格"], [645, 658])
    removed = raw.loc[diff["glucose"], "glucose"]
    low = raw["glucose"][raw["glucose"] < 100]
    hist = []
    for left in range(40, 100, 2):
        inside = lambda s: int(((s >= left) & (s < left + 2)).sum())
        hist.append({"left": left, "before": inside(low), "after": inside(clean["glucose"])})
    q = pd.read_csv(ROOT / "QC" / "查核清單.csv", encoding="utf-8-sig")
    decisions = []
    for code, group in q.groupby("規則編號", sort=False):
        main = group[~group["決定"].str.startswith("依")]
        first = main.iloc[0]
        decisions.append([code, first["可疑情況"], int(len(group)), first["決定"], first["理由"]])
    return {"rows": rows, "hist": hist, "decisions": decisions,
            "removedMin": float(removed.min()), "removedMax": float(removed.max()),
            "median": float(raw["glucose"].median())}
# </資料:清理>


# <資料:各輪>
def loop_data():
    tsv = pd.read_csv(LOOP / "loop-results.tsv", sep="\t", comment="#")
    text = (LOOP / "verify-output.txt").read_text(encoding="utf-8")
    blocks = re.split(r"^== iteration \d+.*$", text, flags=re.M)[1:]
    check("迭代紀錄段數", len(blocks), len(tsv))
    rounds = []
    for (_, row), block in zip(tsv.iterrows(), blocks):
        folds = [float(x) for x in re.search(r"各折 AUC：(.+)", block).group(1).split(",")]
        mean = float(re.search(r"CV AUC 平均：([\d.]+)", block).group(1))
        sd = float(re.search(r"CV AUC 標準差：([\d.]+)", block).group(1))
        check(f"迭代 {row['iteration']} CV AUC", mean, round(float(row["metric"]), 6))
        rounds.append({"i": int(row["iteration"]), "desc": row["description"], "status": row["status"],
                       "mean": mean, "sd": sd, "folds": folds})
    rounds[0]["desc"] = "基準：logistic regression"
    for r in rounds:
        r["delta"] = r["mean"] - rounds[0]["mean"]
    return rounds
# </資料:各輪>


# <資料:測試>
def test_data():
    text = RESULT.read_text(encoding="utf-8")
    pred = pd.read_csv(PRED)
    y, p = pred["y"].to_numpy(), pred["預測機率"].to_numpy()
    m = re.search(r"test AUC：([\d.]+)（95% CI ([\d.]+)–([\d.]+)）", text)
    auc, low, high = map(float, m.groups())
    check("test AUC（由預測值重算）", round(float(roc_auc_score(y, p)), 6), auc)
    blocks = re.findall(
        r"閾值 (.+?)＝([\d.]+)\n\s+敏感度 ([\d.]+)（95% CI ([\d.]+)–([\d.]+)）\n"
        r"\s+特異度 ([\d.]+)（95% CI ([\d.]+)–([\d.]+)）\n\s+TP=(\d+) FN=(\d+) TN=(\d+) FP=(\d+)", text)
    thresholds = []
    for name, t, se, sel, seh, sp, spl, sph, tp, fn, tn, fp in blocks:
        t = float(t)
        pos = p >= t
        counts = [int((pos & (y == 1)).sum()), int((~pos & (y == 1)).sum()),
                  int((~pos & (y == 0)).sum()), int((pos & (y == 0)).sum())]
        check(f"閾值 {t} 的 TP/FN/TN/FP", counts, [int(tp), int(fn), int(tn), int(fp)])
        thresholds.append({"name": name, "t": t, "sens": float(se), "sensCI": [float(sel), float(seh)],
                           "spec": float(sp), "specCI": [float(spl), float(sph)], "counts": counts})
    check("閾值組數", len(thresholds), 2)
    return {"auc": auc, "ci": [low, high], "n": len(y), "events": int(y.sum()),
            "points": [[float(b), int(a)] for a, b in zip(y, p)], "thresholds": thresholds}
# </資料:測試>


# <資料:切分>
def split_data():
    out = []
    for name, path in [("訓練資料", "QC/q3_train.csv"), ("test set", "QC/q3_test.csv")]:
        y = pd.read_csv(ROOT / path)[OUTCOME]
        out.append([name, len(y), int(y.sum()), float(y.mean() * 100)])
    check("訓練資料筆數與事件數", out[0][1:3], [3392, 515])
    check("test set 筆數與事件數", out[1][1:3], [848, 129])
    return out
# </資料:切分>


def main():
    raw, clean = load()
    miss = missing_data(raw)
    cleaning = cleaning_data(raw, clean)
    rounds = loop_data()
    test = test_data()
    split = split_data()
    base = rounds[0]
    others = rounds[1:]
    check("超過基準的輪數", sum(r["delta"] > 0 for r in others), 0)
    within = [str(r["i"]) for r in others if abs(r["delta"]) < base["sd"]]
    beyond = [str(r["i"]) for r in others if abs(r["delta"]) >= base["sd"]]
    main_t, half_t = test["thresholds"]
    rows = {r[0]: r[1:] for r in cleaning["rows"]}
    events = int(raw[OUTCOME].sum())
    med = raw.groupby(OUTCOME)[["age", "sysBP", "glucose"]].median()
    med_text = "、".join(f"{c} {med.loc[1, c]:g} 對 {med.loc[0, c]:g}" for c in med.columns)

    q2_rule = link("scripts/q2_clean.py", '("A8", "glucose"', '"限制：glucose')
    figures = {
        "F1": {
            "title": "圖 1　原始資料各欄遺漏筆數",
            "sources": [["數據彙整", own("遺漏")], ["繪圖", draw("F1")]],
            "how": "每一橫條是一個欄位，長度是遺漏筆數；右側數字是筆數與占全部列數的百分比。沒有列出的欄位沒有遺漏。滑鼠移到橫條上可看明細。",
            "conclusion": f"glucose 遺漏最多（{miss[0]['n']} 筆，{miss[0]['pct']:.2f}%），其次是 {miss[1]['name']}（{miss[1]['n']} 筆）。遺漏在本題不補值，留到模型 pipeline 內處理。",
        },
        "F2": {
            "title": "圖 2　各欄分布（依十年 CHD 分組，可互動）",
            "sources": [["數據彙整", own("分布")], ["繪圖", draw("F2")]],
            "how": "選擇欄位、分箱數、清理前或後。藍色是未發生 CHD，橘色是發生 CHD。預設縱軸是「組內百分比」，讓人數差很多的兩組可以比較形狀；也可改看筆數。滑鼠移到長條上看區間與人數。",
            "conclusion": f"結果變項不平衡：{len(raw)} 人中 {events} 人（{events / len(raw) * 100:.2f}%）發生 CHD。清理前資料的中位數（發生 CHD 對未發生）：{med_text}。這是單一變項的描述，不代表調整其他變項後的關聯。",
        },
        "F3": {
            "title": "圖 3　glucose 低值區清理前後比較",
            "sources": [["清理規則", q2_rule], ["數據彙整", own("清理")], ["繪圖", draw("F3")]],
            "how": "橫軸是 glucose（40–100 mg/dL，每 2 一格）。每格並排兩條：藍色清理前、青綠色清理後。虛線是 50。兩色高度不同的地方就是被改動的資料。",
            "conclusion": f"只有低於 50 的值消失（{rows['glucose < 50 筆數'][0]} 筆，原值 {cleaning['removedMin']:.0f}–{cleaning['removedMax']:.0f}），其他格子完全相同。glucose 整體偏低（中位數 {cleaning['median']:.0f}），因此低於 50 不一定是錯誤；這是清理決定的限制。",
        },
        "F4": {
            "title": "圖 4　autoresearch 各輪的 5-fold CV AUC",
            "sources": [["評估程式", link("scripts/evaluate.py", "切分 = StratifiedKFold", "error_score=")],
                        ["數據彙整", own("各輪")], ["繪圖", draw("F4")]],
            "how": "每一列是一個版本。大圓點是 5 折平均，小圓點是各折的 AUC。灰色帶是基準平均 ± 1 個標準差；虛線是基準平均。橫軸沒有從 0 開始，是為了看清差異。",
            "conclusion": f"{len(others)} 輪都沒有超過基準（{base['mean']:.6f}）。迭代 {'、'.join(within)} 的差距小於一個標準差（{base['sd']:.4f}），難以區分；迭代 {'、'.join(beyond)} 超過一個標準差且較差，可能是過度擬合（未驗證）。因此保留基準 logistic regression。",
        },
        "F5": {
            "title": "圖 5　test set 的 ROC 曲線與閾值（可互動）",
            "sources": [["評估程式", link("scripts/q3_test_eval.py", "def 評估(訓練, 測試):", "p = 模型.predict_proba")],
                        ["數據彙整", own("測試")], ["繪圖", draw("F5")]],
            "how": "曲線越靠左上角，區分能力越好；虛線對角線等於亂猜。拖動滑桿改變判定閾值，圓點、混淆矩陣、敏感度與特異度會同步更新。滑桿只用來理解取捨，不能依 test set 的結果挑閾值。",
            "conclusion": f"test AUC {test['auc']:.3f}（95% CI {test['ci'][0]:.3f}–{test['ci'][1]:.3f}），區分能力中等。事先決定的閾值 {main_t['t']:.3f} 下，敏感度 {main_t['sens']:.3f}、特異度 {main_t['spec']:.3f}；若用 0.5，{test['events']} 個個案只抓到 {half_t['counts'][0]} 個。",
        },
        "F6": {
            "title": "圖 6　CV AUC 與 test AUC",
            "sources": [["test 信賴區間", link("scripts/q3_test_eval.py", "亂數 = np.random.default_rng", "低, 高 = np.percentile")],
                        ["數據彙整", own("測試")], ["繪圖", draw("F6")]],
            "how": "圓點是估計值。上列的橫線是 CV 各折平均 ± 1 個標準差；下列的橫線是 test set 的 95% bootstrap 信賴區間。兩種橫線的意義不同，寬度不能直接比較。",
            "conclusion": f"test AUC 比 CV AUC 低 {base['mean'] - test['auc']:.3f}。CV 平均落在 test 的 95% CI 內；差距原因未驗證。",
        },
    }
    check("CV 平均落在 test 95% CI 內", test["ci"][0] <= base["mean"] <= test["ci"][1], True)

    data = {
        "figures": figures, "n": len(raw), "events": events, "missing": miss,
        "dist": distribution_data(raw, clean), "cleaning": cleaning, "rounds": rounds,
        "test": test, "split": split,
        "links": {
            "清理程式": link("scripts/q2_clean.py", "def main():", 'print("原始資料 SHA-256'),
            "切分程式": link("scripts/q3_split.py", "訓練索引, 測試索引 = train_test_split(", "list(range"),
            "模型": link("scripts/model.py", "def build_model():", '("模型", LogisticRegression'),
        },
    }
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = TEMPLATE.read_text(encoding="utf-8").replace("/*__DATA__*/null", payload)
    for path in OUTPUTS:
        path.write_bytes(html.encode("utf-8"))
    print("\n".join(checks))
    print(f"比對項目 {len(checks)} 項，全部相符")
    for key, fig in figures.items():
        print(f"{key}｜" + "；".join(f"{a}：{b['text']}" for a, b in fig["sources"]))
    print(f"報告已寫入：{', '.join(p.relative_to(ROOT).as_posix() for p in OUTPUTS)}（{len(html.encode('utf-8'))} bytes）")


if __name__ == "__main__":
    main()
