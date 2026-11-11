# İnsan doğrulama arayüzü uygulama planı

> **Uygulayıcı notu:** Bu plan `superpowers:executing-plans` ile, görev görev ve TDD
> sırasıyla uygulanacaktır. `AGENTS.md` gereği ajanlar git işlemi yapmaz; kullanıcı
> değişiklikleri gözden geçirip kendisi commit eder.

**Amaç:** Yerel VisionFlow uygulamasına, sabit kameralı videolarda çizgi geçişlerini
iki bağımsız insan turuyla etiketleyen, uyuşmazlıkları çözen ve mevcut değerlendirme
kodunun okuyabildiği referans JSON üreten kalıcı bir Doğrulama çalışma alanı eklemek.

**Mimari:** Yeni `validation.py` saf Python durum/depolama katmanı olur. FastAPI,
doğrulanmış video kimliklerinden kaynak videoyu kendi veri köküne kopyalar ve bu katmanı
`/api/validation` altında sunar. Ayrı `validation.html`/`validation.js` sayfası videoyu,
dondurulmuş çizgiyi, olay girişini ve çözüm ekranını kullanır; normal sayım sayfası
değişmeden kalır. Kalıcı dosyalar `%LOCALAPPDATA%\\visionflow\\validation\\<id>` altında
atomik JSON olarak bulunur.

**Teknoloji:** Python 3.11, FastAPI, OpenCV, mevcut düz JavaScript/CSS; yeni bağımlılık,
ağ çağrısı, kullanıcı hesabı veya bulut servisi yoktur.

**Bağlayıcı tasarım:**
- Birincil ve inceleme turu birbirinden kördür; API ikinci tur gönderilmeden karşı
  tarafın olaylarını döndürmez.
- Çizgi ilk olay kaydından sonra değişmez. Her rol kendi turunu göndermeden önce
  düzenler/siler; her değişiklik denetim geçmişindedir. Gönderilmiş tur salt okunurdur.
- Geçerli olayda geçiş karesi, sınıf (`car`, `bus`, `truck`, `motorcycle`), yön ve tek
  piksel `xyxy` kutu zorunludur. `ambiguous`/`ignored` olayları neden ister ve finale
  sayım olayı olarak girmez.
- Her eşleşmeyen veya uyuşmayan olay çözüm bekler. Proje sahibi birincil, inceleme,
  yeni ortak olay veya dışlama kararından birini ve zorunlu notu kaydeder.
- Kimlikler 32 küçük-hex karakterdir; rol takma adları yerel iz içindir, kimlik doğrulama
  güvenliği değildir. Sunucu her dosya yolunu kendi validation kökü içinde çözer.

## Görev 1: Saf doğrulama deposu ve yaşam döngüsü

**Dosyalar:**
- Oluştur: `src/visionflow/validation.py`
- Oluştur: `tests/test_validation.py`
- Değiştir: `src/visionflow/paths.py`

1. Önce `tests/test_validation.py` içinde başarısız testler yazın: proje oluşturma
   kaynak dosya özeti/hash'i ve iki farklı rolü kaydeder; çizgi 0--1 aralığında
   doğrulanır; ilk olaydan sonra çizgi değiştirilemez; iki rolün taslakları ayrıdır;
   gönderilmiş tur değiştirilemez.
2. Şu komutla kırmızı sonucu doğrulayın:
   `.venv\\Scripts\\python -m pytest tests/test_validation.py -q`
3. `paths.validation_dir()` ekleyin. `validation.py` içinde yalnızca standart kütüphane
   ve core veri tiplerini kullanarak `ValidationStore` oluşturun: 32-hex proje kimliği,
   `project.json`, `annotations/primary.json`, `annotations/reviewer.json`,
   `adjudication.json` ve `reference-events.json` adları; `os.replace` ile atomik JSON
   yazma; `paths.resolve_within` ile dosya kapsamı denetimi; SHA-256 kaynak özeti.
4. Proje durumlarını `draft -> adjudication -> finalized` olarak açık enum/sabitlerle
   uygulayın. Tur nesnesinde `draft|submitted`, revision ve append-only denetim kaydı
   tutun. Roller proje oluşturulurken verilen benzersiz yerel takma adla doğrulansın.
5. Olay şemasını tek bir doğrulama noktasında uygulayın: 0-tabanlı `frame`, tam
   `time_s == frame / fps`, sınıf/yön, geçerli `xyxy` kutu (video sınırında, x1<x2,
   y1<y2), benzersiz olay kimliği ve durum/neden kuralları. Aynı yön için 0,6 saniyelik
   yakın olaylara yalnızca uyarı bilgisi üretin; hiçbir kaydı otomatik silmeyin.
6. Testleri yeşile getirin; ayrıca bozuk JSON, geçersiz kimlik, kök-dışı yol ve eksik
   kutunun hata verdiği; silmenin geçmişi koruduğu; atomik yazının geçici dosya
   bırakmadığı örnekleri ekleyin.

## Görev 2: Kör karşılaştırma, çözüm ve EvalEvent dışa aktarımı

**Dosyalar:**
- Değiştir: `src/visionflow/validation.py`
- Değiştir: `tests/test_validation.py`
- Değiştir: `eval/events.py` (yalnızca gerçek şema uyumsuzluğu testte ortaya çıkarsa)

1. Başarısız testlerle iki submitted turdan önce karşılaştırma alınamadığını; aynı yön
   ve en çok 0,6 sn farkın aday eşleşme olduğunu; sınıf farkı, yön farkı ve tek-tur
   olaylarının çözüm beklediğini tanımlayın.
2. Kırmızı testi çalıştırın:
   `.venv\\Scripts\\python -m pytest tests/test_validation.py -q`
3. `ValidationStore.comparison()` ile deterministik aday/eşleşmeyen grupları üretin.
   Eşleşme kararı otomatik kabul değildir: tüm gruplar bir çözüm kaydı almalıdır.
4. `resolve()` metodunu yalnızca `adjudication` durumunda çalışacak biçimde ekleyin.
   `primary`, `reviewer`, `combined`, `excluded` seçeneklerini, çözüm yapan yerel adı,
   zorunlu notu, revision'ı ve önceki kararların denetim geçmişini kaydedin.
5. Ancak bütün gruplar çözüldüğünde `finalize()` çalışsın. `excluded`, `ambiguous` ve
   `ignored` olaylarını final sayım referansına koymayın; geçerli çözümlerden şema
   sürümü, reviewer, reviewed_at, `gt:` olay kimliği, frame/time/class/direction ve
   zorunlu kutu örnekleri içeren JSON üretin. SHA-256 ile kaynak, tur ve çözüm
   bağlantılarını metaveride saklayın.
6. `eval.events.load_reference_events` ile üretilen dosyayı gerçekten yükleyen test
   ekleyin. Çözümsüz grup, eksik not, geçersiz birleşik kutu veya final sonrası yazma
   denemelerinin reddedildiğini doğrulayın.

## Görev 3: Validation API'si ve güvenli video/kare sunumu

**Dosyalar:**
- Değiştir: `src/visionflow/api.py`
- Değiştir: `tests/test_api.py`
- Değiştir: `tests/test_web.py`

1. Önce API testleri yazın: yüklenmiş geçerli bir video kimliğinden proje oluşturma;
   video kaynağının validation köküne kopyalanması; proje/meta, kaynak video ve seçili
   JPEG kare okuma; çizgi/taslak/gönderme/karşılaştırma/çözüm/final/indirme uçları.
   Test videoları `tests/fakes.py` ile küçük ve çevrimdışı olsun.
2. Körlük için özellikle başarısız bir test yazın: iki tur da `submitted` olmadan
   reviewer yanıtında primary olayları, olay sayısı veya notu görünmemelidir.
3. Kırmızı testi çalıştırın:
   `.venv\\Scripts\\python -m pytest tests/test_api.py tests/test_web.py -q`
4. `api.py` içine `/api/validation` route grubunu ekleyin. Pydantic istek modelleri
   serbest alan kabul etmesin; mevcut `_check_id` ve `_parse_line` kurallarını yeniden
   kullanın. Video kimliği önce mevcut uploads kökü içinde bulunmalı; kaynak kopyası
   tamamlanmadan proje metaverisi yazılmamalıdır.
5. Kaynak video için `FileResponse`, seçili frame için OpenCV ile JPEG `Response`
   döndürün. Kare numarasını fps/süre sınırında doğrulayın; bozuk ya da kaynak-dışı
   dosyada yerelleştirilmiş 4xx hata üretin. `project_id`/rol/aktör hileleri, sunulmuş
   turun değiştirilmesi ve dondurulmuş çizgi için 400/403/409 testlerini ekleyin.
6. İndirme endpoint'i yalnızca finalized `reference-events.json` dosyasını sunmalıdır.
   Başarılı API testlerinde kaynak hash ve dışa aktarılan JSON'un `load_reference_events`
   uyumluluğunu da doğrulayın.

## Görev 4: Ayrı olay-odaklı doğrulama web arayüzü

**Dosyalar:**
- Oluştur: `web/validation.html`
- Oluştur: `web/validation.js`
- Değiştir: `web/index.html`
- Değiştir: `web/style.css`
- Değiştir: `web/i18n.js`
- Değiştir: `tests/test_web.py`

1. Önce statik arayüz testlerini ekleyin: `/validation` sayfası ve tüm yeni statik
   dosyalar servis edilir; `validation.html` içindeki her `data-i18n` anahtarı iki
   dilde vardır; `validation.js` içindeki her `t()` anahtarı vardır; sunucu verisini
   yazan kod `innerHTML` kullanmaz.
2. Kırmızı testleri çalıştırın:
   `.venv\\Scripts\\python -m pytest tests/test_web.py -q`
3. `GET /validation` sayfasını sunun ve normal ana sayfaya yalnızca bir
   “Doğrulama / Validation” geçiş bağlantısı ekleyin. Normal yükleme-sayım-iş akışına
   işlevsel değişiklik yapmayın.
4. `validation.html`i üç bölmeli kurun: solda video ve SVG çizgi katmanı; sağda sınıf,
   yön, durum/neden, kutu çizme ve kaydetme formu; altta olay listesi/durum rozeti/dar
   zaman çizelgesi. Yeni proje oluşturma için video yükleme ile iki yerel takma ad
   alanını açıkça gösterin. Çizgi dondurulmadan olay kaydı etkinleşmesin.
5. `validation.js`te video zamanı ile 0-tabanlı kareyi fps üzerinden hesaplayın; ileri/
   geri kare düğmeleri ve klavye kısayolları ekleyin. Video üstü canvas/SVG sürükleme ile
   piksel `xyxy` kutu alın, koordinatları formda görünür kılın, geçersiz kutuyu istemci
   tarafında da engelleyin. Tüm sunucu metinleri `textContent` ile yerleştirilsin.
6. Rolün yalnızca kendi taslağını görmesini sağlayın. İki tur submitted olduğunda ayrı
   çözüm ekranında her grubu iki sütunla gösterin; dört çözüm seçeneği ve zorunlu not
   olmadan kaydetme/final düğmesi çalışmasın. Finalde indirme bağlantısı ve hash özeti
   gösterin.
7. Mevcut TR/EN anahtar kümelerini tam eşit tutun; dar ekran, klavye odağı ve hata
   mesajları için CSS ekleyin. `node --check web/validation.js`i çalıştırın.

## Görev 5: Kullanım protokolü, uçtan uca kontrol ve kapanış raporu

**Dosyalar:**
- Değiştir: `README.md`
- Değiştir: `docs/validation/data-pilot.md`
- Oluştur: `docs/validation/interface-checklist.md`
- Değiştir: `docs/STATUS.md` (yalnızca görev tamamlanınca)
- Değiştir: `docs/reports/LATEST.md` (yalnızca görev tamamlanınca)

1. `README.md`e normal sayım ile doğrulama alanının farkını, iki kişinin neden bağımsız
   etiketleme yaptığını, yerel takma adların güvenlik hesabı olmadığını ve referans
   JSON'un eval komutuna nasıl verileceğini kısa biçimde ekleyin.
2. `data-pilot.md`e insan referansının kabul şartlarını ekleyin: her sınıf için en az
   50 geçiş, iki kamera grubu, ikinci göz kontrolü ve çözümsüz olay yoksa bile destek
   düşükse sonuç `INCOMPLETE` kalır.
3. `interface-checklist.md`e gerçek tarayıcı için kanıtlanabilir zinciri yazın:
   video yükle → çizgiyi dondur → birincil kayıt/gönder → bağımsız reviewer kayıt/
   gönder → reviewer körlüğünü kontrol et → tüm uyuşmazlıkları çöz → JSON indir →
   `python -m eval.evaluate` ile şema okumasını kontrol et. Gerçek bir ikinci kişi ve
   gerçek video sağlanmadıysa bunu açıkça `UNVERIFIED` bırakın.
4. Tam otomatik doğrulamayı çalıştırın:
   `.venv\\Scripts\\python -m pytest -q --cov=visionflow --cov-fail-under=90 --basetemp <temp>`
   `.venv\\Scripts\\python -m ruff check src tests eval`
   `node --check web/app.js`
   `node --check web/validation.js`
   `node --check web/i18n.js`
   `git diff --check`
5. Yalnızca gerçek çıktıları `docs/STATUS.md` ve en fazla 25 satırlık
   `docs/reports/LATEST.md`ye yazın. Gerçek tarayıcı/ikinci kişi/UA-DETRAC kabulünü
   yapılmadıysa başarılı diye belirtmeyin. Kullanıcıya commit önermesi verin; git
   komutu çalıştırmayın.

## Uygulama sonrası inceleme odağı

1. API, iki tur tamamlanmadan hiçbir karşı taraf olayı veya dolaylı olay sayısı
   sızdırmıyor mu?
2. Dondurulmuş çizgi ya da submitted tur değiştirilemez mi; silme/düzenleme geçmişi
   gerçekten korunuyor mu?
3. Kimlik, rol, frame ve kutu doğrulaması kök dışı dosya erişimini veya hatalı referans
   üretimini engelliyor mu?
4. Çözümsüz/ambiguous/ignored olaylar final toplamına sızmadan finalizasyon engelleniyor
   mu?
5. Referans JSON gerçek `load_reference_events` ile okunuyor mu; normal sayım arayüzü
   ve mevcut testler gerilemeden çalışıyor mu?

