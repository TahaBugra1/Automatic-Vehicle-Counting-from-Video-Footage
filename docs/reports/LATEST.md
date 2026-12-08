İlk ölçümü tamamladım: **8 video, 2 model, 16 koşu ve 11.716 karelik işlem**.

İki önemli bulgu var:

- Nano model bir otobüsü geçiş anında doğru tanıyor, fakat son sınıf oylaması onu otomobile çeviriyor.
- Small modelde aynı araç için iki ayrı kimlikle sayım şüphesi var; ham YOLO da o bölgede birden fazla kutu üretiyor.

Deney yardımcısı ve Windows test düzeltmeleri hazır. **438 test geçti; kapsam %91,48.** Fine-tuning yapılmadı; beş sınıflı genel doğruluk henüz kanıtlanmadı.

**Sıradaki adım:** Bu iki sorunu hedefli inceleyip regresyon testleriyle düzeltmek; mevcut modeli şimdilik korumak.

[Ölçüm raporu](C:/Users/tahab/OneDrive/Masaüstü/Projects/Automatic-Vehicle-Counting-from-Video-Footage/docs/reports/2026-12-08-deadline-baseline.md)

Önerilen commit: `feat(eval): add reproducible deadline baseline comparison`
