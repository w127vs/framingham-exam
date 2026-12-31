"""第 3 題：預測模型（autoresearch 只能修改本檔）。

介面：build_model() 回傳尚未訓練的 scikit-learn estimator（需支援
predict_proba 或 decision_function）。輸入為含 15 個特徵欄位的 DataFrame。
補值與任何需要從資料學習的前處理都必須放在 pipeline 內，
讓交叉驗證時只用訓練折學習。不可讀取任何資料檔。

目前版本：logistic regression，連續欄位經 spline 轉換。
"""

from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import SplineTransformer, StandardScaler

連續欄位 = ["age", "cigsPerDay", "totChol", "sysBP", "diaBP", "BMI",
        "heartRate", "glucose"]
類別欄位 = ["male", "education", "currentSmoker", "BPMeds", "prevalentStroke",
        "prevalentHyp", "diabetes"]


def build_model():
    前處理 = ColumnTransformer([
        ("連續", Pipeline([
            ("補值", SimpleImputer(strategy="median")),
            ("樣條", SplineTransformer(n_knots=4, degree=3, knots="quantile",
                                     include_bias=False)),
            ("標準化", StandardScaler()),
        ]), 連續欄位),
        # education 為 1–4 的有序類別，基準模型當數值使用
        ("類別", SimpleImputer(strategy="most_frequent"), 類別欄位),
    ])
    return Pipeline([
        ("前處理", 前處理),
        ("模型", LogisticRegression(max_iter=5000)),
    ])
