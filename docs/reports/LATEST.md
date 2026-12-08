Hedeflediğimiz **çift sayım örneğini düzelttim**. Aynı aracın kaybolup geri dönen iki kimliğini, ortak hareket kanıtıyla tek geçiş olarak sayıyor.

- Gerçek YOLO koşusunda ilgili klibin sonucu **29’dan 28’e** indi.
- Diğer **15 koşudaki geçişler** ve üç eski videodaki **199 geçiş** korundu.
- **474 test geçti; kapsam %91,51.** Bağımsız incelemede bulunan iki yanlış birleştirme riski de ek testlerle düzeltildi.

**Sırada kalan sınıflandırma hatalarını ve ayrı videolardaki sonuçları doğrulamak var.** Beş sınıflı genel başarı henüz kanıtlanmış değil.

[Kanıt raporu](C:/Users/tahab/OneDrive/Masaüstü/Projects/Automatic-Vehicle-Counting-from-Video-Footage/docs/reports/2026-12-08-returning-alias.md)

Önerilen commit: `fix: conservatively deduplicate returning track aliases`
