# MouseGuard ML · v0.8.0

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

İnsan modu Canvas içindeki 15 saniyelik fare hareketlerini kaydeder. Orta bot ve gelişmiş bot modları `v5_window_15s/test.csv` ile doğrulanmış pakette bulunan her sınıfa ait beş kayıttan rastgele seçim yapar. Paket yoksa ve tam yerel arşiv varsa 95 orta bot ve 276 gelişmiş bot kaydı erişilebilir. Aynı sınıftaki bir önceki kayıt, seçenek bulunduğu sürece art arda seçilmez. Özgün hareket noktaları ve zaman farklarıyla 15 saniyelik pencere oynatılır. Görsel ölçek ayrı uygulanır. Sağ panel gerçek etiketi, model tahminini ve olasılıkları gösterir. Arşiv verisi [nihai test değerlendirmesinde](METHODOLOGY.md#tr) kullanılmıştır.

Üç mod özgün notebook’un 15 ve 18 numaralı (sıfır tabanlı) hücrelerinden sekiz hareket özelliğini hesaplar. Bot kaydı oynatılmadan önce değerler Test CSV’sindeki ilgili satırla mutlak ve bağıl `1e-12` toleransla karşılaştırılır. Studio, birleşik depodaki `outputs/gradient_boosting_model.pkl` dosyasını kullanır ve yüklemeden önce SHA-256 özetini ve scikit-learn 1.9.1 sürümünü doğrular. Model sonuçları Streamlit sürecinde üretilir. Kayıtlar geçerli oturumun belleğinde tutulur. Canlı tarayıcı girişi CSS pikseli kullanır. Arşiv test ölçümleri ve canlı girişin sınırları [akademik denetimde](ACADEMIC_AUDIT.md) yer alır.

## Yörünge arşivi

Yörünge Analizi 15 saniye ve Test seçimiyle açılır. Yedi deney ve üç ayrım arasında geçiş yapılabilir. Rastgele örnek seçimi mevcut ayrımda her sınıf için bir gerçek kayıt seçer. Oynatıcı özgün koordinatları, zaman farklarını ve ortak karşılaştırma ölçeğini korur.

İlk görünüm için her sınıfta en az 10 saniye ve 50 hareket içeren kayıtlar arasından yol uzunluğu medyana en yakın 12 örnek incelendi. Her sınıfta iki eksen açıklığından küçük olanı en büyük olan kayıt gösterilir. Bu seçim yalnızca ilk görünümü etkiler.

Yayımlanan 21 özellik CSV’si ve toplu sayılar depoda bulunur. Yörüngeler için olay dosyaları, segment manifestleri ve satır eşleştirme metadata’sı [veri hazırlama rehberine](../dataset_metadata/README.md) göre yerelde oluşturulur. Arşiv başka bir dizindeyse `MOUSEGUARD_RESEARCH_DIR` değişkenini bu çalışma ağacının köküne ayarlayın. Oynatıcı CSV ile manifesti SHA-256, satır sırası, hareket sayısı ve etiket üzerinden eşleştirir. Tıklama deneyi Phase 2 kayıtlarını kullanır. Yörünge Analizi geçerli tam yerel arşivle açılır. Arşiv yoksa doğrulanmış küçük pakete geçer. Bot modları paket bulunduğunda onu tercih eder. Her iki kaynak eksikse bot modları ve Yörünge Analizi kaynak durumunu gösterir. İnsan modu depodaki modelle çalışmaya devam eder.

## Taşınabilir kayıt paketi

Paket 7 deney, 3 ayrım ve 3 sınıf için beşer kayıt içerir. Toplam 315 pencere, Canlı Demo’nun 15 saniye/Test grubundaki 5 orta bot ve 5 gelişmiş bot kaydını da kapsar. Seçim, her grup için sabit `20261210` seed’iyle tekrarsız yapılır. Model tahmini seçim sürecine girmez. Akademik veri setindeki 51.926 örnek ve 21 CSV olduğu gibi durur.

Her ZIP üyesi bir deney ve ayrımın özgün koordinatlarını, göreli milisaniyeleri, sınıfı, pencere süresini, geçerli tıklamaları ve sıfır tabanlı CSV satır numarasını içerir. Manifest her üyenin ve karşılık gelen CSV’nin SHA-256 özetini, kaynak atfını ve uyarlama açıklamasını taşır. Uygulama yalnızca kullanılan üyeleri açar ve en son kullanılan dört grubu bellekte tutar. Paket içeriği Git dışında tutulur.

Yetkili yerel arşivden paketi oluşturmak için proje kökünde çalıştırın.

```powershell
.\.venv\Scripts\python.exe -B studio/build_trajectory_package.py
```

Varsayılan çıktı yolu `studio/trajectory_data/mouseguard-sample.zip`. Var olan paketin üzerine yazılmaz. Alternatif yollar için `--archive` ve `--output` seçeneklerini kullanın. Paket olmadan önce kaynak eşleşmeleri ve 315 kaydın sekiz özelliği mutlak ve bağıl `1e-12` toleransla doğrulanır.

Arşivin README belgesi oturum kimliklerinin hareket kayıtları ve web logları arasında bağlantı kurduğunu açıklıyor. Paket bu kimlikleri, katılımcı kimliklerini, IP’leri, web loglarını ve mutlak zamanları dışarıda bırakır. Özgün hareket örüntüleri ve satır eşleştirmeleri yeniden tanımlanabilirlik riski taşıyabilir. Üretim sunucusuna veya GitHub’a paylaşım öncesi 315 kaydın kapsamını ve izleyici erişimini veri sorumlusu ile doğrulayın. Paylaşım onaylandığında kaynak atfı, uyarlama bildirimi, ticari olmayan kullanım ve aynı lisans korunur. [Veri kaynağı](https://m4d.iti.gr/web-bot-detection-dataset/) · [Makale](https://doi.org/10.1145/3447815) · [CC BY-NC-SA 2.0](https://creativecommons.org/licenses/by-nc-sa/2.0/)

## Eda için Streamlit Community Cloud yayını

1. GitHub hesabınızla Streamlit Community Cloud’a giriş yapın. Yayını oluşturacak hesabın depoda yönetici erişimi ve Streamlit GitHub bağlantısının gerekli depo izinleri olmalı. [Hesap ve GitHub erişimi](https://docs.streamlit.io/deploy/streamlit-community-cloud/get-started/connect-your-github-account)
2. PR #1 ekip tarafından birleştirildikten sonra **Create app** ekranında repository `edakarakocc/MouseGuardML`, branch `main`, main file path `studio/app.py` seçin. **Advanced settings** içinden Python **3.12** kullanın. Python bağımlılıkları `studio/requirements.txt` dosyasından kurulur. Kullanılabilir bir alt alan adı seçtiğinizde Streamlit nihai `streamlit.app` adresini gösterir. [Dağıtım ayarları](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)
3. Onaylanan paketi, uygulamanın erişebildiği bir depolama alanına koyun. **Secrets** bölümünde kök düzeyde `MOUSEGUARD_TRAJECTORY_URL` değerine doğrudan HTTPS dosya adresini, `MOUSEGUARD_TRAJECTORY_SHA256` değerine yapım komutunun verdiği 64 karakterli özeti girin. Sunucu ZIP’i ilk kullanıldığında indirip özeti doğrular. Doğrudan nesne adresi yönlendirmesiz çalışmalı. İmzalı adres kullanıyorsanız geçerlilik süresini takip edin. Yerel testlerde `MOUSEGUARD_TRAJECTORY_PACKAGE` ile ZIP yolu verilebilir. URL ve yerel yol birlikte tanımlanmaz. [Secrets ayarları](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management)
4. Yayın sonrası dört sayfayı, İnsan testi ile iki bot modunu, Yörünge Analizi’nde 21 deney/ayrım seçeneğini ve üç sınıf için beşer kayıt gösterildiğini kontrol edin. Paket yüklenemediğinde İnsan testi çalışır. Aynı dala gelen uygulama commit’lerini Community Cloud alır. Bağımlılık değişikliklerinin kurulumu birkaç dakika sürebilir. [Yayın ve güncellemeler](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)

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
