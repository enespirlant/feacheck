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

Ansys Mechanical'da tek parça, doğrusal statik mukavemet analizleri için geliştirdiğim bir doğrulama aracı.
Tek düğmeyle modele dokunmadan bir mesh serisi çözüyor ve tek sayfalık bir rapor veriyor.

Rapor dört soruyu cevaplıyor:

- En büyük gerilme gerçek bir yığılma mı, yoksa sayısal bir tekillik mi?
- Sonucun mesh kaynaklı belirsizliği yüzde kaç? Üç bağımsız yöntem kullanılıyor: GCI (Celik 2008), en küçük
  kareler (Eça & Hoekstra 2014) ve Zienkiewicz–Zhu enerji normu.
- Tasarımda hangi değer, hangi güven düzeyiyle kullanılmalı? Tepe mesnedin etki bölgesindeyse araç bunu belirtip
  bölge dışındaki değeri veriyor.
- Kurulumda hata var mı? Eksik mesnet, rijit cisim hareketi, varsayılan malzeme gibi.

Doğrulama:

- Tam çözümü bilinen 13 vakada bildirilen belirsizlik gerçek hatayı 13'ünde kapsıyor.
- Sonuçlara bakılmadan tanımlanan 22 kör vaka var (Lamé, Saint-Venant burulması, Golovin eğri çubuğu).
  Renkli haritadaki ham tepe %71'e kadar sapıyor. Aracın verdiği değer 20 vakada %1 içinde, en kötü %2,1.
- 10 referans problemin 9'u toleransta.
- İnternetten alınan 13 gerçek parçada araç yanlış bir sonuca "güvenilir" demedi.

Python ve IronPython ile yazıldı. Tüm set arayüzsüz Mechanical'da tek komutla yeniden koşuluyor; 200 birim testi
var. MIT lisanslı.
