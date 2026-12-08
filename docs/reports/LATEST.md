Hedeflediğimiz **otobüs örneğini düzelttim**. Görüntü kenarındaki kısmi kutuların yanlış oylarını, yeterli başka gözlem varsa oylamadan çıkaran bir koruma ekledim.

- Gerçek YOLO ile yeniden çalıştırınca otobüsün son etiketi **otobüs** kaldı; toplam sayım değişmedi.
- Önceki **199 olayın** sınıfları ve sorunlu çekicinin **kamyon** etiketi korundu.
- **451 test geçti; kapsam %91,49.** Bağımsız incelemede bulunan koordinat hatası da regresyon testiyle düzeltildi.

**Sırada aynı aracın iki takip kimliğiyle sayılması sorununu incelemek var.** Diğer sınıflandırma hataları henüz açık.

[Değişiklik ve kanıt raporu](C:/Users/tahab/OneDrive/Masaüstü/Projects/Automatic-Vehicle-Counting-from-Video-Footage/docs/reports/2026-12-08-class-voting.md)

Önerilen commit: `fix: guard class voting against image-border detections`
