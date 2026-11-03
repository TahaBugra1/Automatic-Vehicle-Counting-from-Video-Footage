# VisionFlow elle uygulama doğrulaması

Durum: Bu kontrol listesi hazırlandı; aşağıdaki gerçek tarayıcı ve model akışları henüz çalıştırılmadı. Her kontrol için tarih, video kimliği, model/ayar ve gözlenen sonucu kaydedin.

- [ ] İki farklı sabit kamera videosu yüklenir; her birine ayrı çizgi ve yön seçilir.
- [ ] Türkçe/İngilizce arayüz, hata iletileri ve sonuç kartları kontrol edilir.
- [ ] Sayfa yenilenince tamamlanmış sonuçlar yeniden görünür.
- [ ] Bozuk video aynı batch'teki sağlam videonun sonuçlanmasını engellemez.
- [ ] İşaretli H.264 video oynar; şüpheli olaya tıklayınca doğru zamana gidilir.
- [ ] Olay CSV'si ve özet CSV indirilir, değerleri sonuç kartıyla karşılaştırılır.
- [ ] Kullanılmış videonun yeniden gönderimi reddedilir; başarısız batch'in videoları tekrar gönderilebilir.
- [ ] Sunucu yeniden başlatıldıktan sonra doğrulanmış DONE sonuçları erişilebilir.
- [ ] Açık video/CSV dosyası nedeniyle silme başarısızsa `deletion_pending` görülür; dosya kapatılıp silme tekrarlandığında iş kalkar.
- [ ] Yerel veri kökü ve çevrimdışı çalışma doğrulanır; kullanıcıya ait kaynak dosyaya dokunulmaz.

Gerçek model/video koşusu için yerel ağırlık ve örnek video gerekir. Bu liste işaretlenmeden temiz Windows kurulumunun doğrulandığı iddia edilmez.
