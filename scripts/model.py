"""第 3 題：預測模型（autoresearch 只能修改本檔）。

介面：build_model() 回傳尚未訓練的 scikit-learn estimator（需支援
predict_proba 或 decision_function）。輸入為含 15 個特徵欄位的 DataFrame。
補值與任何需要從資料學習的前處理都必須放在 pipeline 內，
讓交叉驗證時只用訓練折學習。不可讀取任何資料檔。

目前版本：隨機森林。
"""

from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline

連續欄位 = ["age", "cigsPerDay", "totChol", "sysBP", "diaBP", "BMI",
        "heartRate", "glucose"]
類別欄位 = ["male", "education", "currentSmoker", "BPMeds", "prevalentStroke",
        "prevalentHyp", "diabetes"]


def build_model():
    前處理 = ColumnTransformer([
        ("連續", SimpleImputer(strategy="median"), 連續欄位),
        ("類別", SimpleImputer(strategy="most_frequent"), 類別欄位),
    ])
    return Pipeline([
        ("前處理", 前處理),
        ("模型", RandomForestClassifier(
            n_estimators=600, min_samples_leaf=30, max_features="sqrt",
            random_state=42, n_jobs=-1)),
    ])
