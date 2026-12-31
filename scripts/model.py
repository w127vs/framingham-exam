"""第 3 題：預測模型（autoresearch 只能修改本檔）。

介面：build_model() 回傳尚未訓練的 scikit-learn estimator（需支援
predict_proba 或 decision_function）。輸入為含 15 個特徵欄位的 DataFrame。
補值與任何需要從資料學習的前處理都必須放在 pipeline 內，
讓交叉驗證時只用訓練折學習。不可讀取任何資料檔。

目前版本：logistic regression 加衍生特徵。
"""

import numpy as np
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

連續欄位 = ["age", "cigsPerDay", "totChol", "sysBP", "diaBP", "BMI",
        "heartRate", "glucose"]
類別欄位 = ["male", "education", "currentSmoker", "BPMeds", "prevalentStroke",
        "prevalentHyp", "diabetes"]


def 衍生特徵(X):
    # 只做逐列運算，不從資料學習任何參數
    X = X.copy()
    X["pulsePressure"] = X["sysBP"] - X["diaBP"]
    X["age_male"] = X["age"] * X["male"]
    X["age_cigs"] = X["age"] * X["cigsPerDay"]
    for 欄 in ["totChol", "sysBP", "diaBP", "BMI", "glucose"]:
        X[欄] = np.log(X[欄])
    return X


def build_model():
    前處理 = ColumnTransformer([
        ("連續", Pipeline([
            ("補值", SimpleImputer(strategy="median")),
            ("標準化", StandardScaler()),
        ]), 連續欄位 + ["pulsePressure", "age_male", "age_cigs"]),
        # education 為 1–4 的有序類別，當數值使用
        ("類別", SimpleImputer(strategy="most_frequent"), 類別欄位),
    ])
    return Pipeline([
        ("衍生", FunctionTransformer(衍生特徵)),
        ("前處理", 前處理),
        ("模型", LogisticRegression(max_iter=5000)),
    ])
