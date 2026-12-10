# MouseGuardML

Web bot detection experiments using mouse movement features and machine learning.

## MouseGuard ML Studio

Studio runs from `studio/app.py` with Python 3.12 and `studio/requirements.txt`. The Human demo uses the trained model in the repository. Bot playback and Trajectory Analysis can use the verified 315-record package bundled in the repository under CC BY-NC-SA 2.0. The default setup needs no Streamlit Secrets. [Eda için Streamlit yayın rehberi](studio/README.md#eda-için-streamlit-community-cloud-yayını) · [Veri atfı](studio/trajectory_data/DATA_ATTRIBUTION.md) · [Veri lisansı](studio/trajectory_data/LICENSE.md)

## Project files

- `01_data_exploration.ipynb` explores the data and extracts per-session movement features.
- `02_split_selection.ipynb` compares the prepared eight-feature dataset variants.
- `03_model_training.ipynb` tunes and evaluates the Gradient Boosting classifier.
- `04_model_api.ipynb` contains notebook-based API experiments.
- `api.py` serves predictions with FastAPI.
- `outputs/` contains the trained model and evaluation plots.

The trained model is `outputs/gradient_boosting_model.pkl`, a Gradient Boosting classifier trained with the `v5_window_15s` eight-feature dataset. The original Web Bot Detection Dataset is not included. It contains human mouse-movement records and session identifiers, and its redistribution terms have not been verified. Obtain the dataset from its original source, review its terms, and place it in `web_bot_detection_dataset/` with the directory structure expected by the first notebook.

## Requirements

Python 3 with pandas, matplotlib, seaborn, scikit-learn, joblib, FastAPI, and Uvicorn.

## Run the API

From the project root, install the API dependencies and start the development server:

```bash
python -m pip install fastapi uvicorn joblib pandas scikit-learn
uvicorn api:app --reload
```

The API loads `outputs/gradient_boosting_model.pkl` when `api.py` is imported. Interactive documentation is available at `http://127.0.0.1:8000/docs`.

- `GET /` reports the API status.
- `GET /model-info` returns the model name, expected feature names, and classes.
- `POST /predict` accepts the eight model features and returns the predicted class and class probabilities.

Example request:

```bash
curl -X POST http://127.0.0.1:8000/predict \
  -H "Content-Type: application/json" \
  -d '{
    "movement_count": 120,
    "total_time": 15.0,
    "total_distance": 820.5,
    "max_speed": 180.0,
    "min_speed": 0.0,
    "avg_speed": 54.7,
    "straightness": 0.62,
    "speed_std": 23.4
  }'
```
