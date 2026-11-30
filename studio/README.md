# MouseGuard ML · Research Studio v0.4.0

MouseGuard ML, projeyi tanıtan bir karşılama sayfası ve ayrı bir araştırma stüdyosu sunar. Studio, yedi deneyin sekiz hareket özelliğini, yerel fare yörüngelerini ve Eda Karakoç'un sonuç dosyalarını gösterir. Akademik notebook'lar model eğitimi ve özellik hesaplamalarının kaynağıdır.

## Başlatma

Proje kökünde Python 3.12 kullanın.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r studio\requirements.txt
.\.venv\Scripts\python.exe -m streamlit run studio/app.py --server.address 127.0.0.1 --server.port 8502
```

[Karşılama sayfasını açın](http://127.0.0.1:8502). Türkçe ve koyu tema varsayılandır. Dil ve tema aynı tarayıcıda saklanır ve URL üzerinden paylaşılabilir. `?page=overview` Studio'yu, `?page=live` canlı demoyu doğrudan açar. Studio'nun kenar menüsü masaüstünde daraltılabilir, mobilde düğme ve Escape tuşuyla kapanır. Karşılama sayfasındaki Canvas animasyonu temsili bir çizimdir ve tarayıcının azaltılmış hareket tercihini izler.

## Veriler ve kayıtlar

Yayımlanmış 21 CSV ile toplu deney sayıları doğrudan depodan okunur. Yerel olay dosyaları, segment manifestleri ve satır eşleştirme metadata'sı [veri hazırlama rehberine](../dataset_metadata/README.md) göre oluşturulur. Ayrı bir veri çalışma ağacınız varsa `MOUSEGUARD_RESEARCH_DIR` değişkenini onun köküne ayarlayın. Modern oynatıcı her CSV'yi manifestiyle özet, sıra, hareket sayısı ve etiket üzerinden eşleştirir. Windows Git satır sonlarını dönüştürdüyse özellik dosyası yayımlanan LF biçiminde doğrulanır. Hareketler kaynak koordinatlarını ve zamanlarını kullanır. Kaynak saati veya konumu eksik bir tıklama için işaret çizilmez.

Özgün Faz 1 tabloları ve oynatıcısı ayrı kontrollerden açılır. Eski ham kaynak için `MOUSEGUARD_DATA_DIR` kullanılabilir. Canlı tespit alanında iki tarayıcı testi vardır. Dört hedef testinin üst sınırı 30, kutucuk testinin üst sınırı 60 saniyedir. Kayıt tarayıcı belleğinde başlar. Kullanıcı isterse JSON indirir veya kaydı geçerli Studio oturumunun belleğine gönderir. Bot Laboratuvarı'nın üç geometrik senaryosu Canvas içinde çalışır.

## Yörünge önizlemeleri

Genel Bakış ve Yörünge Analizi'nin varsayılanı Phase 2 eğitim ayrımındaki beş saniyelik segmentlerdir. Her sınıfta hareket süresi en az 4 saniye, hareket sayısı en az 50 olan örnekler değerlendirildi. Toplam yol uzunluğunun sınıf içindeki orta iki çeyreğinden medyana en yakın 12 kayıt incelendi. İki eksendeki açıklıklardan küçük olanı en büyük olan kayıt seçildi. Böylece her panelde iki boyutlu hareket görünür. Bu üç seçim yalnızca arayüzün ilk görünümünü belirler.

## Sonuç dosyalarını bağlama

`MOUSEGUARD_MODEL_RESULTS` değişkeni yerel UTF-8 JSON dosyasını gösterir. Kök nesne `schema: 1` ve `runs` listesini içerir. Her öğe aşağıdaki alanları kullanır.

| Alan | İçerik |
|---|---|
| `dataset` | CSV klasör adı, örneğin `v3_window_5s` |
| `algorithm` | Random Forest, Decision Tree, Logistic Regression, SVM veya KNN |
| `split` | `train`, `validation` veya `test` |
| `metrics` | Ölçülmüş `accuracy`, `macro_f1`, `precision`, `recall`, `roc_auc` veya `training_seconds` alanları |
| `confusion` | İsteğe bağlı `labels` ve `counts`. Üç özgün sınıf etiketi ve bu sıraya göre 3×3 tam sayı matrisi. Satırlar gerçek, sütunlar tahmin edilen sınıftır. |

`MOUSEGUARD_OPTUNA_RESULTS` için kök nesne `schema: 1` ve `studies` listesidir. Her çalışma `dataset`, `algorithm`, `metric`, `direction` (`maximize` veya `minimize`) ve `trials` alanlarını içerir. Her tamamlanmış deneme benzersiz `number`, sayısal `value` ve `params` nesnesi taşır. İsteğe bağlı `parameter_importance` alanı parametre adlarını 0–1 önem değerleriyle eşleştirir. `before` ve `after` ölçüm nesneleri, yukarıdaki metrik şemasını kullanır.

Önceki `MOUSEGUARD_MODEL_REPORT` şeması ve salt okunur `MOUSEGUARD_MODEL_ARTIFACT` bilgisi Model Karşılaştırma ekranında desteklenir. Gelecekteki canlı model bağlantısının giriş noktası `traces.read_browser_recording` ile doğrulanmış `Trace` nesnesidir. Koordinatlar test alanına, zaman damgaları kaydın başlangıcına görelidir. Canlı ekranda model bağlantısı bekleniyorsa yalnızca kayıt ve oynatma kontrolleri gösterilir.

## Community Cloud

Giriş dosyası `studio/app.py`, bağımlılıklar `studio/requirements.txt`, Python 3.12. Sürüm deposundaki araştırma CSV'leri ve toplu sayılar doğrudan görüntülenir. Yerel arşivi olmayan ortamda yörünge ve segment ekranları kaynak durumunu bildirir. Model raporları isteğe bağlıdır. [Streamlit dosya yerleşimi](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/file-organization)

Özellik CSV'leri Web Bot Detection Dataset'in CC BY-NC-SA 2.0 uyarlamasıdır. [Tam veri atfı ve lisans](../dataset_metadata/README.md#veri-atfı-ve-lisansı). Manrope, SIL Open Font License 1.1 kapsamında yerel yazı tipi dosyalarıyla sunulur. [Manrope lisansı](assets/OFL-Manrope.txt)

## Kontroller

```powershell
$env:PYTHONPATH='studio'
.\.venv\Scripts\python.exe -B -m unittest discover -s studio/tests -v
node --test studio/tests/geometry.test.mjs
.\.venv\Scripts\python.exe -B studio/tests/portal_check.py
.\.venv\Scripts\python.exe -B studio/tests/browser_check.py
```

Tarayıcı kontrolleri Playwright ve Chrome gerektirir. `portal_check.py` karşılama sayfası ve Studio'nun iki temada tam çözünürlüklü görsellerini `.venv/studio-qa-v040/` altında kaydeder. `browser_check.py` mevcut araştırma ve kayıt akışlarını sınar. Varsayılan adresi ve çıktı dizinlerini `MOUSEGUARD_TEST_URL` ve `MOUSEGUARD_QA_DIR` ile değiştirebilirsiniz. Ham kayıt olmadan çalışan dokuz Studio sayfasını sınamak için regresyon kontrolünde `MOUSEGUARD_QA_NO_RAW=1` kullanın.
