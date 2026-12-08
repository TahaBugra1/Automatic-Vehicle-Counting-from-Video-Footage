> **Guncel teslim plani:** [../PLAN.md](../PLAN.md) - 10 Aralik2026 09.15. Asagidaki yol haritasi tarihsel kayittir; guncel takvim ve oncelikler kok PLAN.md dosyasindadir.

> Güncelleme 2026-12-07: bisiklet beşinci sayılan sınıftır. Eski kabul ifadeleri yerine güncel docs/evaluation-protocol.md ve 2026-12-07-five-class-design.md kullanılır.

# PLAN

Yol haritası: MVP'nin nasıl "bitmiş" sayılacağı ve sonrası. Güncelleme: 2026-10-29.
Bu belge yalnızca **gelecek** içindir. Ne yapılacak: `docs/requirements.md`. Şu an nerede: `docs/STATUS.md`. MVP uygulama planı (tamamlandı): `docs/superpowers/plans/2026-10-28-vehicle-counting.md`.
Takvim/teslim tarihi verilmedi; aşamalar tarihsiz, sıralıdır. Kararı gereken noktalar en altta.

## MVP durumu
Kod olarak tamam (FR-1…FR-18, 189 test, kapsam %95), **doğrulanmış değil**. MVP, aşağıdaki çıkış koşulları sağlanınca "bitti" sayılır.

## Aşama 1: MVP doğrulama (çıkış koşulları)
Hepsi sağlanmadan MVP "bitti" denmez. Her madde ölçülebilir kanıtla kapanır (komut çıktısı ya da rapor).

| # | Koşul | Kanıt | Kim |
|---|---|---|---|
| 1.1 | Bekleyen değişiklikler commit edildi | `git status` temiz | Kullanıcı |
| 1.2 | Gerçek YOLO + ByteTrack ile kısa bir videoda uçtan uca çalıştı (yükle, çiz, say, video + CSV indir) | README "Bilinen sınırlamalar" adımları, ekran/çıktı | Kullanıcı (+ Claude yorumlar) |
| 1.3 | GPU kullanılıyor (CUDA'lı PyTorch) ya da CPU kararı yazıldı | `torch.cuda.is_available()` çıktısı | Kullanıcı |
| 1.4 | UA-DETRAC XML şeması gerçek veriyle doğrulandı (1 tabanlı kare no, piksel kutu, yok sayılan bölge) | `eval` testleri gerçek bir diziyle | Kullanıcı verir, Claude uyarlar |
| 1.5 | Eğitim dizilerinde `yolo11n/s/m` karşılaştırıldı, çizgiler `lines.json`'a yazılıp **donduruldu** | `eval.evaluate` raporu (CSV) | Claude + Kullanıcı |
| 1.6 | Test dizilerinde toplam sayım hatası ≤ %10 (NFR-1); sağlanmıyorsa hedef gerekçeyle gözden geçirildi | ALL satırı `relative_error` | Claude |
| 1.7 | FPS ölçüldü, NFR-2 hedefi sayıya bağlandı, varsayılan model ölçüme göre seçildi | rapor `median_fps` | Claude |
| 1.8 | Rozet ve şüpheli geçiş eşikleri ölçümle ayarlandı (yer tutucu değerler değişti) | `config/reliability.json`, `FlagConfig` | Claude |
| 1.9 | Temiz bir makinede `start.ps1` ile kurulum denendi | kısa not | Kullanıcı |
| 1.10 | NFR-5 (Linux): ya denendi ya da MVP'de "Windows doğrulandı, Linux beklenen" diye gereksinim güncellendi | karar notu | Kullanıcı karar verir |

## Aşama 2: Yeniden tasarım (1. aşamayla paralel yürüyebilir)
Kullanıcı mevcut arayüz tasarımını beğenmedi.
- Brainstorming + mockup (görsel eşlikçi), sonra `web/` yeniden yazımı.
- Sabit kalanlar: API sözleşmesi, `result.json` şeması, i18n (tr/en aynı anahtarlar), `textContent` kuralı.
- Çıkış: yeni tasarım onaylandı; tarayıcıda (Playwright) uçtan uca doğrulandı (yenilemede işler geri gelir, çizgi düzenleme, sonuç kartı, silme, TR/EN, dar ekran).
- Bağımlılık: yok (sunucuya dokunmaz).

## Aşama 3: MVP sonrası özellikler (sıra taslak, kullanıcı onayıyla değişir)
Kaynak: `docs/requirements.md` "Sonraki sürüme bırakılanlar".
1. Arayüzde doğruluk karşılaştırma ekranı (FR-14 arayüze taşınır) — 1. aşama ölçümlerine bağlı.
2. Motosiklet için küçük kendi-video doğrulaması (UA-DETRAC'ta etiket yok).
3. Birden fazla sayım çizgisi.
5. Canlı kamera akışı (en büyük mimari değişiklik, en sona).
6. Kullanıcı hesabı ve yetkilendirme (şu an gerekçe yok).

## Teknik borç (ertelenen küçük sorunlar)
Tam liste: `docs/STATUS.md` "Bilinen sorunlar". Aşama 1 sırasında çıkan hataları önce kapat; geri kalanı Aşama 2/3 arasında topla. Öne çıkanlar: silme sırasında nadir yarım iş, `start.ps1` boş özet dosyası hatası, arayüz küçük kusurları, uzun videolarda RAM büyümesi.

## Roller
Claude = ana geliştirici, Codex = bağımsız değerlendirici (`AGENTS.md`). Önemli değişikliklerden sonra Codex yalnızca değişen kapsamı yeniden değerlendirir (`docs/reports/REVIEW.md`).

## Açık kararlar (kullanıcıdan)
- Teslim takvimi / haftalık hedefler var mı? (varsa aşamalar tarihlere bağlanır)
- Aşama 1 mi Aşama 2 mi önce? (öneri: paralel; doğruluk ölçümü kullanıcı verisi gerektirir, tasarım gerektirmez)
- NFR-5 Linux: MVP'de doğrulanacak mı?
- Diğer iki ekip üyesinin donanımı (NFR-2 hedefi için), şimdilik kapsam dışı.
- Depo OneDrive altında: ağır kullanımda ASCII ve senkronsuz bir klasöre taşınsın mı?
