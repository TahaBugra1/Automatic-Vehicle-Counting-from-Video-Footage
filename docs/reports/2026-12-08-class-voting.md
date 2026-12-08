# Sınıf oylaması düzeltmesi — 8 Aralık 2026

## Sorun ve uygulanan davranış

MVI_40962 geliştirme klibinde nano modelin track13 otobüsü, geçiş karesi99 / kaynak599 /3,96sn anında bus iken video sonunda car oluyordu. Tüm izde50 car/22 bus/1 truck oyu vardı. Görüntü sınırına2pikselden yakın/değen kutular çıkarıldığında18 car/22 bus/1 truck kalıyor. Bu kutular aracın yalnız görüntüye girmiş/çıkmamış bölümünü temsil edebiliyor; sınır filtresi genel bir keskinlik/örtüşme ölçüsü değildir.

TrackRecorder.track_classes artık görüntü boyutları verildiğinde sınır kutularını dışlayan bir aday oy hesaplar. En az5 iç bölge gözlemi ve bu gözlemlerde salt çoğunluk varsa bu sınıf kullanılır. Koşullar yoksa veya boyut verilmemişse önceki tüm-iz oylaması ve güven toplamıyla eşitlik çözümü korunur. Alan, güven veya geçiş-zaman penceresi filtresi eklenmedi.2px ve5gözlem geliştirme kararıdır; kabul eşiği veya kalibre edilmiş güven değildir.

pipeline.py boyutları, çizgi/sayaçla aynı ilk FrameResult kaynağından alır. Sayaç, takip, YOLO ağırlıkları, varsayılan model, eğitim, kabul eşikleri ve etiket verileri değiştirilmedi. Sınıf belirsizliği işaretleri bütün geçmişten hesaplanmaya devam eder; yeni sınıf kararı otomatik kesinlik iddiası değildir.

## Doğrulama

- İlk davranış testi eski kodda gerçek otobüsün car çıkmasıyla başarısız oldu. Düzeltme sonrası özet ve CSV sınıf hücresi bus; geçiş kimliği13, kare99, zaman3,96sn ve tek geçiş korundu.
- İki hashli kayıt fixture'ı: gerçek73 otobüs ve190 çekici gözlemi. Fixture'lar eğitim verisi veya bağımsız kabul etiketi değildir. Otobüs XML+asistan görsel incelemesi; çekici önceki asistan görsel incelemesidir.
- Önceki16 model koşusunun11.716 karelik izleri gerçek process_video akışından yeniden oynatıldı (yeni çıkarım değildir).447 sayılan model olayı içinde yalnız nano gece otobüsü car→bus değişti; bütün geçiş kimlikleri, kareleri, yönleri ve sayıları aynı kaldı.
- Önceki199 small-model geliştirme olayında sınıf değişikliği yok. Önceden alan/zaman filtresinde bozulan MVI_40243 track366 çekici truck kaldı. Bu199kararın korunması bunların tamamının doğru olduğu anlamına gelmez.
- Son kodla hedef30sn gece klibi gerçek YOLO11n ile bir kez yeniden çalıştırıldı:750kare,28geçiş,hedeftrack13/kare99/rawbus/sonbus. Bu koşu genel hız kıyaslaması için kullanılmadı.
- Yeni13 regresyon; oylama/sayaç odaklı56 test geçti. Son tam test:451passed,1skipped,1deselected;38,08sn;2643satır/225eksik, kapsam%91,48694665. Ruff,3JavaScript sözdizimi kontrolü ve git diff --check temiz.
- Bağımsız salt-okunur incelemede1Important bulgu: video-probe boyutları yerine FrameResult koordinatları kullanılmalı.100×100 kaynak/200×100 dosya örneğinde test önce car sonucu ile başarısız oldu; kaynak boyutlarına geçince geçti. Düzeltme sonrası tam451test çalıştı. İkinci bağımsız inceleme yapılmadı;Critical/Minor bulgu bildirilmedi.

## Açık işler ve kapsam

Eski MVI_40243 track344 otobüsünün yanlış truck kararı bu düzeltmeyle değişmedi. Diğer kamyon/minibüs sınıf hataları, iki tekerli ayrımı, çift kimlik/sayım ve bağımsız beş sınıflı kabul henüz çözülmüş sayılmaz. Bağımsız nihai video/reference ölçümü bekliyor. Mevcut uygulama sunucusu yeniden başlatılmadı; yeni kodla analiz gerekir. Kayıtlı eski iş sonuçları otomatik yeniden hesaplanmadı.

Sonraki iş: MVI_20011 small model track28/64 kare45/48 aynı bölge için çoklu kutu ve iki sayım şüphesini tespit/takip/sayaç olarak ayırmak; diğer gerçek araçları silmeyen bir regresyonla çözümü doğrulamak.

## Dosyalar ve kanıt

- src/visionflow/suspicion.py ve pipeline.py: boyut farkındalıklı, korumalı oylama.
- tests/test_class_voting.py ve tests/fixtures/class_vote_regressions.json: çevrimdışı regresyonlar.

- [Replay](C:/Users/tahab/AppData/Local/visionflow/experiments/deadline-20261208/class-vote-4f85c049/replay.json)
- [Live metadata](C:/Users/tahab/AppData/Local/visionflow/experiments/deadline-20261208/class-vote-4f85c049/live-night-nano/metadata.json)
- [Live crossings](C:/Users/tahab/AppData/Local/visionflow/experiments/deadline-20261208/class-vote-4f85c049/live-night-nano/events.jsonl)
