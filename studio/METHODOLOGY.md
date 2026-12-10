# MouseGuard ML · Metodoloji / Methodology

## TR

Phase 1 ve Phase 2 ortak havuzda kullanılır. Kaynak fazı metadata’da korunur. Phase 1 tıklama zamanları eksik olduğu için tıklama temelli deney yalnızca Phase 2 içerir. Oturumlar segmentasyondan önce grupları bazında ayrılır. Yedi deney Eda’nın özgün hesaplama hücrelerinden çıkan sekiz hareket özelliğini paylaşır.

Tam arşivde 15 saniyelik Test ayrımında 95 orta bot ve 276 gelişmiş bot kaydı vardır. Taşınabilir paketin bot modları bu havuzlardan sabit seed ile seçilen beşer kaydı kullanır. Bu kayıtlar model eğitiminde kullanılmadı ve daha önce nihai test değerlendirmesinde kullanıldı. Demo bu değerlendirmeden örnek gösterir. Bağımsız bir performans ölçümü için yeni ve ayrılmış bir veri seti gerekir. Seçim model tahmininden bağımsızdır.

Katılımcı düzeyinde bağımsızlık doğrulanamadı. Sınıf dağılımları ve oturum başına düşen pencere sayısı değişkendir. Yörüngeler özgün koordinat ve zaman ölçeklerini kullanır. Kaynak veri Iliou ve arkadaşlarının Web Bot Detection Dataset koleksiyonudur (2021, CC BY-NC-SA 2.0). [Ayrıntılı veri hazırlama, doğrulama ve lisans dokümantasyonu](../dataset_metadata/README.md)

## EN

Phase 1 and Phase 2 share one pool, with source phase retained in metadata. Before-click samples come from Phase 2 because Phase 1 lacks click timestamps. Sessions are split by group before segmentation. The seven experiments use eight movement features from Eda’s original notebook cells.

The full archive contains 95 moderate-bot and 276 advanced-bot records in the 15-second Test split. The portable package includes five records from each of those classes, selected with a fixed seed. Training excluded these records. The final test evaluation used them. The demo shows examples from that evaluation. An independent performance measurement requires fresh held-out data. Selection is independent of model predictions.

Participant-level independence could not be verified. Class distributions and windows per session vary. Trajectories use original coordinate and time scales. The source is the Web Bot Detection Dataset by Iliou et al. (2021, CC BY-NC-SA 2.0). [Detailed data preparation, verification, and licensing documentation (Turkish)](../dataset_metadata/README.md)
