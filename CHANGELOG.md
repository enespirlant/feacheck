# Değişiklik günlüğü

## Yayımlanmamış

### Eklendi

- Etki bölgesi parça boyuyla kırpıldığında (üst sınır max(Lc/2, L/4)) rapor bunu söylüyor: Saint-Venant
  boyu, kullanılan mesafe ve kör setlerde böyle dört vakada ölçülen sapma (%−0,4 ile %+2,1). Kural değişmedi.
- Bölge dışı en büyük gerilme, bölge 1,25 kat genişletilmiş hâlde de okunup raporlanıyor. Bunu bölge dışı değer
  yerine kullanan aday kural kör sette ölçütü geçemedi (keskin eğri çubuk %−44); uygulanmadı (DOGRULAMA §4.14).
- Kalibrasyon özetinde kapsama oranının Wilson %95 aralığı (13/13 → %77–100).
- Kenar yükü (`ForceEdge`) kıyas kurulumunda; KOR4 seti: Inglis eliptik delik (Kt 5/7/11), kenar yükü, şerit basıncı.
- Aynı düzlemde birden çok mesnet varsa denge hatası bulgusu ortak kenar düğümlerinin çift sayımını söylüyor
  (KOR4 kenar yükü %1,79; kurulum hatası değildi).

- Tepe dışı/tepe oranı < 0,3 ise "geometrik tekillik" vakasında tasarım değeri verilmiyor (ihtiyatlı filtre).
- Şablon B-spline yüzlerde tepe çevresindeki 20 düğüme kuadratik yüzey uydurup eğrilik yarıçapı kestiriyor ve
  yerel radyus serisini tetikliyor. Kestirim yarıçapı sistematik büyük buluyor (Inglis Kt 7: 2,49 / 1,11 mm).
- Ortalamasız/ortalamalı tepe farkı D ve eğilimi (azalan/kalıcı/artan). D > %5 ve tasarım değeri global tepeden
  ise bulgu. Ön kayıt tuttu: şerit yükü %19,8 (tepe %+16), referansa ±%3 içindeki 7 vakada ≤ %0,5.

### Düzeltildi

- Yerel radyus serisi güvenilir yakınsar ve global ihtiyatlı değerin üstündeyse o seçilir. Inglis Kt 7: global
  133,1 MPa "güvenilir" (GCI %3,2) ama tam çözüm 140; artık 140,0 (yerel seri).
- **Eliptik/serbest biçimli radyus tekillik sanılıyordu (emniyetsiz).** Ansys elips yüzünü B-spline verir; radyus
  tanıma yalnız silindir/torus/koni idi. Inglis Kt 7 ve 11'de tepe "keskin köşe" sayıldı, tepe dışından 22,5 MPa
  verildi (tam çözüm 140 / 220 MPa, %−84 / %−90). Artık B-spline yüzde büyüme tekillik imzası taşımıyorsa
  (sürekli pozitif ve azalmayan adım üssü) "çözülmemiş radyus" denir ve tasarım değeri verilmez. Kayıtlı 73
  modelin diğer 71'inde sınıflandırma değişmedi.

## 0.4.0 (2026-12-08)

Kapsam sabitlendi: tek parça, doğrusal statik mukavemet (README "Sınırlar").

### Eklendi
- **Zorla inceltme:** Mechanical bir seviyede eleman boyunu gerçekte uygulamazsa boyut bir oran daha küçültülür
  (en çok iki kez, düğüm sınırı içinde). Gerçek oran, düğüm sayısından (N/N_önceki)^(1/3) < 1,2 ise devreye girer.
  Elips milde oran 1,09'dan 1,46'ya çıktı, karar "şüpheli"den "güvenilir"e döndü. Referanslı kıyaslarda devreye
  girmedi, sonuçlar değişmedi.
- **Üçüncü kör set** (8 tam çözüm: elips ve eşkenar üçgen burulma, eğilme + burulma, eksenel çekme, eğri çubuk
  Golovin çözümü, ince cidar). Kapsama 4/4 (uç etkisiz), tasarım değeri 8/8 ihtiyatlı; DOGRULAMA §4.13.
- Mesnet bölgesindeki tepe bölge dışı değerle belirsizlik içinde aynıysa güven düşürülmez (yanlış alarm giderildi).
- **13 internet parçası** (FreeCAD-library, CC-BY 3.0) kör teste eklendi ve **ikinci kör set** (6 tam çözüm). İki kör sette uç etkisi olmayan 6/6 vaka kapsandı; DOGRULAMA §4.12.
- **Pivot hatası açıklaması:** çözücü pivot hatasında rijit cisim hareketi, bağlantı sayısı ve sorunlu gövde bulgularda.
- **Mesnet bölgesindeki tepe uyarısı:** yakınsayan ama mesnet/yük etki bölgesindeki en büyük gerilmeye güven düşük, bölge dışı değerle uyarı.
- **Belirsizlik kalibrasyonu** (`feacheck kalibrasyon hazirla|batch|ozet`, `feacheck/kalibrasyon.py`): dokuz
  otomatik tam çözümlü vaka + K1/K2/K6/K7; bildirilen bandın gerçek hatayı kapsama oranı.
- **Raporda farkın ayrışması:** el hesabı farkı sayısal (≤ U) ve model biçimi/referans kısmına ayrılır.
- **Kör doğrulama seti** (`feacheck kalibrasyon hazirla|batch|ozet --kor`): kuralı görmemiş 8 tam çözüm (dış basınç,
  kapalı uç, eğilme, dikdörtgen burulma). Kapsama 4/8; tasarım değeri 8/8 ihtiyatlı. Kapsanmayan dördü uç bölgesi
  (model biçimi) etkisi; DOGRULAMA §4.11.

### Değişti
- **Dışlama üst sınırı** max(Lc/2, L/4) (önce Lc/2; ince uzun çubuklarda uç bölgesini kırpıyordu). Daire kenarlı
  yüz açıklığı 2r, kapalı eğride çevre/π. **Basınç** yüzleri tekil sınır şartı sayılmaz.
- Gürültü düzeyinde değişen ve bandı ≤ %0,5 olan serilerde güven "orta" (önce "düşük").
- K5 referans alt sınırı aracın dışlama kuralıyla (kök yüzü köşegeni) eşitlendi.

### Düzeltildi
- GCI p iterasyonu mesh incelmeyen seride taşıp (OverflowError) raporu çökertiyordu.
- Denge kontrolü atlanmış koşuda konsol özeti KeyError veriyordu.
- CLI özeti cp1252 konsolda Unicode karakterde çöküyordu.
- Elektrik kesintisinde null baytla dolan geçmiş satırı `log` okumasını bozuyordu; artık atlanır.

### Değişti (önceki)
- **Dışlama mesafesi** max(√A, yüz açıklığı) (önce √A).
- **Arayüzsüz kıyas** vaka adını sürücüden alır; gövde adı dosya adını içermeyen STEP'ler de kurulur.
- **GCI:** görünen mertebe p > 2,1 ise p = 2 ve Fs = 3 (Eça & Hoekstra 2014). Kapsama 8/13 → 13/13; hiçbir
  kıyasın kararı değişmedi.

## 0.3.0 (2026-11-25)

### Eklendi
- **Kör test 2. tur (NIST, 10 parça, otomatik kurulum `examples/kor_test_kurulum.py`):** bozuk gövde bastırma,
  Lc sağlamlığı, bölge dışı tepenin radyusunu çözme (kapsamlı sonuçla), yüzden yarıçap okuma, yerel seri bütçesi,
  açıklayıcı hata/bulgular.
- **Kör test (NIST FTC-09/10)** ve bulduklarının düzeltmeleri: düğüm bütçesi planı (yalnız mesh), mesh'i
  inceltmeyen kaba seviyeyi atlama, mesh incelmediyse ya da ZZ tekillik gösteriyorsa karar 'şüpheli', bölge dışı
  tarama 30 bin düğüm.
- **El hesabı doğru büyüklükle:** Kt tabanlı referanslar (Peterson/Roark) en büyük asal gerilmeyle (S1, von Mises
  tepesinin düğümünde) kıyaslanır; burulma/Lamé von Mises kalır. K4 %+3,2 'geçti' yerine %+13,7 (klasik eğrinin
  bilinen sapması, Tipton vd.). Kıyas özetine 'Büyüklük' sütunu ve referans notu.
- **Radyus serisi yavaş yakınsamada en fazla 3 ek seviye** (gözlenen p < 1): R5 GCI %8 → %0,51.
  `radyus_seviye_sayisi` ayarı. Düğüm sınırına takılan modelde simetri (yarım/çeyrek model) önerisi.
- **ZZ adım adım hızları** raporda; öz test temel ölçütünde akma aşımı kurulum hatası sayılmaz.
- **Çapraz kontrol:** GCI, LSR ve ZZ ile tekillik kararının tutarlılığı rapor satırı olarak; güvenilir LSR GCI'nin
  belirgin üstündeyse güven bir düzey düşer, belirsizlik kutusu ve bütçe LSR'yi kullanır (delikli plaka: GCI %0,19,
  gerçek hata %1,7, LSR h→0 = Peterson).
- **Eksen başına aşırı kısıtlama:** mesnetler bir eksende birbirine karşı çalışıyorsa (iç kuvvet > net tepkinin %10'u)
  uyarı; arayüzsüz öz testte K3'te bulundu.
- **Kıyas seti 8 vaka:** L-braket keskin köşe ve R5, tam modelli delikli plaka; `feacheck kiyas oztest` öz test
  kataloğunu arayüzsüz koşar.
- **ZZ enerji normu hatası:** her seviyede Ansys Structural Error (ve varsa gerinim enerjisi) okunur;
  η = √(ΣSERR/(ΣSENE+ΣSERR)) ve mesh ile azalma hızı k. Enerji sonucu yoksa (2024 R1 arayüzünde) hız ΣSERR ∝ h^2k
  eğiminden. Kuramsal h^min(p, λ) ile yorumlanır. K3'te η %0,62 → 0,041, k = 2,66 (düzgün).
- **Arayüzsüz toplu koşu:** `feacheck kiyas batch` K1–K5'i AnsysWBU -b ile STEP'ten kurup koşar ve özetler
  (otomatik regresyon). Workbench'siz Mechanical'daki SystemCaption istisnası giderildi.
- **Masaüstü paneli** (`feacheck panel`, masaüstünde "feacheck paneli.bat"): tüm koşular tek sayfada; özet kutuları,
  aranabilir/sıralanabilir tablo (karar, tasarım gerilmesi, GCI, LSR, emniyet, el hesabı farkı, düğüm, süre),
  iki koşunun yan yana karşılaştırması (fark, yüzde fark), aynı modelin koşular boyunca tasarım gerilmesi ve GCI
  bandı. Statik HTML, açık/koyu tema; her rapordan sonra kendiliğinden yenilenir.
- **İkinci belirsizlik tahmini (LSR, Eça & Hoekstra 2014):** 4+ mesh seviyesinde tüm seviyelere en küçük kareler
  uydurması (ağırlıklı/ağırlıksız, δ_RE/δ1/δ2/δ12, σ ile seçim, Δφ, Fs 1,25/3). Rapor tablosunda "LSR U %" sütunu
  ve tasarım büyüklüğü için GCI ile kıyas; LSR belirgin büyükse "GCI iyimser olabilir" uyarısı. Kararı değiştirmez.
  ITTC 7.5-03-01-01 örnek hesabını %5 içinde üretir (test).
- **Pencere:** şablon kuvvet/moment kutuları modeldeki tek Force/Moment nesnesinden doldurulur ("modelden;
  kontrol et"); el hesabı "Yok" iken form daralır.
- **Ansys içi giriş penceresi:** düğmeye basınca çözümden önce form açılır: akma (malzemeden ön dolu), Sut,
  el hesabı (yok / elle değer / hazır şablon), belirsizlik toleransları, yorulma. YAML gerekmez; girilenler model
  başına hatırlanır (`pencere_son.txt`), pencere girişi elhesap.yaml'ın önüne geçer. İptal modele dokunmaz.
- **Hazır el hesabı şablonları** (`sablonlar.py`): çekme çubuğu, delikli levha, kademeli mil (çekme/eğilme/burulma),
  dolu mil burulması, konsol kiriş (dikdörtgen/daire), basit kiriş, Lamé silindiri. Kıyas setinin K1/K3/K4/K5
  referanslarını yeniden üretiyor (test). elhesap.yaml'da `sablon:` + `girdiler:` ile de kullanılır.

### Düzeltildi
- **Simetrik modelde pencere** kuvveti doldurmuyor (1/8 modelde F = 12 500 N, tam parça 50 kN); süre ölçümü
  pencere kapandıktan sonra başlıyor; hata durumunda tam iz (traceback) ham sonuca yazılıyor.
- **Hız:** Mechanical konsolunun satır izlemesi (settrace) koşu boyunca kapatılıyor; tepe taraması ızgara aramasıyla yapılıyor. K3 (116 bin düğüm, 4 seviye) ~30 dk → 34 s, sonuç değişmedi.

### Eklendi (0.2.0 sonrası: kıyas seti, öz test, araç yükü)
- **Belirsizlik bütçesi:** mesh (GCI) payına yük, akma ve E toleransları eklenir (RSS); raporda gerilme bandı,
  emniyet katsayısı alt sınırı ve baskın kaynak. Girişler elhesap.yaml'da (`yuk_toleransi`, `akma_toleransi`, `e_toleransi`).
- **Yorulma ön değerlendirmesi (Shigley):** Marin katsayıları, Goodman, Basquin ömrü ve mesh belirsizliğinin ömre
  yansıması. Giriş: elhesap.yaml › `yorulma: {sut, yuzey, cap, yuk, R, guvenilirlik}`; çelik dışı için `se`.
- **Varsayılan malzeme uyarısı:** model Ansys'in 'Structural Steel' varsayılanını kullanıyorsa raporda uyarı.
- **Kıyas seti (K1–K5) ve doğrulama belgesi:** Lamé silindiri, NAFEMS LE1, delikli levha (Heywood Kt), kademeli mil
  (Roark/Peterson Kt), ankastre konsol (tekillik + kiriş teorisi). `feacheck kiyas hazirla` STEP dosyalarını,
  elhesap girişlerini ve Mechanical kurulum scriptini (`feacheck_kiyas.py`: sınır şartlarını yüz alanı/merkezinden
  kurar, butonu sessiz çalıştırır) üretir; `feacheck kiyas ozet` referans karşılaştırma tablosunu yazar.
  Yöntem, matris ve kaynaklar: `docs/DOGRULAMA.md`.
- **Öz test Ansys'te doğrulandı (17.11, L-braket R5):** 6 vaka; ham sonuçlar `tests/fixtures/katalog_gercek_20261117/`.
- **"Mesnet neredeyse yüksüz" kontrolü:** bir mesnet toplam tepkinin %5'inden azını taşıyorsa uyarır. Gerçek öz testte
  ikinci Fixed yükü kısa devre etti (tepkiler aynı yönde, iç kuvvet oranı 1) ve eski kontrol kaçırdı; gerilme 183 → 65 MPa.

### Düzeltildi (0.2.0 sonrası)
- Frictionless (simetri düzlemi) mesnetler dışlama bölgesine, tekillik yüzlerine ve "yüksüz mesnet" kontrolüne
  girmiyor; simetrik modellerde gerçek tepe simetri düzlemine değdiğinde dışlanıyordu.
- Öz test: bir vakanın kurulum hatası tüm döngüyü durduruyordu; yük ×5 Ansys'te çalışmıyordu (SetDiscreteValue).
- Araç yükü: çekiş en yüklü tekere göre (`k_teker`, `cekis_tasarim`); verim yalnız dişli kaybı; "aks momenti" → teker torku.
- Aşırı kısıtlama metninde noktalı ondalık.
- Öz test: Ansys'in hiç çözemediği vaka "kaldı" yerine "çözülemedi" sayılır.
- `examples/make_lbraket.py`: L-braket STEP üretici (R0/R5 mevcut dosyalarla birebir aynı hacim ve yüzler; R1, R2 üretildi).
- `handcalc.rover_wheel_loads`: teker başına düşey/tasarım/çekiş/yanal yük ve aks momenti; çekişi motor ya da zemin sınırlar.
- **Araç yükü kıyası:** `arac.yaml` (araç başına bir kez) + butonda tek soru (kuvvet düşey/çekiş/yanal, model adına göre
  hatırlanır) + raporda "Araç yükü" satırı. Parça başına form yok; malzeme/mesnet/kuvvet modelden okunur.

## 0.2.0 (2026-11-17)

Gerçek Ansys koşularıyla sınanan ilk sürüm. Her "düzeltildi" maddesi gerçek bir koşunun yakaladığı bir hatadır ve
o koşunun ham sonucu `tests/fixtures/` altında regresyon testidir.

### Eklendi
- **Radyus yerel sıklaştırma serisi.** Tepe bir radyusta ve global mesh onu çözemiyorsa yalnız radyus yüzü R/4 → R/6 →
  R/9 inceltilir; seri boyunca adaptive sizing kapatılıp büyüme oranı 1,2 yapılır ki radyusun altındaki hacim de incelsin.
- **Uyarlamalı 4. seviye** (global ve radyus serisi): değişim gürültü düzeyinde ama yönü belirsizse ve düğüm bütçesi
  yetiyorsa bir seviye daha çözülür.
- **Dışlama bölgesi √A kuralı**: max √(yüz alanı), alt sınır 2·h₀, üst sınır L꜀/2.
- **Kurulum kontrolleri**: silindirik/eğri yüze Fixed Support, mesnet başına tepki ve iç kuvvet oranı (aşırı kısıtlama),
  eleman derecesi, kalınlık boyunca eleman sayısı, montaj bağlantıları (bağsız gövde, bonded, doğrusal olmayan temas,
  tepe temas kenarında).
- **El hesabı modülü** (`handcalc.py`) ve `elhesap.yaml` ile otomatik karşılaştırma.
- **Öz test düğmesi**: hata kataloğunu Mechanical içinde tek tıkla koşar, modeli her vakadan sonra geri alır.
- **Rapor**: hüküm cümlesi, gerilme cetveli, kontrol listesi, yakınsama grafiği (h→0, GCI bandı), büyüme üssü göstergesi,
  konum haritası, adım adım GCI, denge/mesh grafikleri, Türkçe sayı biçimi.
- `feacheck --version`, GitHub Actions (Windows + Linux).

### Düzeltildi
- **Hızlanan artış gürültü sayılıyordu.** R5 radyus serisi 178,4 → 179,5 → 181,9 → 186,2 MPa (adımlar büyüyor) "küçük
  değişim" kuralıyla "güvenilir" ilan ediliyordu. Artık yalnız salınım ya da küçülen adım kabul edilir.
- **Büyüme oranı sessizce yok sayılıyordu.** Adaptive sizing açıkken `Mesh.GrowthRate` hatasız atanıyor ama mesh
  değişmiyordu (düğüm sayıları birebir aynı); rapor yine "1,2" yazıyordu. Adaptive sizing kapatılıyor, rapor Ansys'ten geri
  okunan değeri yazıyor.
- **Düşük görünen mertebede iyimser güvenlik çarpanı.** p = 0,70 (kuadratik elemanda beklenen ≈ 2) iken Fs = 1,25
  kullanılıyordu. Artık p < 1 → Fs = 3 (Roache 1998), güven düşük, tasarım değeri GCI bandının üstü.
- Radyus çözüldüğünde raporda kalan çelişkili "çözünürlük yetersiz" bulgusu.
- `feacheck converge` yolunun kalınlık sınırını ve `ayarlar.yaml`'ı uygulamaması.

### Doğrulandı
- GCI, Celik vd. (2008) Tablo 1 çözülmüş örneğini birebir üretiyor.
- Aynı model iki ayrı günde son haneye kadar aynı sonucu veriyor.

## 0.1.0 (2026-11-14)
- İlk sürüm: üç seviyeli global mesh serisi, GCI, tekillik ayrımı (sınır şartı / geometrik / çözülmemiş radyus),
  güvenilir tasarım gerilmesi ve karar izi, HTML rapor, Mechanical butonu.
