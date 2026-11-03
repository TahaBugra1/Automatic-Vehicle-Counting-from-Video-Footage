# VisionFlow Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Repository roles and Git prohibitions override skill defaults.

**Goal:** Onaylanan dört sınıflı sayım sistemini güvenilir, ölçülebilir ve gerektiğinde eğitilebilir hâle getirmek.

**Architecture:** Mevcut yerel FastAPI uygulaması ve tek worker korunur. İş/dosya güvenilirliği ile veri/model değerlendirmesi ayrı alt planlardır; gerçek eğitim ancak başlangıç ölçümünden sonra planlanır.

**Tech Stack:** Python 3.11+, proje .venv, FastAPI, mevcut YOLO11/ByteTrack, OpenCV, FFmpeg, plain JS, pytest ve ruff; mevcut pinler.

**Spec:** [Onaylanan tasarım](../specs/2026-11-03-visionflow-requirements-architecture-design.md)

## Global Constraints

- “Otomobil, otobüs, kamyon, motosiklet sınıflarının korunması.”
- “Python 3.11+, proje `.venv` ortamı ve mevcut pinler korunur.”
- “İşleme yereldir. Veri gönderimi eklenmez.”
- “Kod değişiklikleri TDD, hızlı çevrimdışı testler, ruff ve ilgili JS/tarayıcı kontrolleriyle yapılır.”
- “Commit/push kullanıcıya aittir.” Git add/stash/reset/branch işlemleri de AGENTS.md uyarınca yasaktır; worktree oluşturulmaz.
- Aynı kamera/kaynak grubunun train/val/test ayrımı bozulmaz. Veri, ağırlık ve çalışma çıktısı repo dışında tutulur.
- Kabul: count error ≤0.10; genel precision/recall ≥0.90; her sınıfta precision/recall ≥0.85; dört sınıflı macro-F1 ≥0.90; kapsam ≥%90. Veri yeterliliği: her sınıfta ≥50 test geçişi, toplam ≥3 kamera grubu, sınıf başına ≥2 grup.
- Gerçek zaman/FPS alt sınırı yok; hız ve tepe RAM/VRAM ölçümü var. UA-DETRAC bütün araç kapsamı tanı raporudur, dört sınıflı kabul değildir.
- Şu an yalnızca plan yazıldı. AGENTS.md rolleri korunur: Claude uygulayıcı, Codex değerlendirici. Codex ancak kullanıcının açık uygulama talebiyle kod yazar.

## Review Focus

1. İlk veya ikinci videonun kayıt yazımı başarısız: kaynaklar tekrar gönderilebilir, kuyruksuz hayalet iş yok — A1.
2. Son durum yazımı başarısız veya silme yarıda kalmış: yeniden başlatmada doğru erişim/kurtarma — A2–A3.
3. Aynı kamera iki split'te, eksik sınıf veya başarısız sekans: kabul sonucu PASS olamaz — B1/B3.
4. Aynı anda farklı araçlar geçiyor veya aynı araç iki kimlik alıyor: zaman yakınlığı sahte doğru eşleşme yaratamaz — B2.
5. Özel modelde 0–3 sınıf kimlikleri: eski COCO 2/3/5/7 eşlemesi uygulanamaz; rastgele model yolu kabul edilemez — B4.

## Alt planlar ve sıra

| Plan | Bağımsız teslim | Başlangıç koşulu |
|---|---|---|
| [A — İş ve dosya güvenilirliği](2026-11-03-visionflow-reliability.md) | Hata durumlarında kurtarılabilir çalışan uygulama | Plan uygulama yetkisi |
| [B — Veri ve değerlendirme](2026-11-03-visionflow-evaluation.md) | Dört sınıflı ölçüm araçları ve tekrarlanabilir başlangıç raporu | Yazılım bölümü hemen; gerçek ölçüm için onaylı veri/ağırlık |
| C — Koşullu fine-tuning | Gerekçelendirilmiş, karşılaştırılmış model | B6 hata analizi ve doğrulama sonucu; henüz eğitim planı/koşusu yok |

Önerilen sıra A1–A4 → B1–B6. Etiketleme, yazılım çalışmalarından bağımsız ekip tarafından yürüyebilir. Ortak jobs/api/tracking dosyalarında eşzamanlı ajan değişikliği yapılmaz.

## Dosya haritası

| Dosya/grup | Sorumluluk | Sahip görev |
|---|---|---|
| jobs.py, api.py, tests/test_jobs.py, tests/test_api.py | Toplu gönderim ve yaşam döngüsü | A1–A3 |
| Yeni src/visionflow/job_storage.py | Tamamlanma işareti ve silme günlüğü | A2–A3 |
| paths.py, start.ps1, tests/test_paths.py | Veri kökü/kurulum sınırları | A3/A4 |
| web/, config.py, tests/test_web.py | Deneysel güvenilirlik açıklaması, akış doğrulaması | A4 |
| Yeni eval/dataset.py, eval/events.py | Manifest, referans olay/iz şeması | B1–B2 |
| Yeni eval/matching.py, eval/metrics.py | Bağımsız eşleştirme ve kabul hesabı | B2–B3 |
| eval/ground_truth.py, eval/evaluate.py | UA-DETRAC adaptörü, yeni değerlendirme CLI'si | B1/B3/B5 |
| Yeni src/visionflow/model_registry.py | Yerel model kaydı ve sınıf eşleme | B4 |
| Yeni src/visionflow/provenance.py, eval/experiments.py | Deney kimliği, ayarlar, zaman ve kaynak ölçümü | B5 |
| Yeni docs/data-labeling.md, docs/evaluation-protocol.md, docs/validation/ | Veri kılavuzu, protokol ve gerçek ölçüm raporları | B1/B6 |

## Ortak uygulama ve doğrulama kuralları

Her kod görevi önce yeni davranışı gösteren başarısız testle başlar, minimal değişiklikle biter. Aşağıdaki tam kontrol, alt plan tamamlanınca çalıştırılır; ara görevler ilgili test modüllerini çalıştırır. Beklenen sonuçlar plan beklentisidir, gerçekleşmiş sonuç değildir.

```powershell
$taskTemp = Join-Path $env:TEMP ('visionflow-plan-' + [guid]::NewGuid().ToString('N'))
.venv\Scripts\python -m pytest -q --cov=visionflow --cov-fail-under=90 --basetemp $taskTemp
.venv\Scripts\python -m ruff check src tests eval
node --check web/app.js
node --check web/i18n.js
git diff --check
```

Beklenen: hızlı testlerde sıfır hata, kapsam ≥%90, ruff temiz, JS/diff çıkış 0. Slow test ayrı, gerçek veri/ağırlıkla yetkilendirilmiş koşudur. Her komutun çıkış kodu ayrı kontrol edilir; son komutun başarılı olması önceki hatayı örtmez.

Her görev sonunda uygulayıcı ilgili değişikliği gözden geçirir, gözlenen komut sonuçlarını LATEST.md'ye yazar; STATUS.md yalnızca görev sonu/handoff'ta güncellenir. Kullanıcı değişiklikleri elle commit eder. Var olan dosyalara uygulama izni kapsamı açık değilse ilk kod değişikliğinden önce netleştirilir; tasarım onayı kod yazma talebi sayılmaz.

## Task C — Eğitim karar kapısı ve son teslim

**Files:** Create `docs/validation/training-decision.md`; eğitim gerekiyorsa Create `docs/superpowers/plans/<karar-tarihi>-visionflow-finetuning.md`. Gerçek eğitim çıktıları repo dışı deney kökünde.

**Interfaces:** Consumes B6 `baseline.json` ve `error-analysis.json`, B1 manifesti, B4 ModelSpec ve B5 RunMetadata. Produces gerekçeli `train_required: bool`, hedef sınıf/koşul, eğitim verisi ve bütçe ya da hazır modelle devam kararı.

- [ ] B6 raporunda dedektör hatalarını takip/sayım hatalarından ayır; eğitim ihtiyacını yalnızca ilkine bağla. Veri yetersizse önce veri açığını kapat, kabul metriklerini düşürme.
- [ ] Eğitim gerekli ise doğrulamada seçilen hazır ağırlığı başlangıç al; dört sınıfın tamamını içeren train verisi ve yalnızca val model seçimi şartıyla ayrı eğitim planı yaz. Donanım, örnek sayısı, epoch/early stopping, augmentation ve süre bütçesi gerçek pilot sonuçlarıyla belirlenir; bunlar bu belgede uydurulmaz.
- [ ] Eğitime açık yetki olmadan ağırlık/veri indirme, bağımlılık kurma veya eğitim başlatma. Eğitilen aday için B4 kayıt doğrulamasını, B5 deney kaydını ve B3 kabul hesabını kullan.
- [ ] Adayları val üzerinde kesinleştir; aynı donanımda üç tekrar medyanını karşılaştır. Fine-tuned model için her sınıf F1 gerilemesi ≤0.02 ve tüm mutlak eşikler şartını kontrol et. Eşikleri sağlayanlar arasında uçtan uca en hızlıyı seç; %5'ten küçük süre farkında daha düşük tepe bellek tercih et (%5 bu planın uygulama kararıdır).
- [ ] Seçim ve ayarlar kilitlendikten sonra bağımsız test açılır. Adayların son test karşılaştırması raporlanır; test sonucuyla tekrar model seçimi/ayar yapılmaz. Eşik sağlanmazsa başarısızlık olarak kaydedilir ve yeni geliştirme turu için yeni test ayrılır.
- [ ] Temiz Windows makinesinde yükle/çizgi/sayım/video/CSV/yeniden başlat/silme zincirini doğrula. Linux kontrolünü yap veya açıkça UNVERIFIED olarak raporla. Telemetri kapalı, çalışma çevrimdışı, veri kökü doğru olmalı.
- [ ] README, requirements, PLAN ve STATUS belgelerini gerçek sonuçlarla eşitle; dört sınıf ve tanısal UA-DETRAC ayrımını koru. Kaynak video/adil kullanım izinlerini rapora ekle; ağırlık ve kullanıcı verisini commit kapsamına alma.

## Tasarım kapsamının izlenmesi

| Tasarım bölümü | Uygulama kanıtı |
|---|---|
| G01–G02, G04 | Mevcut testler + A3/A4 ve B1 geçersiz geometri |
| G03, G05 | B4 model/sınıf kaydı, B5 provenance, B6 gerçek ölçüm |
| G06, G12 | A1–A3 yazma/kurtarma/silme testleri |
| G07–G10 | Mevcut özet/çıktı testleri + A4 iki dil/tarayıcı akışı |
| G11, veri ve kabul | B1–B3 ve B6 |
| Deney tekrarı ve performans | B5–B6 |
| Koşullu eğitim, kurulum ve son teslim | C |

## Planın kontrol durumu

2026-11-03 öz incelemesi: G01–G12 kapsam tablosuna eşlendi; yeni arayüz isimleri alt planlar arasında kontrol edildi; beş Review Focus ilgili görev testlerine bağlandı. Batch kurtarmasında journal durumu ve insan eşleştirmesinde confirmed_unmatched arayüzü netleştirildi. Pilot ve eğitim deneyleri veri bekleyen görevlerdir; tamamlanmış gibi işaretlenmez. Mevcut uygulama ve model başarısı bu belgeyle değiştirilmiş veya doğrulanmış sayılmaz.
