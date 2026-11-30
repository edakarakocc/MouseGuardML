"""Read-only access to the feature exports."""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
SPLITS = ("Train", "Test")
CLASSES = {
    "human": ("Human", "#168360"),
    "moderate_bot": ("Moderate Bot", "#bc6318"),
    "advanced_bot": ("Advanced Bot", "#ce4559"),
}
FEATURES = {
    "movement_count": ("Hareket sayısı", "Kaydedilen hareket noktalarının toplamı."),
    "total_time": ("Toplam süre", "İlk ve son hareket arasındaki kaynak zaman farkı."),
    "total_distance": (
        "Toplam mesafe",
        "Ardışık noktalar arasındaki Öklid mesafelerinin toplamı.",
    ),
    "max_speed": (
        "En yüksek hız",
        "Pozitif zaman farkı olan segmentlerde en yüksek hız.",
    ),
    "min_speed": (
        "En düşük hız",
        "Pozitif zaman farkı olan segmentlerde en düşük hız.",
    ),
    "avg_speed": ("Ortalama hız", "Geçerli segment hızlarının aritmetik ortalaması."),
    "straightness": (
        "Doğrusallık",
        "İlk ve son noktanın uzaklığının toplam yola oranı.",
    ),
    "speed_std": (
        "Hız standart sapması",
        "Geçerli segment hızlarının örnek standart sapması.",
    ),
    "left_click_counts": ("Sol tıklama", "Oturumdaki sol tuş tıklama sayısı."),
    "right_click_counts": ("Sağ tıklama", "Oturumdaki sağ tuş tıklama sayısı."),
}


def read_features(root=ROOT):
    frames = []
    for split in SPLITS:
        frame = pd.read_csv(root / "prepared_data" / f"{split.lower()}.csv")
        if tuple(frame.columns) != ("label", *FEATURES):
            raise ValueError(f"{split} CSV başlığı beklenen 11 sütunla eşleşmiyor.")
        if not frame["label"].isin(CLASSES).all():
            raise ValueError(f"{split} CSV dosyasında tanınmayan etiket var.")
        frame.insert(0, "row", range(1, len(frame) + 1))
        frame.insert(0, "split", split)
        frames.append(frame)
    return pd.concat(frames, ignore_index=True)


def class_title(label):
    return CLASSES[label][0]


def search_features(frame, query):
    tokens = query.casefold().split()
    if not tokens:
        return frame
    fields = frame[["split", "row", "label", "session", *FEATURES]].astype(str)
    fields["label"] += " " + frame["label"].map(class_title)
    texts = fields.agg(" ".join, axis=1).str.casefold()
    return frame.loc[texts.map(lambda text: all(token in text for token in tokens))]
