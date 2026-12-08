# LinkedIn paylaşımı (ileride kullanmak için taslak; şimdilik yalnız Projeler bölümü, bkz. LINKEDIN_PROJE.md)

**Görseller (bu sırayla ekle):**

1. `docs/gorseller/sekil2_kor_dogrulama.png`: 22 kör testte ham tepe ile feacheck değeri (kapak görseli)
2. `docs/gorseller/sekil1_tekillik.png`: sahte tepe ile gerçek gerilme ayrımı
3. `docs/gorseller/3_rapor.png`: aracın verdiği tek sayfalık rapor
4. `docs/gorseller/panel.png`: tüm koşuların paneli (isteğe bağlı)

---

Ansys'te analizi çözdün, ekranda kırmızı bir tepe var. O sayıya güvenip parçayı onaylar mısın?

Çoğu zaman güvenmemen gerekir. Kendi kör testlerimde renkli haritadaki en büyük gerilme, tam çözümü bilinen
parçalarda gerçek değerden %71'e kadar yüksek çıktı. Sebep çoğunlukla fizik değil, sayısal: mesnet kenarındaki
tekillik, keskin köşe, yetersiz mesh. Mesh'i inceltirsen değer durmadan artıyor; inceltmezsen hatayı görmüyorsun.

Bu soruyu otomatik cevaplayan bir araç geliştirdim: **feacheck**.

**Ne yapıyor?**
Ansys Mechanical'da modeli her zamanki gibi kuruyorsun ve tek düğmeye basıyorsun. Araç modele dokunmadan bir
mesh serisi çözüyor ve tek sayfalık bir rapor veriyor:

• Tepe gerçek bir gerilme yığılması mı, yoksa sayısal bir yapay sonuç (tekillik) mu?
• Sonucun mesh kaynaklı belirsizliği yüzde kaç? Üç bağımsız yöntemle ölçülüyor: GCI (Celik 2008), en küçük
kareler (Eça & Hoekstra 2014) ve Zienkiewicz–Zhu enerji normu.
• Tasarımda hangi değeri kullanmalısın, güven düzeyi ne? Tepe mesnedin etki bölgesindeyse bunu söylüyor ve
bölge dışındaki değeri veriyor.
• Kurulumda hata var mı? Eksik mesnet, rijit cisim hareketi, varsayılan malzeme, kalınlık boyunca tek eleman.
• Sonucu el hesabıyla karşılaştırıyor: Lamé, Roark, Peterson.

**Ne kadar doğru?**
Bir doğrulama aracını da doğrulamak gerekiyor; işin çoğu burada geçti.
• Tam çözümü bilinen 13 vakada bildirdiği belirsizlik gerçek hatayı 13'ünde de kapsıyor.
• Kuralları ayarladıktan sonra, sonuçlara bakmadan üç kör set tanımladım: 22 parça. Elips ve üçgen kesit
burulması, eğri çubuk, birleşik eğilme ve burulma var. Aracın verdiği değer 22 vakanın 20'sinde tam çözüme %1
içinde, en kötü durumda %2,1.
• 10 referans problemin 9'u toleransın içinde. Onuncusunda (mil omzu) Peterson eğrisiyle %13,7 fark var; kaynağını
kesinleştiremedim ve raporda öyle yazıyor.
• İnternetten indirdiğim 13 gerçek parçada araç ya güvenilir bir değer verdi ya da neden veremediğini açıkladı.
Hiçbirinde yanlış bir sonuca "güvenilir" demedi.

**En çok ne öğrendim?**
Kör testler kendi aracımın 8 hatasını buldu; örneğin Ansys mesh'i inceltmediğinde belirsizlik hesabı çöküyordu.
Testi sonuçları görmeden tanımlamak, kendini kandırmamanın tek yolu.

Kapsam bilinçli olarak dar: tek parça, doğrusal statik mukavemet. Araç *doğrulama* yapıyor (bu mesh'te denklem
doğru çözüldü mü?). Modelin gerçeği temsil edip etmediğini ölçmüyor; malzeme ya da mesnet yanlışsa yanlış sonuç
tutarlı görünür.

Tüm doğrulama seti tek komutla arayüzsüz Mechanical'da yeniden koşuluyor; 200 birim testi var.

Açık kaynak (MIT): https://github.com/enespirlant/feacheck

Siz bir FEA sonucuna güvenmeden önce neye bakıyorsunuz?

#FEA #Ansys #SonluElemanlar #MakineMühendisliği #Python #Verification
