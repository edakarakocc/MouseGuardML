
from pathlib import Path

import joblib
import pandas as pd

from fastapi import FastAPI
from pydantic import BaseModel, Field


# --------------------------------------------------
# 1. MODEL YÜKLEME
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "outputs" / "gradient_boosting_model.pkl"

model = joblib.load(MODEL_PATH)


# --------------------------------------------------
# 2. FASTAPI UYGULAMASI
# --------------------------------------------------

app = FastAPI(
    title="MouseGuardML API",
    description="Mouse movement behavior based bot detection API",
    version="1.0.0"
)


# --------------------------------------------------
# 3. GİRDİ VERİ MODELİ
# --------------------------------------------------

class MouseFeatures(BaseModel):
    movement_count: int = Field(ge=0)
    total_time: float = Field(gt=0)
    total_distance: float = Field(ge=0)
    max_speed: float = Field(ge=0)
    min_speed: float = Field(ge=0)
    avg_speed: float = Field(ge=0)
    straightness: float = Field(ge=0, le=1)
    speed_std: float = Field(ge=0)


# --------------------------------------------------
# 4. ANA SAYFA
# --------------------------------------------------

@app.get("/")
def home():
    return {
        "message": "Welcome to MouseGuardML API",
        "status": "running",
        "model": "Gradient Boosting"
    }


# --------------------------------------------------
# 5. MODEL BİLGİSİ
# --------------------------------------------------

@app.get("/model-info")
def model_info():
    return {
        "model_name": "Gradient Boosting",
        "features": list(model.feature_names_in_),
        "classes": model.classes_.tolist()
    }


# --------------------------------------------------
# 6. TAHMİN ENDPOINT'İ
# --------------------------------------------------

@app.post("/predict")
def predict(features: MouseFeatures):

    # Gelen verileri DataFrame'e dönüştür
    input_data = pd.DataFrame(
        [features.model_dump()]
    )

    # Modelin beklediği özellik sırasını koru
    input_data = input_data[list(model.feature_names_in_)]

    # Tahmin
    prediction = model.predict(input_data)[0]

    # Sınıf olasılıkları
    probabilities = model.predict_proba(input_data)[0]

    probability_dict = {
        label: float(probability)
        for label, probability in zip(model.classes_, probabilities)
    }

    return {
        "prediction": str(prediction),
        "probabilities": probability_dict
    }
