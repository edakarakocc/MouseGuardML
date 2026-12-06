# MouseGuard ML v0.6.0 · Akademik denetim

Denetim kaynakları [Eda’nın akademik commit’i](https://github.com/edakarakocc/MouseGuardML/tree/b1e784c8289bc0ee88261e81757afdcf97b6800c), [akademik veri rehberi](../dataset_metadata/README.md) ve yerel teknik devir ile sunum PDF’leridir. Notebook hücre indisleri sıfır tabanlıdır. Studio sürümünde yalnızca kayıtlı model üzerinden çıkarım yapılır.

## Deneyler ve model seçimi

- `02_split_selection.ipynb` hücre 1–4 yedi düzeni ve dört algoritmayı karşılaştırır. 28 ölçüm validation ayrımındadır. Hücre kodundaki ekleme sırasıyla Random Forest, SVM, KNN ve Gradient Boosting kullanılır. SVM ve KNN, eğitim verisinde uydurulan ayrı StandardScaler pipeline’larıdır. Ağaç temelli modeller ham sekiz özelliği kullanır.
- 15 saniye, sabit zaman pencereleri arasındaki en yüksek Macro F1 değerine sahiptir. Bu düzende Gradient Boosting %99,8559 Accuracy ve %99,8846 Macro F1 ile dört algoritma arasında liderdir. Tam oturumda Random Forest ve Gradient Boosting, tıklama deneyinde SVM validation ayrımında 1,0 görür. Örnek sayıları, kapsamları ve kullanım şekilleri farklıdır. Notebook kodu 15 saniyeyi girdi olarak sabitler ve ek bir seçim kuralı kaydetmez. Canlı demo için tam oturum gerektirmeyen sabit pencere uygun bir ürün tercihidir.
- `03_model_training.ipynb` hücre 3 Optuna 5.1.0, TPE, seed 42 ve 50 denemeyle validation Macro F1’i maksimize eder. Arama uzayı estimators 50–300, learning rate 0,01–0,3 log, max depth 2–8, min split 2–20, min leaf 1–10 ve subsample 0,6–1,0.
- En iyi ilk deneme 9. Parametreler: 200 ağaç, learning rate 0,22999586428143734, depth 2, min split 5, min leaf 1, subsample 0,7301321323053057, random state 42. Validation Accuracy ve Macro F1, gösterilen hassasiyette temel modelle aynıdır. Nihai modeli hücre 4 yalnızca train ayrımında eğitir. Eğitim süreleri için model bazlı güvenilir ölçekli bir tablo bulunamadı.
- `04_bayesian_optimization.ipynb` ve `05_final_evaluation.ipynb` boş. Kayıtlı eğitim, TPE ve nihai test çıktıları `03_model_training.ipynb` hücre 0–12’dedir.

## Kayıtlı test ve yorumlanabilirlik

15 saniye test ayrımı 738 segment içerir. Notebook Accuracy **0,997289972899729**, Macro F1 **0,9955481036077707**, Macro Precision **0,998193315266486** ve Macro Recall **0,9929824561403509** bildirir. İki Orta Bot segmenti İnsan olarak sınıflandırıldı.

| Gerçek / tahmin | Gelişmiş Bot | İnsan | Orta Bot |
|---|---:|---:|---:|
| Gelişmiş Bot | 276 | 0 | 0 |
| İnsan | 0 | 367 | 0 |
| Orta Bot | 0 | 2 | 93 |

Safsızlık temelli önem, eğitilmiş modelden gelir. Permütasyon önemi validation üzerinde 20 tekrar, seed 42 ve `f1_macro` ile kaydedildi. Her iki ölçümde `avg_speed` ve `speed_std` önde gelir. Permütasyon değerlerinin kaynak çıktısı altı ondalıkla sınırlıdır. Macro F1 ve log loss eğrileri train/validation üzerinde kayıtlı modelin 200 boosting aşamasını gösterir.

## Yöntem ve sınırlamalar

- Veri hazırlama, iki fazın etiketli oturumlarını doğrular, tekrarları ayıklar ve grup bazında train/validation/test ayırır. Ardından yedi deney düzeni oluşturur. Zaman pencereleri ilk saatli olaydan başlayarak örtüşmez ve sağ sınırı dışarıda bırakır. En az 20 hareket ve iki pozitif zaman farkı gerekir. Faz 1 tıklamalarının saat eksikliği nedeniyle tıklama düzeni yalnızca Phase 2 içerir.
- İncelenen kodda pencere ve algoritma seçimi validation ile yapılır. Test, seçilmiş modelin sonuç hücresinde kullanılır. Grup ayrımı oturum ve tanımlı kimlikleri korur. Katılımcı düzeyinde bağımsızlık doğrulanamadı. Segmentler kendi oturumları içinde bağımlıdır. Örtük faz, cihaz ve bot üreticisi etkileri ile farklı tarayıcılara genelleme ölçülmedi.
- Aynı validation ayrımı pencere, algoritma ve hiperparametre seçiminde tekrar kullanılır. Validation ölçümleri bu seçimlere bağlı olarak iyimser olabilir. 265 kabul edilmiş tam oturumun sınıf dağılımı 81 İnsan, 78 Orta Bot ve 106 Gelişmiş Bot. Yedi düzenin 51.926 satırı aynı oturumların çeşitli pencerelemelerini içerir.
- Teknik devir PDF’sindeki API alanları kaynakla eşleşiyor. API girdi olarak sekiz sayısal özellik alır. `GET /model-info` gerçek sütun ve sınıf sırasını verir. `POST /predict` sütun sırasını yeniden kurar ve üç olasılığı etiketlerle döndürür. JSON örnekleri temsilidir. Studio yerel çıkarım kullanır, yeni bir JS özellik formülü veya API dağıtımı gerektirmez.
- Test alanı koordinatları ofsete göre çevrilmiş ve en yakın tam CSS pikseline yuvarlanmıştır. Zaman `performance.now()` tabanında tam ms’ye indirilir. Başlat düğmesi pencereyi belirler. Eğitim penceresi ilk saatli oturum olayıyla hizalanır. Ölçek ve görev davranışı açısından dağılım kayması olabilir. Bu demoda gösterilen tahmin bir kimlik doğrulaması değildir. Arşiv test skoru canlı başarıyı ölçmez.

| Özellik | Ölçüm |
|---|---|
| movement_count | Hareket kaydı sayısı |
| total_time | Son hareket eksi ilk hareket, ms |
| total_distance | Ardışık noktaların Öklid mesafeleri toplamı |
| max_speed / min_speed / avg_speed | Yalnızca pozitif zaman farklarında mesafe bölü ms, sırasıyla en büyük, en küçük ve aritmetik ortalama |
| straightness | Uçtan uca mesafe bölü toplam mesafe. Yol sıfırsa 0 |
| speed_std | Pozitif zaman farklarına ait hızların örnek standart sapması, ddof=1 |

## Sunum taslağıyla karşılaştırma

- PDF s. 7’deki dört model tablosu 15 saniye validation çıktısı ile eşleşir. S. 9’daki 50 deneme ve en iyi parametreler eşleşir. `n_estimators` slaytta [100, 1000], notebook’ta [50, 300]. Hedef, slayttaki genel F1 ifadesinden daha spesifik olarak validation **Macro F1**.
- S. 5 grafiği notebook’un `Pipeline` etiketini kullanır. SVM ve KNN aynı seride ortalanır. Sunum paketi, 28 kayıtlı ölçümü dört ayrı seriyle gösterir.
- S. 3–4’teki Phase 1 keşif ekranları ve 35/15 kayıt ifadesi, birleşik deneylerin ayrımını temsil etmez. Nihai 15 saniye ayrımları 3307 train, 694 validation ve 738 test segmentidir. S. 13’teki hata matrisi nihai test çıktısıyla eşleşir.

Veri kaynağı: Iliou ve arkadaşları (2021), [Web Bot Detection Dataset](https://m4d.iti.gr/web-bot-detection-dataset/) · [Makale](https://doi.org/10.1145/3447815) · [CC BY-NC-SA 2.0](https://creativecommons.org/licenses/by-nc-sa/2.0/).
