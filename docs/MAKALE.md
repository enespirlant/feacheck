# feacheck: Doğrusal statik sonlu eleman çözümleri için otomatik çözüm doğrulama ve tekillik ayrımı

*Teknik rapor taslağı, Kasım 2026. Bu belge yöntemi, doğrulama sonuçlarını ve sınırları tez/makale düzeninde
özetler. Ayrıntılar: [NASIL_CALISIR.md](NASIL_CALISIR.md) (yöntem), [DOGRULAMA.md](DOGRULAMA.md) (ham sonuçlar),
[HATA_KATALOGU.md](HATA_KATALOGU.md) (öz test).*

## Özet

Ticari sonlu eleman (FE) yazılımları bir gerilme değeri verir ama o değerin sayısal olarak güvenilir olup
olmadığını söylemez. Mesh yakınsaması kontrol edilmeyen, sınır şartı tekilliğini gerçek gerilme sanan ya da
varsayılan malzemeyle çözülen modeller mühendislik eğitiminde ve pratiğinde sık görülür. Bu çalışmada Ansys
Mechanical 2024 R1 içinde tek düğmeyle çalışan, modeli değiştirmeden sistematik mesh serisi çözen ve sonucu
*çözüm doğrulama* (solution verification) açısından değerlendiren **feacheck** aracı geliştirilmiştir. Araç:

1. Üç-dört seviyeli mesh serisinde Grid Convergence Index (GCI; Roache 1994, Celik vd. 2008) ile sayısal
   belirsizliği hesaplar; dört ve daha fazla seviyede Eça & Hoekstra (2014) en küçük kareler yöntemiyle ikinci,
   bağımsız bir tahmin üretir.
2. Tepe gerilmesinin mesh ile büyüme üssünü (σ ∝ h^−q) ölçerek tekillikleri gerçek gerilme yığılmalarından ayırır;
   tekilliği yüz geometrisine (keskin kenar / silindirik radyus) göre sınıflandırır ve radyusları yerel
   sıklaştırmayla çözer.
3. Kuvvet dengesi, mesh kalitesi, kalınlık boyunca eleman sayısı, varsayılan malzeme ve sınır şartı kurulumunu
   denetler; isteğe bağlı olarak kapalı form el hesabı, belirsizlik bütçesi (ASME V&V 20 yaklaşımı) ve yorulma ön
   değerlendirmesi (Shigley) ekler.
4. Her seviyede Zienkiewicz–Zhu (1987) enerji normu hata tahmincisini okur ve azalma hızını kuramsal
   h^min(p, λ) kestirimiyle karşılaştırır.

Dokuz kıyas probleminde (Lamé silindiri ve küresi, NAFEMS LE1, simetrik ve tam modelli delikli levha, kademeli mil, konsol
kiriş, keskin köşeli ve R5 radyuslu L-braket) sekizi önceden belirlenen toleransın içindedir. Dokuzuncuda (mil omzu)
mesh'ten bağımsız FEA değeri klasik Peterson eğrisinin %13,7 üstündedir; bu eğrilerin FEA'ya göre düşük kaldığı
literatürde raporlanmıştır. Kt tabanlı referansların von Mises ile değil, tanımlandıkları en büyük asal gerilmeyle
kıyaslanması gerektiği de bu vakada ortaya çıkmıştır (von Mises ile kıyas %+3,2 ile yanlışlıkla "geçiyordu"). Tam modelli delikli plakada GCI son üç seviyeden
kuramsal olarak olanaksız bir mertebe (p = 3,8) bulup belirsizliği %0,19'a indirmiş ve gerçek hatayı (%1,7)
kapsamamıştır; tüm seviyelere uydurulan en küçük kareler tahmininin ekstrapolasyonu (125,33 MPa) analitik
referansla (125,32 MPa) örtüşmüş ve araç çelişkiyi çapraz kontrolde bildirmiştir.
Bilerek bozulmuş kurulumlardan oluşan öz test kataloğunun R5 modelinde koşulan altı vakasının altısı doğru tespit edilmiştir.
Kıyas ve öz test çalışmaları araçta beş hata ortaya çıkarmış ve bunlar düzeltilmiştir. Enerji normu hatasının azalma hızı
tekillik kararını bağımsız olarak doğrulamış (düzgün vakalarda 2,7–3,2, ankastre tekilliğinde 0,95, keskin köşede 0,68); dokuz kıyas
arayüzsüz Mechanical'da tek komutla yeniden koşulabilmektedir. Ayrıca Mechanical betik konsolunun satır izleme kipinin Python adımlarını
~1000 kat yavaşlattığı ölçülmüş, bu kip koşu süresince kapatılarak 116 bin düğümlü dört seviyeli bir koşunun süresi
~30 dakikadan 34 saniyeye indirilmiştir.

## 1. Giriş

### 1.1 Problem

Bir FE gerilme sonucu üç kaynaktan hata taşır: modelleme (geometri, sınır şartı, malzeme idealleştirmesi),
ayrıklaştırma (mesh) ve sayısal çözüm (yuvarlama, iterasyon). ASME V&V 10 ve V&V 20 bunları *doğrulama*
(verification: denklemler doğru çözüldü mü) ve *geçerleme* (validation: doğru denklemler çözüldü mü) olarak ayırır.
Bu çalışma ikinciyi değil, birincinin ayrıklaştırma bileşenini hedefler.

Doğrusal elastisitede ayrıklaştırma hatasını yanıltıcı kılan durum **tekilliktir**. Keskin bir iç köşede ya da
ideal ankastre bir kenarda elastisite çözümü sonsuza gider (Williams 1952). Mesh inceldikçe FE tepe gerilmesi de
sınırsız büyür, dolayısıyla "mesh'i incelt, değer oturana kadar bekle" kuralı hiçbir zaman sağlanmaz ya da yanlış
bir yerde, gürültü düzeyinde oturmuş gibi görünür. Öte yandan küçük bir *radyusta* gerçek, sonlu bir gerilme
yığılması vardır; ama kaba mesh onu çözemediği için ilk seviyelerde tekillik gibi büyür. Bu iki durumu ayırmak,
tasarımda kullanılacak değeri seçmenin ön koşuludur.

### 1.2 İlgili çalışmalar ve yöntemler

- **GCI** (Roache 1994; Celik vd. 2008): üç sistematik mesh, Richardson ekstrapolasyonu, gözlenen mertebe p ve
  güvenlik çarpanı Fs. CFD'de standartlaşmıştır, katı mekanikte daha az kullanılır.
- **En küçük kareler belirsizliği** (Eça & Hoekstra 2014; ITTC 7.5-03-01-01): dört ve daha fazla meshe
  kuvvet serisi uydurur, uydurmanın standart sapmasıyla verideki saçılmayı hesaba katar.
- **A posteriori hata tahmini** (Zienkiewicz & Zhu 1987): tek çözümden, düzgünleştirilmiş ve ham gerilme
  alanlarının farkından enerji normu hatası. Ansys'te "Structural Error" olarak bulunur.
- **Tekillik üsleri** (Williams 1952): kama açısına bağlı özdeğer λ; gerilme r^(λ−1) ile büyür. 90° iç köşede
  λ ≈ 0,545, dolayısıyla q = 1 − λ ≈ 0,455.
- **Saint-Venant ilkesi**: yükün/mesnetin modellenme biçimi yalnız uygulama bölgesinin yakınını etkiler; bu
  bölgedeki gerilme tasarım değeri olarak kullanılmaz.

Bu araçlar literatürde ayrı ayrı bilinir; katkı onları bir FE kullanıcısının tek düğmeyle çalıştırabileceği,
modelin kendisinden (sınır şartı yüzleri, yüz tipleri, malzeme) beslenen otomatik bir karar zincirinde
birleştirmektir.

## 2. Yöntem

### 2.1 Mimari

feacheck iki parçalıdır. Mechanical içinde IronPython 2.7 ile çalışan *şablon* modeli okur, mesh serisini çözer
ve ham sonuçları JSON olarak yazar; dışarıda CPython ile çalışan *değerlendirici* kararları verir ve HTML raporu
üretir. Ayrım, karar mantığının Ansys olmadan birim testlerle sınanmasını sağlar (178 test). Koşu öncesi bir giriş
penceresi akma dayanımını (malzemeden ön dolu), isteğe bağlı el hesabını (10 hazır şablon), toleransları ve yorulma
verisini alır.

### 2.2 Mesh serisi

Kullanıcının mesh ayarları saklanır, global eleman boyu h₀'dan başlayarak r ≈ 1,5 oranıyla küçültülür
(öğrenci lisansındaki 128 000 düğüm sınırına kadar). Temsili boy global incelmede h = (V/N)^(1/3) ile düğüm
sayısından hesaplanır, böylece gerçek incelme oranı kullanılır. Değişimler gürültü düzeyinde ama yönü belirsizse
sınır içinde bir seviye daha çözülür. Koşu sonunda tüm ayarlar ve eklenen nesneler geri alınır.

### 2.3 Okunan büyüklükler

Her seviyede: maksimum von Mises ve konumu; dışlama bölgesi (mesnet/yük yüzlerinden √A ile ölçeklenen mesafe) dışındaki
maksimum; tepe kümesinden uzak maksimum; ilk seviyede belirlenip sabit tutulan bir noktadaki (probe) değer;
maksimum deformasyon; mesnet tepkileri; mesh kalite metrikleri; ZZ enerji hatası.

### 2.4 Tekillik ayrımı

Ardışık seviyeler arasında büyüme üssü q = ln(σ₂/σ₁)/ln(h₁/h₂) hesaplanır. q ≤ 0,1 değer sabitleniyor demektir.
Daha büyük q'da tepenin bulunduğu yüz okunur:

- **Keskin düz kenar ya da sınır şartı kenarı** → tekillik. Tepe reddedilir, tasarım değeri bölge dışı ya da probe
  büyüklüğünden alınır.
- **Silindirik yüz (radyus)** → çözülmemiş gerçek yığılma. Radyus yüzlerine yarıçapa bağlı (R/4, R/6, R/9) yerel
  boyutlandırma uygulanır, seri yeniden çözülür ve GCI radyus serisinden hesaplanır.

### 2.5 Sayısal belirsizlik

**GCI** son üç seviyeden Celik vd. (2008) adımlarıyla hesaplanır. p, [0,5; 4] dışında ya da kuadratik elemanın
beklediği ≈ 2'nin çok altındaysa Fs = 3 alınır ve güven "düşük" işaretlenir. Tasarım değeri ihtiyatlı olarak bandın
üst ucudur. Kod, Celik vd. (2008) Tablo 1 örneğini birebir üretir (test).

**LSR** (Eça & Hoekstra 2014, Ek A–B): φᵢ = φ₀ + α·hᵢᵖ ağırlıksız ve ağırlıklı (wᵢ ∝ 1/hᵢ) uydurulur; p ∉ [0,5; 2]
ise sabit üslü δ₁, δ₂, (δ₁₂) uydurmalarına geçilir ve en küçük standart sapmalı uydurma seçilir. Veri aralığı
Δφ = (φmax − φmin)/(n−1); σ < Δφ ise U = Fs|ε| + σ + |φᵢ − φfit|, değilse U = 3(σ/Δφ)(|ε| + σ + |φᵢ − φfit|).
LSR kararı değiştirmez; GCI'yi denetler ve belirgin büyük çıkarsa raporda "GCI iyimser olabilir" uyarısı verir.
Uygulama ITTC 7.5-03-01-01'deki beş gridli örneği %5 içinde üretir (fark: σ tanımındaki ağırlık normalizasyonu).

**ZZ enerji normu hatası**: η = √(ΣSERR / (ΣSENE + ΣSERR)) ve log-log eğimden azalma hızı k. A priori kestirim
‖e‖_E ≤ C·h^min(p, λ) nedeniyle düzgün çözümde k ≈ 2 (kuadratik eleman), tekillikte k ≈ λ < 1 beklenir. Bu,
tekillik kararını tepe gerilmesinden bağımsız bir global ölçüyle çapraz kontrol etmeye olanak verir.

**Belirsizlik bütçesi**: mesh payına yük, akma ve E toleransları kareler toplamının kökü (RSS) ile eklenir
(ASME V&V 20 u_val birleşimiyle aynı yaklaşım); gerilme, emniyet katsayısı ve deformasyon için ayrı bantlar verilir.

### 2.6 Kurulum denetimleri

- **Denge**: uygulanan kuvvet ile toplam tepki karşılaştırılır. Sürtünmesiz mesnetlerde tepki yüz normaline
  izdüşürülür; paylaşılan kenar düğümlerinin teğet bileşeni iki kez sayıldığı için çıkarılır (kıyas sırasında
  bulunan hata, §3.3).
- **Aşırı kısıtlama**: Σ|R|/|ΣR| > 3.
- **Mesh kalitesi**: Ansys önerilen sınırları (element quality, skewness, aspect ratio).
- **Kalınlık boyunca eleman sayısı**, **eleman derecesi**, **varsayılan malzeme** ("Structural Steel"),
  **büyük deformasyon** (parça boyu yük yolundan da ölçülür).

### 2.7 El hesabı şablonları

Kullanıcı tip seçip ölçüleri girer: çentiksiz çubuk, merkezi delikli levha (Heywood/Peterson Kt), kademeli mil
omzu çekme/eğilme/burulma (Roark Tablo 17.1 uydurmaları), dolu mil burulması, konsol kiriş (dikdörtgen ve dairesel),
basit kiriş, Lamé silindiri. Eğri uydurmaları geçerlilik aralığı dışında hata verir. Şablonlar kıyas setinin
referanslarını birebir üretir (K1 233,3; K3 167,6; K4 148,0; K5 kökte 300 MPa).

## 3. Doğrulama

### 3.1 Kıyas seti

Ansys 2024 R1, öğrenci lisansı. Geometriler `feacheck kiyas hazirla` ile STEP olarak üretildi, sınır şartları
betikle kuruldu, araç hiçbir ayar değiştirilmeden çalıştırıldı.

| Vaka | Referans [MPa] | feacheck ince mesh [MPa] | Fark | GCI | Tolerans |
|---|---|---|---|---|---|
| K1 Lamé kalın silindir | 233,3 (tam çözüm) | 233,16 | %−0,06 | %0,08 | ±%3 ✓ |
| K2 NAFEMS LE1 | 92,7 (hedef) | 92,69 | %−0,01 | %0,10 | ±%5 ✓ |
| K3 delikli levha | 167,6 (Peterson Kt) | 171,3 (S1; vM 169,2) | %+2,2 | %2,85 | ±%5 ✓ |
| K4 kademeli mil | 148,0 (Roark/Peterson Kt) | 168,3 (S1; vM 152,7), radyus serisi | %+13,7 | %0,03 | ±%5 ✗ (aşağıdaki not) |
| K5 konsol kiriş | 270,4–300,0; x = 14,9 mm'de 277,7 | 278,75 | %+0,4 (noktasal) | %0,57 | ✓ |

**Kıyaslanan büyüklük.** Kt tabanlı referanslar (Peterson, Roark) en büyük asal gerilmeye (S1) göre tanımlıdır ve
von Mises tepesinin düğümündeki S1 ile kıyaslanır. K4'te S1 radyus serisinde yaydaki 6 → 32 elemanda ±%0,1 içinde
sabittir (FEA Kt = 2,10), yani fark mesh kaynaklı değildir. Eğri katsayıları bağımsız bir kaynakla birebir
doğrulanmıştır. Tipton, Sorem ve Schmidt'in FEA çalışması klasik Peterson mil omzu değerlerinin %24'e kadar düşük
kalabildiğini raporlar; bu yükleme ve aralık için o sayı ayrıca doğrulanmamıştır. Deliklerdeki %2–4 fark 2B Kt'nin
kalın levhanın orta düzlemindeki 3B artışı içermemesiyle tutarlıdır. Bağımsız bir 2B eksenel simetrik model (farklı eleman tipi,
en ince 114 bin düğüm) S1'i 168,2 MPa, von Mises'i 152,5 MPa buldu; 3B sonuçla ±%0,1 içinde örtüşüyor. Aynı geometriyi
inceleyen bir çalışma (DAAAM 2011) sayısal Kt'yi Pilkey'den en çok %5,4 yüksek bulmuş, ancak kullandığı gerilme tanımını
belirtmemiştir; bizim von Mises farkımız o aralıkta, S1 farkımız değildir. Farkın kaynağı kesinleştirilememiştir.

K5'te ankastre kenardaki tepe 313 → 356 → 406 → 461 MPa büyüdü (adım üsleri 0,36 / 0,38 / 0,37, sabit) ve araç
bunu sınır şartı tekilliği olarak ayırıp tasarım değerini dışlama bölgesinin dışından aldı. K3'te dört seviyede
LSR belirsizliği %1,0, GCI %2,85 çıktı: iki yöntem tutarlı, GCI daha ihtiyatlı.

### 3.2 L-braket serisi ve tekillik

Keskin köşeli L-brakette tepe 137 → 159 → 196 MPa büyüdü; ölçülen q = 0,497, Williams'ın 90° köşe değeri 0,455
(%+9). Radyuslu modellerde (R5, R2) Winkler eğri kiriş el hesabıyla fark %−1,3 ve %+1,9; R1'de düğüm sınırı
yüzünden yakınsama sağlanamadı ve araç doğru biçimde tasarım değeri vermeyip "gösterge" dedi.

### 3.3 Öz test ve bulunan hatalar

Öz test kataloğu 14 bilerek bozulmuş kurulum tanımlar (mesnetsiz model, boş kapsamlı sınır şartı, aşırı kısıtlama,
deliğe Fixed Support, lineer eleman, kalınlık boyunca tek eleman vb.; bkz. HATA_KATALOGU). R5 modelinde koşulan
altı vakanın altısı doğru tespit edildi. Aynı katalog K3 parçasında arayüzsüz Mechanical'da otomatik koşuldu
(`feacheck kiyas oztest`); ilk koşuda 5/6, aşağıdaki 5. maddenin düzeltmesinden sonra 6/6. Kıyas ve öz test
çalışmaları araçta beş hata buldu ve düzeltildi:

1. Sürtünmesiz mesnet tepkisinde paylaşılan kenar düğümlerinin teğet bileşeni iki kez sayılıyordu (K3, sahte %3,35
   denge hatası).
2. Radyus yerel serisi düğüm sınırını aşıyordu; global boy oranla büyütülerek sınır içinde tutuldu (K4).
3. Büyük deformasyon uyarısı narin parçada hacimden türetilen boyla yanlış tetikleniyordu; boy yük yolundan da
   ölçüldü (K5).
4. Workbench'siz (arayüzsüz) Mechanical'da `analysis.SystemCaption` istisna atıyordu (ilk arayüzsüz koşu).
5. Eksen içi aşırı kısıtlama kaçıyordu: yan yüze eklenen Fixed simetri mesnediyle y'de ±3808 N (net tepkinin %30'u)
   iç kuvvet taşıdı, Poisson daralmasını engelledi ve tepeyi 169'dan 263 MPa'ya çıkardı; toplam oran 1,39 < 3
   olduğu için önceki kontrol görmedi. Eksen başına iç kuvvet kontrolü eklendi; 90 kayıtlı sonuçta yanlış alarm yok.

### 3.4 Enerji normu hatası ve arayüzsüz regresyon

Kıyaslar `feacheck kiyas batch` ile arayüzsüz Mechanical'da yeniden koşuldu; sonuçlar arayüzlü koşularla aynı,
beş K vakası için toplam ~165 s, iki L-braket için ~72 s. ZZ hatasının mesh ile azalma hızı tekillik kararıyla tutarlı çıktı:

| Vaka | η (kaba → ince) [%] | Hız k (η ∝ hᵏ) | Yorum | Araçtaki tekillik kararı |
|---|---|---|---|---|
| K1 Lamé | 0,056 → 0,020 → 0,0073 | 2,91 | düzgün | yok |
| K2 NAFEMS LE1 | 0,128 → 0,048 → 0,017 | 3,24 | düzgün | yok |
| K3 delikli levha | 0,62 → 0,31 → 0,11 → 0,041 | 2,66 | düzgün | yok |
| K4 kademeli mil (global seviyeler) | 7,6 → 6,1 → 3,8 → 2,7 | 1,22 | ara: radyus global mesh'te tam çözülmüyor | çözülmemiş radyus → yerel seri |
| K5 konsol | – → 1,27 (en ince) | 0,95 | tekillik baskın | sınır şartı tekilliği |
| L-braket keskin köşe | 15,3 → 11,9 → 9,4 | 0,68 | tekillik baskın (kuram: 90° köşede λ ≈ 0,545) | geometrik tekillik, q = 0,497 |
| L-braket R5 (global seviyeler) | 5,5 → 3,0 → 1,9 | 1,58 | ara: radyus global mesh'te tam çözülmüyor | çözülmemiş radyus → yerel seri |
| Delikli plaka (tam model) | 5,45 → 2,51 → 1,22 → 0,76 | 2,02 | düzgün (kuadratik elemanın kuramsal hızı) | yok |

Düzgün vakalarda k ≥ 2,6, çözülmemiş radyuslarda 1,2–1,6, ankastre tekilliğinde 0,95, keskin iç köşede 0,68
(kuramsal λ ≈ 0,545). Bu, tepe gerilmesinin büyüme üssüne
dayanan tekillik kararını bağımsız bir global ölçüyle destekler.

**GCI'nin iyimser kaldığı bir vaka ve LSR.** Tam modelli delikli plakada dört seviye 131,0 → 130,2 → 128,0 →
127,4 MPa. GCI yalnız son üç seviyeyi kullanır ve p = 3,8 (kuadratik elemanın ≈ 2'sinin çok üstünde) bulup
belirsizliği %0,19'a indirir. Oysa referansa (Peterson, 125,32 MPa) göre gerçek hata %1,7: GCI bandı gerçek
değeri kapsamıyor. Dört seviyenin hepsine uydurulan LSR (Eça & Hoekstra 2014) p = 1,12, Fs = 1,25 ve **h→0 değeri
125,33 MPa** verdi (referanstan %0,01), belirsizliği %2,45: gerçek hata bandın içinde. Araç bu çelişkiyi
"çapraz kontrol" satırında bildirir ve LSR güvenilirse belirsizlik bütçesinde mesh payı olarak büyük olanı
kullanır. Düzensiz (salınımlı) veride LSR tasarımı gereği ihtiyatlıdır (Fs = 3, K5) ve uyarı üretmez.

### 3.5 Kör test: gerçek tasarım parçaları

Kıyas geometrileri araç geliştirilirken kullanıldığı için yanlılık taşıyabilir. Bu yüzden NIST'in serbest kullanımlı
MBE PMI test parçalarından ikisi (FTC-09 ince delikli sac, FTC-10 braket) referanssız koşuldu. Kıyaslarda görünmeyen
dört zayıflık çıktı: düğüm bütçesinin planlanmaması (ince sacta yalnız iki seviye sığdı, GCI yok), Mechanical'ın
küçük özellikler yüzünden kaba seviyelerde mesh'i inceltmemesi (düğüm oranı 1,07), ZZ çapraz kontrolünün karara
bağlı olmaması (FTC-10'da tepe ankastre bölgesindeydi ama "güvenilir" deniyordu) ve bölge dışı taramanın kısalığı.
Dördü de düzeltildi; FTC-09 artık üç seviyede değer veriyor (güven düşük, GCI %6,3), FTC-10 için karar "şüpheli".

İkinci turda setin geri kalan parçaları otomatik üretilen sınır şartlarıyla (en büyük düz yüz ankastre, en uzak düz
yüzde enine yük) koşuldu. İnç birimli dosyalar, yüzlerce delikli 1 m'lik parçalar ve içe aktarmada oluşan bozuk ikinci
gövdeler altı zayıflık daha gösterdi: bozuk gövdeler bastırılmıyordu, hacimden türetilen karakteristik boy anlamsız
çıkabiliyordu (4424 mm eleman boyu), tasarım değerinin alındığı bölge dışı tepe bir radyusta olsa bile o radyus
çözülmüyordu, kenarında yay olmayan radyusların yarıçapı okunamıyordu, yerel seri düğüm bütçesine sığmıyordu ve aday
kalmadığında kullanıcıya neden söylenmiyordu. Düzeltmelerden sonra FTC-09'da tasarım değeri kanal ucu radyusundan
GCI %0,09 ile, CTC-05'te radyus serisinden GCI %4,1 ile alınmakta; büyük parçalarda araç sığmadığını ve nedenini
açıkça bildirmektedir. Kıyas regresyonu değişmemiştir.

### 3.6 Performans

Mechanical betik konsolu hata ayıklama için her Python satırını izler (sys.settrace). Ölçüm: 2000 turluk boş
döngü izleme açıkken 0,26 s (tur başına 0,13 ms), kapalıyken ölçülemeyecek kadar kısa. İzleme koşu süresince
kapatılıp sonda geri yüklenince K3 (116 265 düğüm, dört seviye) ~30 dakikadan **34 s**'ye indi; sonuç birebir aynı
kaldı. Sürenin tamamı artık mesh ve çözücüdedir.

## 4. Tartışma ve sınırlar

- **Kapsam**: tek ve çok gövdeli doğrusal statik, izotrop malzeme. Temas doğrusal olmayanlığı, plastisite ve
  dinamik analiz kapsam dışıdır.
- **Doğrulama ≠ geçerleme**: araç sayısal doğruluğu ölçer; modelin gerçek parçayı temsil edip etmediğini (sınır
  şartının fiziği, malzeme verisi) ölçemez. Deneysel karşılaştırma yapılmamıştır.
- **Düğüm sınırı**: öğrenci lisansında r/t < 0,2 olan radyuslar sınır içinde yakınsamayabilir; araç bunu
  "gösterge" diyerek bildirir.
- **Tekillik üssü**: rapordaki 0,455 referansı 90° iç köşe içindir; sınır şartı tekilliklerinin (ankastre–serbest
  kenar vb.) kuramsal üsleri farklıdır ve bu çalışmada ayrıca teyit edilmemiştir.
- **ZZ tahmincisi** global bir ölçüdür; yerel tepe gerilmesinin hatasını vermez. 2024 R1 arayüzlü Mechanical'da
  gerinim enerjisi sonucu eklenemedi; o durumda hız yalnız ΣSERR'den hesaplanır.
- **Yorulma** bölümü bir ön değerlendirmedir (tek eksenli baskın gerilme, sabit genlik, çelik); Shigley f-kesri
  eğri uydurması kitap tablosuyla ayrıca karşılaştırılmalıdır.

## 5. Sonuç

feacheck, FE kullanıcısının çoğunlukla atladığı çözüm doğrulama adımını tek düğmeye indirger ve "bu sayıya
güvenebilir miyim?" sorusuna ölçülmüş bir belirsizlik, gerekçeli bir karar izi ve kaynaklı bir el hesabı kıyası
ile cevap verir. Dokuz kıyas probleminin sekizinde sonuçlar referansın toleransı içinde kalmış, dokuzuncuda klasik referansın
bilinen sapması ölçülmüş, tekillikler gerçek
gerilmelerden doğru ayrılmış ve araç kendi hatalarını kıyas çalışması sırasında ortaya çıkarmıştır.

**Gelecek çalışma**: ZZ tahmincisinin yerel (eleman bazlı) haritası ile yerel sıklaştırma bölgesinin otomatik
seçimi; sınır şartı tekillik üslerinin kama açısına göre kuramsal değerleri; temaslı montajlarda bağlantı
bölgelerinin dışlanması; deneysel geçerleme (gerinim ölçerli kiriş/levha).

## Kaynakça

- ASME V&V 10-2019. *Standard for Verification and Validation in Computational Solid Mechanics*.
- ASME V&V 20-2009. *Standard for Verification and Validation in Computational Fluid Dynamics and Heat Transfer*.
- Budynas, R. G., Nisbett, J. K. *Shigley's Mechanical Engineering Design*, Bölüm 6 (yorulma).
- Celik, I. B., Ghia, U., Roache, P. J., Freitas, C. J., Coleman, H., Raad, P. E. (2008). Procedure for estimation
  and reporting of uncertainty due to discretization in CFD applications. *J. Fluids Eng.* 130(7), 078001.
- Eça, L., Hoekstra, M. (2014). A procedure for the estimation of the numerical uncertainty of CFD calculations
  based on grid refinement studies. *J. Comput. Phys.* 262, 104–130.
- ITTC (2024). *Uncertainty Analysis in CFD Verification and Validation, Methodology and Procedures*,
  7.5-03-01-01.
- Pilkey, W. D., Pilkey, D. F. *Peterson's Stress Concentration Factors*, 3. bs., Wiley.
- Mraz, S. J. (2009). Shoulder-fillet stresses finesse. *Machine Design*, 9 Ocak 2009 (Tipton, S. M., Sorem, J. R.,
  Schmidt, C. A., Tulsa Üniversitesi, FEA ile mil omzu Kt değerleri): https://www.machinedesign.com/3d-printing-cad/fea-and-simulation/article/21832451/shoulderfillet-stresses-finesse
- AmesWeb, Shoulder fillet in a stepped circular shaft (Pilkey/Roark Kt uydurma katsayıları):
  https://amesweb.info/StressConcentrationFactor/SteppedShaftWithShoulderFillet.aspx
- Roache, P. J. (1994). Perspective: a method for uniform reporting of grid refinement studies. *J. Fluids Eng.*
  116(3), 405–413.
- Roache, P. J. (1998). *Verification and Validation in Computational Science and Engineering*. Hermosa.
- Timoshenko, S. P., Goodier, J. N. *Theory of Elasticity* (Lamé çözümü).
- Williams, M. L. (1952). Stress singularities resulting from various boundary conditions in angular corners of
  plates in extension. *J. Appl. Mech.* 19, 526–528.
- Young, W. C., Budynas, R. G. *Roark's Formulas for Stress and Strain*, Tablo 17.1.
- Zienkiewicz, O. C., Zhu, J. Z. (1987). A simple error estimator and adaptive procedure for practical engineering
  analysis. *Int. J. Numer. Methods Eng.* 24(2), 337–357.
