# Motorcycle Duplicate Crossing Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** MVI_39931'de aynı motosikletin 623/818 ve 611/821 izleriyle iki kez sayılmasını önlemek; yakındaki iki gerçek aracı korumak.

**Architecture:** Yalnız `CrossingIdentity` içindeki karar kanıtı değişir. Model, takipçi, `LineCounter` olay arayüzü ve ham kutular değişmez. Kayıtlı izlerin tekrar oynatımıyla pozitif ve negatif geçişler doğrulanır.

**Tech Stack:** Python 3.11+, pytest, ruff; çevrimdışı gerçek iz fixture'ı.

**Spec:** `docs/superpowers/specs/2026-11-07-duplicate-crossings-design.md` ve `docs/reports/REVIEW.md` (2026-11-10 bulgusu). Bu plan kesintili motosiklet izlemesi için mevcut konservatif kuralı genişletir.

## Task 1 — Gerçek olayın kırmızı testi

Files: `tests/fixtures/mvi39931_motorcycle_overlap.json`, `tests/test_crossing_identity.py`.

- [x] 611 ve 623 numaralı gerçek izlerin gerekli karelerini, video/model ayarları ve çizgiyle birlikte küçük bir fixture'a kaydet.
- [x] Her iki kare içi işleme sırasıyla aynı fiziksel motosikletin tek geçiş üretmesini ve `duplicate_tracks == {611: 623}` olmasını test et.
- [x] Hedef testi çalıştır; eski kodun iki geçiş üreterek beklenen nedenle başarısız olduğunu gözle.

## Task 2 — Kanıtı düzelt ve korumaları çalıştır

Files: `src/visionflow/crossing_identity.py`, gerekirse `docs/superpowers/specs/2026-11-07-duplicate-crossings-design.md`.

- [x] Geçişleri farklı karelerdeyse kutuları aynı zamana taşı; ortak geçmiş geçici kayıpla eskimiş olsa da güncel hareket ve uzamsal kanıtı birlikte iste.
- [x] Pozitif fixture'ı yeşile çevir; `two_distinct_cars`, `spare_suv_and_blue_suv`, son anda ayrışma ve iki işlem sırası testlerini koru.
- [x] Tam pytest, kapsam ≥ %90, ruff, `git diff --check` çalıştır. Değişen olayları yalnız kaydedilmiş izlerde ölç; bağımsız doğruluk kanıtı olarak sunma.
- [x] `docs/STATUS.md` ve `docs/reports/LATEST.md` dosyalarını tek görev sonu güncelle; commit/push yapma.

## Review Focus

Yakın gerçek iki araçta yanlış birleşme; geçiş kareleri farklıyken hareket öngörüsü; ortak iz boşluğu; kare içi işlem sırası; kaydedilmiş diğer Sysvideo geçişlerinin korunması.

## Execution ledger

Ruling: Kullanıcının dal/branch yasağı nedeniyle mevcut çalışma ağacında kaldım; ilgisiz değişikliklere dokunmadım.
Ruling: Eski ortak kanıtı küresel olarak genişletmedim; yalnız kesintiden sonra etkin ikiziyle yeniden hizalanan, ilk iz geçişten sonra hareketini sürdüren durum için ikinci kanıt yolu kullandım. Yanlış birleştirme riski bağımsız videolarda hâlâ ölçülmeli.
Review: Bağımsız inceleme, son görülen ikinci izin ortak kare dışındaki konumunun ayrışmasına rağmen yanlış bastırılabildiğini buldu. Yeni negatif test iki sırada RED (2 failed); son kutuyu korunan izin aynı kare kutusu veya yakın hareket tahminiyle karşılaştırma eklendi; hedef testler 41 passed.
Final verification: 348 passed, 1 skipped, 1 deselected; coverage %91,32; Ruff temiz, `git diff --check` exit 0. Son kodla MVI_39931 tekrarında 22→21, XML eşleşmeleri 17→17 ve yalnız 611 çıkarıldı. MVI_40243 ilk düzeltmede 147→147 ve tüm 147 eşleşme korundu; son inceleme düzeltmesi yalnız ek bastırma yolunu daralttı.
RED: MVI_39931 pozitif testinin iki sırası `[(623,818),(611,821)]` nedeniyle başarısız; provenance sürüm testi v1/v2 farkıyla başarısız.
GREEN: İlk düzeltmede `test_old_shared_evidence_without_current_divergence_is_insufficient` başarısız oldu; devam eden izde geçiş sonrası hareket şartı eklendi. Hedef testler 39 passed.
Tam suite: 346 passed, 1 skipped, 1 deselected; coverage %91,34; Ruff temiz; `git diff --check` exit 0.
Gerçek video: MVI_39931 22→21, XML eşleşme 17→17, yalnız iz 611 çıktı; MVI_40243 147→147, XML eşleşme 147→147, eşleme değişmedi.
