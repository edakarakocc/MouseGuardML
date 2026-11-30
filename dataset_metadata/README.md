# MouseGuard ML deney verileri

Bu rehber iki fazdan oluşturulan yerel deneyler içindir. Eda'nın akademik kodu kökteki notebook'larda bulunur. `dataset_tools/` içindeki yapay zekâ destekli yardımcılar dosya biçimlerini dönüştürür, oturumları ayırır ve örneklerin kaynağını doğrular.

## Nereden başlamalı?

Eda'nın kullanacağı 21 CSV [datasets/ml_ready_8features](../datasets/ml_ready_8features/) altındadır. Her deney klasöründe `train.csv`, `validation.csv` ve `test.csv` bulunur. İlk sekiz sütun sırasıyla `movement_count`, `total_time`, `total_distance`, `max_speed`, `min_speed`, `avg_speed`, `straightness` ve `speed_std` değerleridir. Dokuzuncu sütun hedef sınıf `label` değeridir. Aşağıdaki yörünge örneği için gereken `metadata.json` ve segment manifestleri yerel hazırlama adımlarında üretilir.

| Deney klasörü | Örnek birimi | Train | Validation | Test |
|---|---|---:|---:|---:|
| v1_full_session | Tam oturum | 185 | 42 | 38 |
| v2_window_2s | 2 saniye | 16.619 | 3.417 | 3.615 |
| v3_window_5s | 5 saniye | 8.223 | 1.729 | 1.790 |
| v4_window_10s | 10 saniye | 4.710 | 997 | 1.039 |
| v5_window_15s | 15 saniye | 3.307 | 694 | 738 |
| v6_window_30s | 30 saniye | 1.802 | 374 | 409 |
| v7_click_based | Sol tıklamadan önceki hareketler, yalnız Phase 2 | 1.620 | 287 | 291 |

Kaynak segment manifestleri `datasets/<deney>/<ayrım>_segments.csv`, olaylar `datasets/events/` altındadır. Önceki on özellikli tıklama tabloları `datasets/v7_click_based/` içinde ayrı durur. Yeni özellik CSV'sinin i numaralı veri satırı, segment manifestinin i numaralı veri satırına aittir. İki dosyanın SHA-256 değerleri her yeni deneyin metadata dosyasında bulunur.

Proje kökünden bir ayrımı okuma, ortak Phase 2 oturumlarını seçme ve özgün yörüngeyi bulma örneği aşağıdadır.

```python
from pathlib import Path
import json
import pandas as pd

data = Path("datasets")
deney = data / "ml_ready_8features" / "v3_window_5s"
ayrim = "train"
bilgi = json.loads((deney / "metadata.json").read_text(encoding="utf-8"))["splits"][ayrim]
ozellikler = pd.read_csv(deney / f"{ayrim}.csv")
X = ozellikler.drop(columns="label")
y = ozellikler["label"]
segmentler = pd.read_csv(bilgi["segment_manifest"])
ortak = segmentler["session_id"].isin(bilgi["common_phase2_session_ids"])
ortak_ozellikler = ozellikler.loc[ortak]
ornek = segmentler.iloc[0]
olaylar = pd.read_csv(data / ornek.events_file, dtype={"timestamp_ms": "Int64", "timestamp_raw": "string"})
dilim = olaylar.iloc[ornek.first_row:ornek.stop_row]
hareketler = dilim.loc[dilim.event_type == "move", ["x", "y", "timestamp_ms"]]
```

`first_row` sıfır tabanlı, `stop_row` dışlayıcıdır. Tam oturum bütün olayları içerir. Sabit pencereler bilinen saatlerde `[start_ms, end_ms)` aralığını kullanır. İlk ve son saatli olay pencerenin zaman desteğini belirler. İlk fazdaki saatsiz olaylar için özgün sıra korunur. Sınırın hangi tarafında kaldığı kanıtlanamayan tıklamaları incelemek için tam oturum dosyasına gidin. `click_counts_reliable=0` sayımın belirsiz olduğunu belirtir. Tıklama deneyinde yalnız hareket satırlarını alın. `trigger_row` tetikleyici sol tıklamanın oturum içindeki satırıdır. Tetikleyici örneğe dahil edilmez. Bir önceki düğme tıklamasının satırı alt sınırdır. Tetikleyiciyle aynı milisaniyedeki hareketler dışarıda kalır.

## Kaynak ve kapsam

Arşivin `README.docx` belgesi iki fazın kayıt düzenini açıklar. Phase 1'de 211 dosya vardır. 200 hareket JSON'u ve 200 anotasyon satırı 150 ayrı oturuma karşılık gelir. İki klasördeki 50 insan kaydı bayt düzeyinde aynıdır. Phase 2'de 53 dosya vardır. Üç satır tabanlı JSON dosyasındaki 299 PHP kimliğinin 128'i resmi anotasyonlara bağlanır. Anotasyonlardaki 224 satır 140 ayrı alt oturum verir. Birden fazla anotasyon kümesinde tekrar geçen aynı etiketi bir kez kullanıyoruz. Dosya ve etiket satırı `session_manifest.csv` içinde saklanır.

| Faz | Kabul edilen human | moderate_bot | advanced_bot | Dışlama |
|---|---:|---:|---:|---|
| Phase 1 | 49 | 50 | 50 | 1 insan oturumunda geriye giden saat |
| Phase 2 | 32 | 28 | 56 | 18 geriye giden saat, 3 doğrulanamayan tıklama saati, 3 günlük sınırı uyuşmazlığı. Bu 24 oturum insana ait. Ayrıca 171 ham PHP kimliği için resmi anotasyon yok. |

Benzersiz PHP kimliği ve hareket koordinatları ile başlangıca göre bağıl saatlerin SHA-256 imzası fazlar arasında karşılaştırıldı. Ham kayıtlar arasında fazlar arası birebir yörünge eşleşmesi bulunmadı. Kısmen örtüşen veya benzer davranışlar için bu kontrol kimlik kanıtı sağlamaz.

Hareketler arşivdeki x ve y koordinatlarıyla korunur. Phase 1 ham hareket aralıkları x=0…1598, y=0…725. Phase 2 aralıkları x=−40…2519, y=−101…1775. Negatif koordinatlar da özgün değerlerdir. Cihaz DPI'ı, ekran ölçekleme oranı ve iki faz için ortak fiziksel uzunluk ölçüsü doğrulanamadı. Normalizasyon uygulanmadı.

Phase 1'de `[m(x,y)]` hareket sırası, ayrı koordinat dizisi ve hareket saatleri birebir doğrulanır. Hareket saatindeki eksik üst basamaklar aynı PHP kimliğinin UTC Apache günlüğünden çözülür. Phase 2'de hareketler 13 basamaklı Unix milisaniyesi taşır. `cl/cr/cm/cu` olaylarının dokuz basamaklı saatinde kayıtlı son dokuz basamak aynen korunur. Yalnız ilgili istek oturumuna uyan **tek** üst basamak tamamlaması kabul edilir. Enterpolasyon yapılmaz. `timestamp_raw` özgün metni korur. İlk fazın tıklama ve kaydırmalarında saat eksiktir. İkinci fazın tuş olayları ve bilinmeyen düğmesi de kaynak türüne göre korunur.

Phase 2 anotasyonundaki sayısal son ek, PHP kimliğinin web istekleri arasında en az 30 dakikalık boşlukla ayrılan kronolojik oturumuna bağlanır. İstek günlüğünün saniye çözünürlüğü için başlangıçta 1 saniye tolerans vardır. Bitişte son istekten sonraki 30 dakika sınırı uygulanır. Eşleşme birden fazla oturuma uyarsa veya ham akış tek anlamlı biçimde bölünemezse ilgili kaydı dışarıda bırakıyoruz. Geriye giden saatleri sıralayıp düzeltmiyoruz. Bir kabul edilen PHP kaydındaki 431 olay anotasyonsuz başka bir zaman aralığındadır. Tam ham kayıt yerelde korunur. Yöntemin oturum tanımı için [Iliou ve arkadaşları, §4.1.1 ve §6.2.2](https://doi.org/10.1145/3447815).

## Ayrım ve kalite

Önce özgün oturum grupları ayrılır. Aynı PHP kimliği, boş olmayan aynı toplama kimliği (`unique_id`) veya aynı yörünge imzası taşıyan oturumlar birlikte tutulur. Seed 42 ve faz/sınıf sayılarının %70/%15/%15 hedefinden sapmasını azaltan deterministik grup ataması kullanılır. 265 oturumun 255 grubu vardır. Üç ayrımda grup kesişimi sıfırdır. Araştırmacılar Phase 2'de 28 kişinin ikişer oturum açtığını bildiriyor. Yayımlanan alanlar güvenilir bir kişi eşlemesi sağlamadığı için `participant_id` boştur. `unique_id` yalnızca muhafazakâr gruplama için kullanılır. Kişi düzeyinde bağımsızlık ve farklı bot üreticilerine genelleme garanti edilemez. [Veri kaynağı](https://m4d.iti.gr/web-bot-detection-dataset/)

Beş zaman deneyinin her biri bağımsız, örtüşmeyen tam pencereler kullanır. Pencere ve tıklama örneklerinde en az 20 hareket ve en az iki pozitif hareket zamanı farkı gerekir. Süreyi doldurmak için nokta üretilmez. 36.740 aday 20 hareket eşiğinin altında kaldı. Bunların 24.837'si human, 2.058'i moderate_bot, 9.845'i advanced_bot. Ayrıca 1.325 son kısmi pencere ve saati bulunmayan 2.036 Phase 1 sol tıklaması elendi. Farklı deneyler aynı oturumları kullanır. Deneylerin satır sayılarını bağımsız gözlem sayısı olarak toplamayın.

## Özelliklerin yorumu

| Sütun | Özgün hesaplamanın anlamı | Birim |
|---|---|---|
| movement_count | Hareket noktası sayısı | adet |
| total_time | Son ve ilk hareket arasındaki zaman | ms |
| total_distance | Ardışık hareket noktaları arasındaki Öklid mesafelerinin toplamı | kaynak koordinat birimi |
| max_speed, min_speed | Pozitif zaman farkı olan adımlarda en yüksek ve en düşük hız | koordinat birimi/ms |
| avg_speed | Geçerli adım hızlarının aritmetik ortalaması | koordinat birimi/ms |
| straightness | İlk ve son nokta arasındaki mesafenin toplam yol uzunluğuna oranı | birimsiz |
| speed_std | Geçerli adım hızlarının örnek standart sapması | koordinat birimi/ms |
| left_click_counts, right_click_counts | Eski on özellikli tablolarda sol ve sağ tıklama sayıları | adet |
| label | human, moderate_bot veya advanced_bot | hedef sınıf |

Özgün on özellikli referansın kontrolünde notebook'un 15, 18 ve 22 indisli hücreleri bellek içi veri kopyalarıyla çalışır. Özgün train/test dosyalarındaki 150 satırın on özelliği ve etiketi, satır sırası korunarak, sayısal tolerans 1e−12 ile doğrulanır. Bir tam oturumdaki belirsiz `cu` düğmesi ve bazı sabit pencerelerdeki saatsiz tıklamalar eski on özellikli şemanın kapsamını sınırlar. Önceki v7 tablolarında iki tıklama sayacı, segment yalnızca tıklama öncesindeki hareketleri içerdiği için sıfırdır.

Sekiz özellikli dışa aktarım, Eda'nın aynı notebook'undaki 15 ve 18 indisli özgün hücreleri SHA-256 ile doğrular ve ayrı bir Python sürecinde bellekte çalıştırır. Yapay zekâ destekli araç, kayıtlı segmentin hareketlerini hücrelerin beklediği biçime çevirir ve çıktıyı yazar. Sekiz özelliğin matematiği Eda'nın kodundan gelir. Kabul edilen 149 Phase 1 tam oturumu korunan referans tablolarıyla, 2.198 tıklama örneği önceki on sütunlu özellik grubunun ortak sekiz değeriyle karşılaştırılır. Sayısal karşılaştırmada mutlak ve bağıl tolerans 1e−12'dir.

Yedi deneyin tümünde temsil edilen Phase 2 oturumlarının kesişimi train için 80, validation için 18, test için 17 oturumdur. Yukarıdaki filtre yedi deneyde aynı oturumları seçer. Seçilen oturumların ürettiği pencere sayısı deney ve sınıfa göre değişir. Birleşik havuzda 81 insan, 78 orta bot, 106 gelişmiş bot vardır. Her ayrımın gerçek örnek dağılımı `metadata.json` içindeki `label_counts` alanındadır. Oturum ve grup kesişimi sıfırdır. Katılımcı kimlikleri eksik olduğundan aynı kişinin farklı gruplarda görülme olasılığı sürer.

Her deney için modeli ayrı eğitin. Eğitim verisi parametre öğrenimi, validation verisi Bayes optimizasyonu ve model seçimi içindir. Test ayrımı yalnız nihai değerlendirmeye ayrılır.

## Dosyalar ve tekrar üretim

- `raw_data/` arşivdeki README.docx, iki fazın anotasyonları, hareket dosyaları ve web günlüklerini içerir.
- `session_manifest.csv` kabul/dışlama gerekçesini, özgün dosya ve JSON satırını, anotasyon satırlarını, saat sınırlarını ve olay dosyasını verir. Kaynak JSON satırları bir tabanlı, olay indeksleri sıfır tabanlıdır.
- `raw_record_audit.csv` bütün 499 ham JSON kaydının olay sayılarını, koordinat aralıklarını, imzasını ve kaç olayının etiketli örneklere bağlandığını verir. İki Phase 1 kopyası bu envanterde ayrı görünür.
- `split_manifest.csv` yedi deney için tek oturum/grup ayrımıdır.
- `dataset_summary.csv` her deney ve ayrımın örnek, oturum, bilinen katılımcı, grup, faz ve sınıf sayılarını içerir.
- `rejected_segments.csv` elenen her adayın oturumunu, sınırlarını, hareket sayısını veya saatsiz tıklamanın olay indeksini verir.
- `data_quality_report.json` denetim sonuçları ve ret nedenlerinin sınıflara göre dökümüdür. `feature_schema.json` sütun sırasını ve birimleri tanımlar.
- `file_inventory.csv` 265 özgün arşiv dosyası ile 303 üretilen veri ve metadata dosyasının tam göreli yolunu, boyutunu ve SHA-256 özetini verir. Envanter kendi özetini içermez.

Yayımlanan CSV'ler doğrudan pandas ile okunabilir. Yörünge metadata'sı üretmek için `git worktree add --detach ../MouseGuardML-rebuild 5c6bec50e4e23fad39d2b9bf87c18160f6acc825` komutuyla yayımlanan CSV'lerin bulunmadığı ayrı bir çalışma ağacı açın. Ardından `../MouseGuardML-rebuild` dizininde aşağıdaki adımları uygulayın. Önceki yerel teslimatın CSV ve metadata dosyalarının ikisi de mevcutsa aynı adımlar mevcut çalışma ağacında çalışır.

Temiz bir Windows kurulumunda ilgili proje kökünde `py -3.12 -m venv .venv` ile ortam oluşturulur. Doğrulanan ortam Python 3.12, pandas 2.3.3 ve NumPy 2.5.5 içerir. Boş ortamın bağımlılıkları `.\.venv\Scripts\python.exe -m pip install pandas==2.3.3 numpy==2.5.5` ile kurulabilir. Aşağıdaki komutlar ZIP'in masaüstünde bulunduğunu varsayar.

```powershell
$archive = Join-Path ([Environment]::GetFolderPath('Desktop')) 'web_bot_detection_dataset.zip'
.\.venv\Scripts\python.exe -B dataset_tools/prepare.py $archive
.\.venv\Scripts\python.exe -B dataset_tools/prepare.py $archive --verify-only
.\.venv\Scripts\python.exe -B dataset_tools/prepare.py $archive --reproduce
.\.venv\Scripts\python.exe -B dataset_tools/export_8features.py
.\.venv\Scripts\python.exe -B dataset_tools/export_8features.py --reproduce
.\.venv\Scripts\python.exe -B -m unittest discover -s dataset_tools -p 'test_*.py' -v
```

İlk kurulumda `prepare.py` kaynak envanterini oluşturur. Önceki görevin yerel teslimatı zaten varsa doğrudan `export_8features.py` ile başlayabilirsiniz. Dışa aktarım kaynak özetlerini, sabit ayrımı ve 21 segment manifestini denetler. Geçici dizindeki 21 CSV ve yedi metadata dosyası doğrulanınca çıktı klasörü oluşturulur. `--reproduce` baştan üretip her çıktının SHA-256 değerini karşılaştırır. Ham kayıtlar, segment manifestleri ve oturum metadata'sı yerelde tutulur.

## Veri atfı ve lisansı

Yayımlanan 21 CSV, Christos Iliou, Theodoros Kostoulas, Theodora Tsikrika, Vasilis Katos, Stefanos Vrochidis ve Ioannis Kompatsiaris'in *Web Bot Detection Dataset* veri kümesinin uyarlamasıdır. MouseGuard ML, iki fazın kayıtlarını kalite denetiminden geçirdi, oturumları eğitim, doğrulama ve test olarak ayırdı ve yedi deney düzeninde sekiz hareket özelliği ile sınıf etiketini dışa aktardı. [Özgün veri kümesi](https://m4d.iti.gr/web-bot-detection-dataset/)

Araştırma atfı için Iliou ve arkadaşları (2021), *Detection of Advanced Web Bots by Combining Web Logs with Mouse Behavioural Biometrics*, Digital Threats 2(3), Article 24. [Yayın ve DOI](https://doi.org/10.1145/3447815)

Bu 21 CSV **CC BY-NC-SA 2.0 Generic** kapsamında dağıtılır. Yeniden paylaşımda kaynak ve lisans atfını koruyun, yaptığınız değişiklikleri belirtin ve uyarlamaları aynı lisansla paylaşın. Lisans ticari olmayan kullanıma izin verir. [Lisans özeti](https://creativecommons.org/licenses/by-nc-sa/2.0/) · [Lisans metni](https://creativecommons.org/licenses/by-nc-sa/2.0/legalcode)
