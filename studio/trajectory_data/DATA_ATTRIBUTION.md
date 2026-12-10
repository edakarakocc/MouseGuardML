# MouseGuard ML yörünge paketinin veri atfı

**Web Bot Detection Dataset**. Christos Iliou, Theodoros Kostoulas, Theodora Tsikrika, Vasilis Katos, Stefanos Vrochidis ve Ioannis Kompatsiaris. [Resmî veri kaynağı](https://m4d.iti.gr/web-bot-detection-dataset/)

Iliou ve diğerleri (2021), *Detection of Advanced Web Bots by Combining Web Logs with Mouse Behavioural Biometrics*, *Digital Threats: Research and Practice*, 2(3), Makale 24. [DOI 10.1145/3447815](https://doi.org/10.1145/3447815)

Veri kaynağı ve bu uyarlama CC BY-NC-SA 2.0 Generic altında sunulur. Uyarlama, akademik ve ticari olmayan demonstrasyon için hazırlanmıştır. [Paket lisansı](LICENSE.md) · [Lisans metni](https://creativecommons.org/licenses/by-nc-sa/2.0/legalcode)

## Uyarlama ve bütünlük

Paket, mevcut yedi deneyin üç ayrımında her sınıftan beşer pencere seçer. Seçim `20261210` seed’iyle ve model çıktısından bağımsız yapıldı. Özgün koordinatlar ve göreli zaman farkları korunur. Veriler sıfır tabanlı CSV satırı, sınıf, pencere süresi, hareket ve gerektiğinde tıklama verisi içerir. Oturum ve katılımcı kimlikleri, IP adresleri, web günlükleri ve mutlak zamanlar çıkarılmıştır. Paket 315 kayıttır. Akademik CSV’lerin tamamı ayrı tutulur.

- Dosya adı `mouseguard-sample.zip`
- Boyut 2.512.436 bayt
- SHA-256 `c7f9acee368027a57269c0474ff31f24327539d2a82baa580bdf0dd9d9a10312`

## Açık dağıtım durumu

Resmî kaynak, atıflı ve ticari olmayan yeniden paylaşımı CC BY-NC-SA 2.0 koşulları kapsamında sunar. Kaynak sayfası ve arşiv README’sinde ek bir açık yeniden paylaşım yasağı bulunmadı. Makale ikinci fazdaki katılımcı oturumlarının anonimleştirildiğini bildiriyor. Pakette bu fazdan 58 insan penceresi bulunuyor. ZIP şeması doğrudan kimlik alanları içermez. Özgün hareket örüntüleri ve özellik satırları ilişkilendirme riski oluşturabilir. [Resmî veri kaynağı](https://m4d.iti.gr/web-bot-detection-dataset/) · [Kaynak makale, bölüm 6.2.2](https://doi.org/10.1145/3447815) · [CC lisansının gizlilik notu](https://creativecommons.org/licenses/by-nc-sa/2.0/)
