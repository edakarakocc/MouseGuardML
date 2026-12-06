# MouseGuard ML · v0.7.1

Ana Sayfa, Canlı Demo, Yörünge Analizi ve Proje Hakkında aynı üst menüyü kullanır. Türkçe ve koyu tema varsayılandır. Dil ve tema aynı tarayıcıda saklanır ve URL üzerinden paylaşılabilir.

## Başlatma

Proje kökünde Python 3.12 kullanın.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r studio\requirements.txt
.\.venv\Scripts\python.exe -m streamlit run studio/app.py --server.address 127.0.0.1 --server.port 8502
```

[MouseGuard ML’yi açın](http://127.0.0.1:8502). Karşılama sayfasının animasyonu temsilidir ve tarayıcının azaltılmış hareket tercihini izler. Eski sayfa bağlantıları ilgili yeni sayfaya yönlenir.

## Canlı Demo ve model

İnsan modu Canvas içindeki 15 saniyelik fare hareketlerini kaydeder. Orta bot ve gelişmiş bot modları `v5_window_15s/test.csv` ile doğrulanmış 95 orta bot ve 276 gelişmiş bot kaydından kendi sınıfında rastgele seçim yapar. Aynı sınıftaki bir önceki kayıt, seçenek bulunduğu sürece art arda seçilmez. Özgün hareket noktaları ve zaman farklarıyla 15 saniyelik pencere oynatılır. Görsel ölçek ayrı uygulanır. Sağ panel gerçek etiketi, model tahminini ve olasılıkları gösterir. Arşiv verisi [nihai test değerlendirmesinde](METHODOLOGY.md#tr) kullanılmıştır.

Üç mod özgün notebook’un 15 ve 18 numaralı (sıfır tabanlı) hücrelerinden sekiz hareket özelliğini hesaplar. Bot kaydı oynatılmadan önce değerler Test CSV’sindeki ilgili satırla mutlak ve bağıl `1e-12` toleransla karşılaştırılır. Studio, birleşik depodaki `outputs/gradient_boosting_model.pkl` dosyasını kullanır ve yüklemeden önce SHA-256 özetini ve scikit-learn 1.9.1 sürümünü doğrular. Model sonuçları Streamlit sürecinde üretilir. Kayıtlar geçerli oturumun belleğinde tutulur. Canlı tarayıcı girişi CSS pikseli kullanır. Arşiv test ölçümleri ve canlı girişin sınırları [akademik denetimde](ACADEMIC_AUDIT.md) yer alır.

## Yörünge arşivi

Yörünge Analizi 15 saniye ve Test seçimiyle açılır. Yedi deney ve üç ayrım arasında geçiş yapılabilir. Rastgele örnek seçimi mevcut ayrımda her sınıf için bir gerçek kayıt seçer. Oynatıcı özgün koordinatları, zaman farklarını ve ortak karşılaştırma ölçeğini korur.

İlk görünüm için her sınıfta en az 10 saniye ve 50 hareket içeren kayıtlar arasından yol uzunluğu medyana en yakın 12 örnek incelendi. Her sınıfta iki eksen açıklığından küçük olanı en büyük olan kayıt gösterilir. Bu seçim yalnızca ilk görünümü etkiler.

Yayımlanan 21 özellik CSV’si ve toplu sayılar depoda bulunur. Yörüngeler için olay dosyaları, segment manifestleri ve satır eşleştirme metadata’sı [veri hazırlama rehberine](../dataset_metadata/README.md) göre yerelde oluşturulur. Arşiv başka bir dizindeyse `MOUSEGUARD_RESEARCH_DIR` değişkenini bu çalışma ağacının köküne ayarlayın. Oynatıcı CSV ile manifesti SHA-256, satır sırası, hareket sayısı ve etiket üzerinden eşleştirir. Tıklama deneyi Phase 2 kayıtlarını kullanır. Arşiv eksikse bot modları ve Yörünge Analizi kaynak durumunu gösterir. İnsan modu depodaki modelle çalışmaya devam eder.

## Yayın için kalan adım

Community Cloud giriş dosyası `studio/app.py`, bağımlılıklar `studio/requirements.txt`, Python 3.12. Depo model çıkarımı için gereken dosyaları içerir. Yayımlanacak yörüngeler için arşivden yalnızca gerekli göreli zamanlı koordinat ve sınıf bilgisi seçilmeli. Oturum ve katılımcı kimlikleri, web günlükleri, mutlak zamanlar ve diğer bağlayıcı alanlar hariç tutulmalı. Fare hareketi davranışsal veri olduğu için kalan örneklerin yeniden tanımlanabilirliği ve paylaşım kapsamı ayrıca incelenmeli. Onaylanan dosyalar için atıf, değişiklik açıklaması, ticari olmayan kullanım ve aynı lisans koşulları korunmalı. [Veri kaynağı](https://m4d.iti.gr/web-bot-detection-dataset/) · [CC BY-NC-SA 2.0](https://creativecommons.org/licenses/by-nc-sa/2.0/)

Yayın için kayıt paketi önerisi

- Her deney ve ayrım için bir dosya. Her kayıtta yayımlanmış özellik CSV’sinin sıfır tabanlı satır numarası, sınıf, pencere süresi ve özgün `[x, y, göreli_ms]` dizisi. Yörünge Analizi’nde işaretlenen ve paylaşımı onaylanan tıklamalar için ayrıca özgün zamanlı konum ve düğme.
- Manifestte paket şema sürümü, deney, ayrım, özellik CSV’sinin SHA-256 özeti, kayıt dosyasının SHA-256 özeti ve etiket başına kayıt sayısı. İçeri alırken eşleşen CSV satırı, etiket ve hareket sayısı doğrulanır. Demo satırları için sekiz özellik yeniden karşılaştırılır.
- Demo’nun tam seçim havuzu için 15 saniye/Test ayrımındaki 371 bot kaydı gerekir. Yörünge Analizi’nin 21 deney ve ayrım seçeneğinin her birinde her sınıftan en az bir onaylı kayıt gerekir. Bütün kayıtların seçilebilir olması istenirse ilgili CSV satırlarının tamamı kapsanır. Aynı test satırı iki ekranda tek paket kaydını paylaşır.

Bu paket biçimi için veri erişim katmanı ve yayın ortamındaki gizlilik incelemesi henüz gereklidir. Mevcut depoda yerel arşiv bağlayıcısı kullanılır.

[Metodoloji](METHODOLOGY.md) · [Manrope lisansı](assets/OFL-Manrope.txt) · [Teknoloji ikonları lisansı](https://github.com/simple-icons/simple-icons/blob/develop/LICENSE.md)

## Kontroller

```powershell
$env:PYTHONPATH = 'studio'
.\.venv\Scripts\python.exe -B -m unittest discover -s studio/tests -v
node --test studio/tests/geometry.test.mjs
.\.venv\Scripts\python.exe -B studio/tests/inference_check.py --published-only
.\.venv\Scripts\python.exe -B studio/tests/portal_check.py
.\.venv\Scripts\python.exe -B studio/tests/browser_check.py
.\.venv\Scripts\python.exe -B studio/tests/trajectory_matrix.py
.\.venv\Scripts\python.exe -B studio/tests/demo_check.py
```

API eşdeğerliği için test ortamına `fastapi==0.165.1` ve `httpx` kurulur. `--published-only` bayrağı yalnızca depodaki Test CSV’sini kullanır. Bayrak kaldırıldığında yerel arşivdeki özgün özellik pencereleri de denetlenir. Tarayıcı testleri Playwright ve Chrome gerektirir. Test adresi ve ekran görüntüsü dizini `MOUSEGUARD_TEST_URL` ve `MOUSEGUARD_QA_DIR` ile ayarlanabilir. Arşivsiz çalışma için `MOUSEGUARD_QA_NO_RAW=1` kullanın ve yörünge matrisini yerel arşiv bağlıyken çalıştırın.

Kayıtlı modelden sunum çıktıları üretmek için `studio/export_evidence.py` kullanılır. `--charts` seçeneği `matplotlib` gerektirir. [Ölçüm kaynağı](academic_results.json)
