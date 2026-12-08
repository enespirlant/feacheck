# LinkedIn "Projeler" bölümü

**Proje adı:** feacheck: Ansys Mechanical için otomatik FEA sonuç doğrulama aracı

**Bağlantı:** https://github.com/enespirlant/feacheck

**Beceriler:** Ansys Mechanical · Sonlu Elemanlar Analizi (FEA) · Python · Mukavemet · Doğrulama ve Geçerleme (V&V)

**Medya (bu sırayla):**

1. `docs/gorseller/sekil2_kor_dogrulama.png`: Kör doğrulama: 22 tam çözümde ham tepe ile feacheck değeri
2. `docs/gorseller/sekil1_tekillik.png`: Tekillik ile gerçek gerilme yığılmasının ayrımı
3. `docs/gorseller/3_rapor.png`: Aracın ürettiği doğrulama raporu

**Açıklama:**

---

Ansys Mechanical'da bir analiz bittiğinde renkli haritadaki en büyük gerilmenin ne kadar güvenilir olduğu çoğu zaman belli değil. Keskin bir köşe ya da sabit mesnet kenarı sayısal bir tekillik oluşturuyorsa mesh inceldikçe değer büyümeye devam ediyor ve tasarımda hangi sayının kullanılacağı belirsiz kalıyor. feacheck'i bu soruyu tek parça, doğrusal statik mukavemet analizleri için cevaplamak üzere geliştirdim. Araç modele dokunmadan otomatik bir mesh serisi çözüyor, sonuçları karşılaştırıyor ve tek sayfalık bir doğrulama raporu üretiyor.

Raporda en büyük gerilmenin gerçek bir yığılma mı yoksa tekillik mi olduğu, mesh kaynaklı belirsizliğin yüzdesi ve tasarımda kullanılabilecek değerin hangi güven düzeyiyle verildiği yer alıyor. Belirsizlik üç ayrı yöntemle hesaplanıyor: GCI (Celik 2008), en küçük kareler (Eça ve Hoekstra 2014) ve Zienkiewicz–Zhu enerji normu. Tepe değer mesnedin etki bölgesine düşüyorsa araç bunu belirtip bölge dışındaki değeri raporluyor. Eksik mesnet, rijit cisim hareketi ve varsayılan malzeme gibi kurulum hataları da ayrıca kontrol ediliyor.

Aracı tam çözümü bilinen problemlerle test ettim. 13 kalibrasyon vakasının 13'ünde bildirilen belirsizlik aralığı gerçek hatayı kapsadı. Sonuçlara bakmadan önceden tanımladığım 22 kör vakada (Lamé kalın cidarlı silindir, Saint-Venant burulması, Golovin eğri çubuğu ve benzerleri) renkli haritadaki ham tepe değer tam çözümden %71'e kadar saptı; aracın raporladığı değer ise 20 vakada %1 içinde kaldı, en büyük sapma %2,1 oldu. 10 referans problemin 9'u tolerans içinde çıktı. İnternetten aldığım 13 gerçek parçada araç yanlış bir sonuca "güvenilir" demedi.

Python ve IronPython ile yazdım. Doğrulama setinin tamamı arayüz açılmadan tek komutla yeniden çalıştırılabiliyor ve 200 birim testiyle korunuyor. Kod MIT lisansıyla GitHub'da açık.
