# Reporting Integration Design

Approved by user on 2026-12-04.

VISIONFLOW RAPORLAMA ENTEGRASYONU - TASARIM TASLAGI
Tarih: 2026-12-04

Amac
Mevcut sonuclari anlasilir, indirilebilir ve yerel calisan bir raporda sunmak.
Harici repodan kod kopyalamak yerine mevcut FastAPI / JavaScript mimarisinde uygulamak.

Onay icin onerilen kapsam
1. Sonuc kartina HTML rapor indir dugmesi.
   Rapor: video/model/cozunurluk/sure, sayim cizgisi, yon ve sinif toplamlari,
   dakikalik yon ve sinif dagilimlari, supheli gecisler ve gecis tablosu.
   Grafikler raporun icinde bulunacak; ag veya CDN gerekmeyecek.
   TR/EN dil secimini izleyip dosyayi yazdirmaya uygun duzenleyecek.
2. Mevcut dakikalik yon grafigini koruyup sinifa gore dakikalik dagilim eklemek.
   Kaynak, sayilmis gecis olaylari olacak; tum tespitler bu toplama eklenmeyecek.
3. Takip kimligi sayisi ve cizgiden gecen arac sayisini ayri gostermek.
   Birincinin benzersiz fiziksel arac sayisi olmadigi aciklanacak.
   Tum gorulen takip kimlikleri sayilacak; ikinci deger mevcut kesin gecis sayaci olacak.
   Bu metrik icin yeni analiz gerekir; eski sonuclarda mevcut degil yazilacak.

Teknik sinirlar
- Sayac, takip, model, sinif oylamasi ve guven esikleri bu kapsamda degismeyecek.
- Mevcut sonuc kaydina geriye uyumlu istege bagli yeni alanlar eklenecek.
- Eski kayitlarda bulunmayan veriler sifir diye gosterilmeyecek.
- HTML rapor dogrulanmis mevcut tamamlanmis is ciktilarindan istekte olusturulacak;
  boylece mevcut dort dosyali tamamlanma/imza sozlesmesi degistirilmeyecek.
- Mevcut indirilen CSV'den eski islerin gecis tablosu okunabilecek;
  eski isler icin modeller tekrar calistirilmayacak.
- Dosya adlari/etiketler HTML icin kacirilacak; dosya yollarina job_id denetimi uygulanacak.
- Harici repo lisansi net olmadigi icin kaynak kodu veya sablonlari kopyalanmayacak.

Dogrulama
Bos sonuc, dakika siniri, dort sinif toplamlarinin tutarliligi, gecis tablosu,
HTML kacis, TR/EN, eski sonuc uyumu ve tamamlanmis is indirme denetimi.
Arayuz gorunumu ve indirilen HTML incelenecek; proje kurallarindaki tam test ve lint calistirilacak.

Kaldigimiz ise donus
Entegrasyon tamamlandiginda kamyon sinifi hatalarinin cozumune donulecek.
Etiket secme denemeleri uretime alinmayacak.
Bu taslak uygulama kodunda degisiklik yapildigi anlamina gelmez.

