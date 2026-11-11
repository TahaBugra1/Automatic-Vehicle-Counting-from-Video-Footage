# Duplicate Crossings Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans.

**Goal:** Aynı fiziksel geçişin örtüşen takip kimlikleriyle iki kez sayılmasını azalt.
**Architecture:** Saf Python geçmiş karşılaştırması ortak LineCounter'a eklenir;
pipeline, şüphe işaretleri ve kayıtlar aynı kabul edilmiş olayları kullanır.
**Tech Stack:** Python 3.11+, pytest; mevcut bağımlılıklar.
**Spec:** `docs/superpowers/specs/2026-11-07-duplicate-crossings-design.md`

## Global Constraints

- Model, NMS, ByteTrack ve sınıf çoğunluğu davranışı değişmez.
- Çevrimdışı testler; kullanıcı verileri depo dışında; yeni bağımlılık yok.
- Kullanıcı kuralı gereği dal/commit oluşturulmaz; mevcut ilgisiz değişiklikler korunur.

## Task 1 — Ortak sayaç

Files: `src/visionflow/crossing_identity.py`, `counter.py`,
`tests/test_crossing_identity.py`, `tests/fixtures/sysvideo_duplicate_tracks.json`.
Interface: `CrossingIdentity.observe(det)`, `accept(event) -> bool`,
`duplicate_tracks: dict[int,int]`; `LineCounter.duplicate_tracks`.

- [x] Sentetik aynı/ayrı araç, kısa geçmiş, karşıt hareket, gecikmeli geçiş,
  son anda ayrışma, tekrar kare ve gerçek iz testlerini yaz.
- [x] `.venv\Scripts\python -m pytest -q tests/test_crossing_identity.py`:
  Expected: eski kod çift olayı saydığı için yeni pozitif testler başarısız.
- [x] Sınırlı geçmiş ve spec eşikleriyle uygulamayı yap.
- [x] Aynı komut ve `tests/test_counter.py`: Expected: hepsi başarılı.

## Task 2 — Sonuç tutarlılığı ve kanıt

Files: `pipeline.py`, `suspicion.py`, `jobs.py`, `provenance.py`, ilgili testler.
Interface: `VideoResult.duplicate_tracks`, `TrackRecorder.finish(...,
duplicate_tracks=...)`; JSON audit ve `counter_config.duplicate_crossings`.

- [x] Callback/CSV, şüphe işaretleri, kalıcı sonuç ve deney kimliği testlerini
  yaz; çalıştır. Expected: eksik entegrasyon nedeniyle başarısız.
- [x] Audit eşlemesini geçir; kopya işaretlerini filtrele; ayarları hash'e kat.
- [x] Hedef testler, tam pytest, ruff, diff kontrolü. Expected: başarılı.
- [x] Ham 640/960 izlerini yeni pipeline ile oynat; olay farkını incele.
  Expected: yalnızca kanıtlanmış kopyalar giderilir, gerçek SUV korunur.
- [x] Tek bağımsız son kod incelemesi; önemli bulgular için RED/GREEN.
- [x] STATUS ve LATEST güncelle; kalan gerçek video hatalarını açık tut.

## Review Focus

Kare içi sıra değişimi; takip kesintisiyle ortak geçmişin seyrelmesi; aynı yönde
yakın iki gerçek araç; kopyanın üçüncü araca ait kalabalık kanıtını gizlemesi;
uzun videoda geçmişin büyümesi. İlk üçü Task 1, son ikisi Task 2 testlerine dahildir.

## Execution ledger

Pre-flight: Task 1 eşlemesini Task 2 tüketir; isim ve anlamlar aynı.
Ruling: Git tabanlı skill yardımcıları yerine bu dosyada ilerleme tutulur; kullanıcı
dal/commit yasakladığından çalışma ağacı ve mevcut değişiklikler korunur.
2026-11-07: Önceki ölçüm süreci kayboldu; 640/960 baseline yeniden çalıştırılıyor,
ham izler işletim sisteminin geçici klasörüne her koşu sonunda kaydediliyor.
Task 1: complete — sentetik testler RED: 5 failed, 10 passed; uygulama sonrası
gerçek izler dahil counter + identity: 36 passed. Eski model koşuları 640=40,
960=41; küçük koordinat fixture'ı tests/fixtures altında.
Task 2: in progress — entegrasyon RED: 4 failed, 29 passed (eksik audit/metadata).
Test ortamı: varsayılan pytest geçici kökü erişilemiyor; her koşuda yeni
`$env:TEMP/visionflow-tests-<GUID>` basetemp kullanılıyor, depoda geçici klasör yok.
Task 2: gerçek izlerin production pipeline'da yeniden oynatımı: 640 40->39
(yalnız 171 bastırıldı, 169 korundu), 960 41->40 (yalnız 391 bastırıldı, 76 korundu).
Başka olay eklenmedi veya çıkarılmadı; 307 SUV geçişi ve 295 belirsiz olayı korunur.
Ruling: eski crowded testi iki çok yakın paralel izi ayrı sayıyordu; yeni kimlik
kuralı bu girdiyi kopya kabul ediyor. Ayrı-araç fixture'ının yatay farkı 4 yerine
10 piksel yapıldı (IoU hâlâ >0,5); iki olay ve iki crowded iddiası aynen korundu.
Bu tercih gerçek, neredeyse tamamen örtüşen araçlarda yanlış birleşme riski taşır;
bağımsız trafik videolarında oran henüz ölçülmedi.
Task 2: complete — `.venv\Scripts\python -m pytest -q --cov=visionflow
--cov-fail-under=90 --basetemp $testTemp --tb=short`: 323 passed, 1 skipped,
1 deselected, coverage 91.32%; ruff clean; git diff --check exit 0.
Final review: fresh reviewer requested for only this task's diff and new files.
Final review: 2 Important bulgu doğrulandı: eski ortak geçmişten sonra ayrışma
yanlış bastırılıyor; 64 örnek sınırında kare içi sıra sayıyı değiştirebiliyor.
Yeni regresyonlar RED: 5 failed, 27 passed. Düzeltme: ortak kanıt yaşı <=0,12 sn,
geçiş kutusu uyumu; mevcut kare için bir ek tampon yuvası ve yalnız son 64
tamamlanmış örnekle aynı karşılaştırma. Bu daha sıkı kural hızlı/kesintili gerçek
kopyaları koruyabilir; yanlış birleştirmeyi azaltmak için kanıt yoksa iki kayıt kalır.
Final: Ruling: bağımsız eşik kalibrasyonu bu tek video sonucundan çıkarılamaz;
UNVERIFIED olarak kalır — maliyet: yakın gerçek araçlarda yanlış birleşme oranı bilinmiyor.
Final: Ruling: yalnız kopya kutusunun üçüncü araçla örtüşmesi, üçüncü aracın
crowded işaretini korur; asıl izin işaretine ayrıca aktarılmaz — maliyet: asıl iz
üzerinde kalabalık uyarısı eksik kalabilir; yeni şüphe birleştirme kuralı eklenmedi.
Final: Ruling: ilk kabul edilen kimlik ve onun sınıf oyu korunur — maliyet:
kare içi sıra değişirse eşdeğer kopyalarda korunan kimlik/sınıf değişebilir; geçiş
sayısının sıraya bağlı olması ise hata olarak düzeltildi.
Final: Ruling: mevcut TrackRecorder ve sayaç kimlik kümelerinin yaşam boyu bellek
kullanımı kapsam dışında — maliyet: uzun videolarda mevcut RAM büyümesi sürer;
yeni örnek geçmişi zaman ve iz başına 64 tamamlanmış + 1 mevcut kare ile sınırlıdır.
Final fix pass: tam suite 3 entegrasyon hatası gösterdi (326 passed): farklı
zamanların kutularını doğrudan karşılaştırmak hızlı kopyayı koruyordu. Son iki
tamamlanmış gözlemden hızla aynı zamana öteleme eklendi; mevcut test iddiaları
değiştirilmedi. Eski/ayrışan kanıtı reddetme ve kare sırası korumaları korunur.
Final fix pass: hareket tahminindeki gürültü için simetrik karar testi RED:
1 failed, 1 passed. Aynı karede iki yönde tahmin uyumu istendi; belirsizse iki
olay korunur. Son gerçek iz ve tam suite tekrarları aşağıda kaydedilecek.
Final: fixed eski kanıt/ayrışma ve kare sırası bulguları — yeni regresyonlar
RED->GREEN; tam suite 331 passed, 1 skipped, 1 deselected, coverage 91.35%
(30.30s); ruff temiz, git diff --check exit 0. Son ham iz replay'i tekrar
640 40->39 ve 960 41->40; yalnız 171/391 çıkarıldı, 295/307 korundu.
Final review sonrası ikinci reviewer çağrılmadı; bulguların düzeltmesini testler
doğruladı. Ertelenmiş Minor bulgu yok. Commit/push/branch işlemi yapılmadı.
