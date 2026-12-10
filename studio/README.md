# MouseGuard ML Studio v0.1.0

Studio, Faz 1 özellik tablolarını okur ve orijinal fare kayıtlarını tarayıcıda oynatır. Eda’nın akademik notebook’ları ayrı kalır. Studio bu notebook’ları yürütmez, model eğitmez ve canlı sınıf tahmini üretmez.

## Yerel çalıştırma

Proje kökünde Python 3.12 ile çalıştırın.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r studio\requirements.txt
.\.venv\Scripts\python.exe -m streamlit run studio/app.py --server.address 127.0.0.1
```

Varsayılan adres [127.0.0.1:8501](http://127.0.0.1:8501). Studio `prepared_data/` altındaki CSV’leri salt okunur açar.

## Faz 1 kaynağı

[M4D veri seti sayfasından](https://m4d.iti.gr/web-bot-detection-dataset/) resmî arşivi edinip lisansı inceleyin. Studio için `phase1/annotations/` ve `phase1/data/mouse_movements/` yeterlidir. Bu iki dizini mevcut `web_bot_detection_dataset/` Git dışlama kuralı altında, `phase1/` yapısını koruyarak açın. Dilerseniz `MOUSEGUARD_DATA_DIR` değişkenini `phase1` dizinini içeren ayrı bir yerel dizine ayarlayın. Ham arşiv, ham kayıtlar ve oturum kimliği listeleri Studio dalına eklenmemelidir.

Eşleştirme aşamasında ileri düzey grup önce okunur ve her ayrımda anotasyonların ilk kimlik sırası korunur. CSV sırası, sınıfı, hareket sayısı, ilk-son zaman farkı ve sol/sağ tıklama sayısı birlikte denetlenir. Ayrım içindeki ham kanıt benzersiz olmalıdır. Eşleşmeyen satırların kimliği gizlenir. Veri yoksa CSV grafikleri, canlı kayıt ve sentetik senaryolar çalışır.

Faz 1 kaynağı zaman damgası birimini belirtmez. Görsel oynatıcı 1× hızda saniyede 1.000 kaynak birimi kullanır. Pozitif aralıklar ve nokta sırası korunur. Geri giden fark görsel saatte beklemesiz geçiş olarak gösterilir. Arşiv tıklamalarının ayrı zamanı ve koordinatı olmadığından işaretler bir önceki doğrulanabilen hareket noktasına bağlanır. Hız değerleri sadece görsel analiz içindir.

## Community Cloud

Giriş dosyası `studio/app.py`, bağımlılıklar `studio/requirements.txt`, Python 3.12. Uygulama repo kökünden çalışır ve Canvas bileşeni derleme adımı gerektirmez. Ham veri olmadan yayınlanan ortamda dosya tabanlı ham oturum oynatma kapalı kalır. Kamuya açık dağıtım bu çalışma kapsamında başlatılmadı. [Community Cloud dosya yerleşimi](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/file-organization)

## Model Analytics sözleşmesi

`MOUSEGUARD_MODEL_REPORT` isteğe bağlı yerel JSON yolu. Şema 1, `model`, `version`, `split` ve ölçülmüş `metrics` alanlarını bekler. Desteklenen metrikler `accuracy`, `macro_f1` ve `roc_auc`. İsteğe bağlı `confusion` alanı, sütun ve satır sırasını tanımlayan `labels` listesi ve negatif olmayan tam sayılardan oluşan 3×3 `counts` tablosu içerir. `MOUSEGUARD_MODEL_ARTIFACT` ayarlanırsa Studio yalnızca dosyanın adını, boyutunu ve SHA-256 özetini gösterir. Artefakt çalıştırılmaz.

## Kontroller

```powershell
$env:PYTHONPATH='studio'
.\.venv\Scripts\python.exe -B -m unittest discover -s studio/tests
node --test studio/tests/geometry.test.mjs
```

Tarayıcı kontrolü için yerel uygulamayı başlatın, doğrulanmış Faz 1 kaynağını bağlayın ve QA ortamına Playwright kurun. `python -B studio/tests/browser_check.py` Chrome ile sayfaları ve etkileşimleri sınar. Ekran görüntüleri ve cihaz-özel performans çıktısı varsayılan olarak Git dışında kalan `.venv/studio-qa/` dizinine yazılır.
