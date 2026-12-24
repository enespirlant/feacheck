# feacheck — Doğrulama çalışması

Bu belge feacheck'in verdiği tasarım gerilmesinin ne kadar doğru olduğunu, sonucu bilinen problemlerle
karşılaştırarak gösterir. Tez bölümü düzeninde yazıldı: amaç, yöntem, kıyas matrisi, sonuçlar,
sınırlılıklar ve kaynaklar.

## 1. Amaç ve kapsam

feacheck bir **doğrulama (verification)** aracıdır. Ölçtüğü şey, Ansys çözümünün kendi matematik modelinin
doğru sayısal çözümüne ne kadar yakın olduğudur: mesh hatası, tekillikler, denge ve kurulum hataları.
Modelin gerçek parçayı ne kadar iyi temsil ettiği ise **geçerleme (validation)** sorusudur ve deney
gerektirir; feacheck bunu ölçmez (ASME V&V 10-2019 ayrımı).

Bu çalışmada iki şey sınanır:

1. **Sayısal doğruluk.** Kapalı form ya da yayınlanmış referans değeri olan problemlerde, feacheck'in
   ince mesh değeri referansa ne kadar yakın? Referans, feacheck'in hesapladığı sayısal belirsizlik
   bandının (GCI) içinde mi?
2. **Karar doğruluğu.**
   - Tekil (sahte) tepeyi gerçek gerilme yığılmasından ayırabiliyor mu?
   - Bilerek bozulmuş kurulumları yakalayabiliyor mu (öz test)?

## 2. Yöntem

**Mesh yakınsaması.** Her model en az üç mesh seviyesinde çözülür (global incelme oranı ≈ 1,5).

- Gerilme radyusta yoğunlaşıyorsa yalnız radyus yüzü yerel olarak sıklaştırılır (R/4 → R/6 → R/9).
- Sayısal hata Grid Convergence Index ile verilir (Roache 1994; Celik vd. 2008):
  - p = ln|ε₃₂/ε₂₁| / ln r: görünen mertebe;
  - GCI = Fs·|ε₂₁/f₁| / (rᵖ − 1).
- Güvenlik çarpanı normalde Fs = 1,25'tir. Görünen mertebe beklenenden çok düşükse (p < 1) Fs = 3 alınır.

**Tekillik ayrımı.** Mesh inceldikçe tepe gerilmenin büyüme üssü q ölçülür (σ ∝ h^−q).

- Keskin iç köşede elastisite teorisi sonsuz gerilme verir. 90° köşe için Williams (1952) çözümü
  q = 1 − λ ≈ 0,455'tir.
- Tepe sabitleniyorsa gerçek bir gerilme yığılmasıdır. Artıyorsa tepenin bulunduğu yüze bakılır:
  - keskin kenar → tekillik;
  - silindirik radyus → çözülmemiş yığılma, yerel sıklaştırmayla çözülür.

**Saint-Venant dışlama bölgesi.** Mesnet ve yük yüzlerinin çevresindeki gerilme, sınır şartının nasıl
modellendiğine bağlıdır.

- Bölgenin yarıçapı en büyük sınır şartı yüzünün √alanıdır. Alt sınır 2·h₀, üst sınır Lc/2'dir.
- Simetri düzlemi olarak kullanılan Frictionless mesnetler bu bölgeye **dahil edilmez**. Bu düzlemler
  gerçek bir sınır değildir; kıyas setinin tasarımı sırasında ortaya çıkan düzeltme için bkz. §5.

**Karşılaştırma ölçütleri.** Her kıyas için:

- **Fark** = (f_ince − f_ref) / f_ref.
- **Tolerans.** Referansın kendi doğruluğuna göre seçilir:
  - tam çözüm: ±%3;
  - eğri uydurma ya da hedef değer: ±%5.
- **Bant.** |f_ince − f_ref| ≤ GCI·f_ince sağlanıyor mu? Yani feacheck'in söylediği belirsizlik
  gerçek hatayı kapsıyor mu?
- **İhtiyatlılık.** Tasarım değeri ≥ f_ref mi?

## 3. Kıyas matrisi

Malzeme Ansys varsayılanı Structural Steel'dir (E = 200 GPa, ν = 0,3). Gerilme referansları E'den
bağımsızdır. Geometri `examples/make_kiyas.py` ile, sınır şartları ve referanslar `feacheck/kiyas.py`
ile üretilir.

| Kod | Problem | Sınır şartları | Referans | Kaynak | Tol. |
|---|---|---|---|---|---|
| K1 | Kalın cidarlı silindir, çeyrek. ri 50, ro 100, L 20 mm; iç basınç 100 MPa; açık uç | 3 simetri düzlemi (Frictionless) | σvM = 233,3 MPa (iç cidar); δ = 0,0492 mm | Lamé, tam çözüm (Timoshenko & Goodier) | ±%3 |
| K2 | NAFEMS LE1 eliptik membran, çeyrek. t = 100 mm; dış kenarda 10 MPa çekme | 3 simetri düzlemi | σyy(D) = 92,7 MPa | NAFEMS LE1 (Davies vd. 1993) | ±%5 |
| K3 | Merkezi delikli levha, çekme, 1/8 model. W 100, d 30, t 10; F = 50 kN | 3 simetri düzlemi + uç kuvveti | Kt = 2,347 → σmax = 167,6 MPa | Heywood; Peterson Chart 4.1 | ±%5 |
| K4 | Kademeli mil, çekme, çeyrek. D 60, d 40, r 4; F = 100 kN | 3 simetri düzlemi + uç kuvveti | Kt = 1,860 → σmax = 148,0 MPa | Roark Tablo 17.1 (Peterson uydurması) | ±%5 |
| K5 | Ankastre konsol, 200 × 10 × 20 mm; uçta 1000 N | Fixed + uç kuvveti | σ: 270,4–300 MPa (dışlama sınırı ile kök arası); δ = 2,016 mm | Euler-Bernoulli + Timoshenko kayması; köşe tekilliği | aralık |
| L | L-braket R1 / R2 / R5 / keskin; 1000 N | Fixed + kuvvet | Winkler eğri kiriş; Williams q = 0,455 | Winkler-Bach; Williams (1952) | ±%5 |

**Seçim gerekçesi:**

- **K1:** tam elastisite çözümü olan, tekilliksiz, basınç yüklü bir problem.
- **K2:** ticari çözücülerin doğrulama kılavuzlarında kullanılan standart test.
- **K3, K4:** tasarımda en sık kullanılan gerilme yığılma katsayıları.
- **K5:** tekillik ayrımı kararının sınandığı vaka. Kökteki ankastre köşe tekildir; feacheck tepeyi
  reddetmeli ve tasarım değerini dışlama bölgesinin dışından, kiriş teorisine uygun biçimde almalıdır.

**K2 notu.** NAFEMS hedef değeri düzlem gerilme içindir; 3B katı modelde birkaç yüzdelik fark beklenir.

- Yayınlanmış 3B sonuçlar bunu gösteriyor:
  - Altair OptiStruct doğrulama kılavuzunda Hex20 ince mesh, hedefe göre normalize sonuç verir.
  - Abaqus Benchmarks Guide'da CPS8 ince mesh 92,81 MPa'dır (+%0,12).
- Karşılaştırmada modelin maksimum von Mises'i kullanılır. D noktasında serbest kenar olduğu için
  σvM = σyy'dir. D'nin tüm modelin maksimumu olduğunu bu çalışmada ayrıca doğrulamak gerekir.

## 4. Sonuçlar

### 4.1 L-braket serisi (Ansys 2024 R1, 15–17.11.2026)

| Model | FEA ince mesh | El hesabı | Fark | Not |
|---|---|---|---|---|
| R5 | 183,6 MPa (GCI %8) | 186,1 MPa (Winkler) | %−1,3 | radyus yerel serisi; 3 bağımsız koşuda aynı |
| R2 | 260,6 MPa | 255,7 MPa (Winkler) | %+1,9 | yakınsadı |
| R1 | 365,6 MPa (gösterge) | 349,9 MPa (Winkler) | %+4,5 | öğrenci lisansı düğüm sınırında yakınsamadı; doğru biçimde "yakınsamıyor" dedi |
| Keskin köşe | 137 → 159 → 196 MPa | Williams q = 0,455 | ölçülen q = 0,497 (%+9) | tekillik olarak doğru sınıflandı |

R1 → R2 → R5 serisinde yarıçap küçüldükçe hata artıyor. Bunun iki nedeni var:

- 128k düğüm sınırı nedeniyle radyus boyunca eleman sayısı azalıyor.
- Winkler kabulü (düzlem kesit) keskinleşen köşede zayıflıyor.

feacheck R1'de tasarım değeri vermeyip "gösterge" dedi; beklenen davranış buydu.

### 4.2 Öz test (bilerek bozulmuş kurulumlar)

| Model | Sonuç | Not |
|---|---|---|
| R5 | 6 vakanın 6'sı doğru tespit edildi | Bkz. `docs/HATA_KATALOGU.md` |
| R2 | 4 geçti, 2 vaka Ansys'te çözülemedi (NotSolved) | Çözülemeyen vakalar ayrı sayılır |
| K3 (arayüzsüz, 25.11) | ilk koşuda 5/6, düzeltmeden sonra 6/6 | `feacheck kiyas oztest`; ikinci Fixed kaçtı, bkz. §5 madde 7 |
| K1 (arayüzsüz) | 5 geçti, 1 atlandı (Force yok) | basınç yüklü model |
| K5 (arayüzsüz) | 5 geçti, 1 atlandı (eğri yüz yok) | "temel" önce kaldı: akma aşımı kurulum hatası sayılıyordu (yük bilerek akma üstünde); ölçüt düzeltildi. Yük×5 oranı önce yanlış seviyeler kıyaslandığı için 4,41 görünüyordu (katalog hatası, düzeltildi; aynı seviyede 5,00) |

### 4.3 Kıyas seti K1–K5

K1 (21.11; 3 465 / 8 764 / 28 151 düğüm) K2 (24.11; 7 356 / 15 770 / 46 826) K3 (24.11; 4 seviye, 5 353 → 116 265 düğüm) K4 (24.11; 4 global + 3 yerel radyus seviyesi) ve K5 (24.11; 4 seviye, 4 104 → 93 021 düğüm) koşuldu, Ansys 2024 R1. **Beşi de toleransın içinde.** `feacheck kiyas ozet` tabloyu `kiyas_ozet.md` olarak üretir.

| Vaka | Referans [MPa] | FEA ince mesh [MPa] | Fark | GCI | Tolerans | Deformasyon farkı |
|---|---|---|---|---|---|---|
| K1_Lame | 233,3 | 233,16 | %−0,06 | %0,08 | ±%3 ✓ | %−0,006 (0,049207 / 0,04921 mm) |
| K2_NAFEMS_LE1 | 92,7 | 92,69 | %−0,01 | %0,10 | ±%5 ✓ | – |
| K3_delikli_levha | 167,6 | 169,2 (h→0: 170,8) | %+1,0 | %2,85 (p = 0,70, Fs = 3) | ±%5 ✓ | – |
| K4_kademeli_mil | 148,0 | 152,7 (radyus serisi) | %+3,2 | %0,03 (p kırpıldı, Fs = 3) | ±%5 ✓ | – |
| K5_konsol | 270,4–300,0 (x = 14,6 mm'de kiriş teorisi 278,2) | 278,1 | aralık içinde; noktasal %−0,03 | %0,36 (salınımlı) | ✓ | %−0,16 (2,012 / 2,0156 mm) |

**K5 notları.**
- Ankastre kenardaki tepe 313 → 356 → 406 → 461 MPa; adım üsleri 0,36 / 0,38 / 0,37, yani sabit: tekillik. Araç
  bunu "sınır şartı tekilliği" olarak ayırdı. Not: ankastre–serbest kenarın teorik üssü, raporda referans çizilen
  90° iç köşe değerinden (0,455) farklıdır; teorik değer burada teyit edilmedi.
- Tasarım değeri dışlama bölgesinin hemen dışında, üst yüzde x = 14,6 mm'de okundu: 278,1 MPa. Aynı noktada
  kiriş teorisi σ = 6F(L−x)/(bh²) = 6 · 1000 · 185,4 / (10 · 20²) = 278,2 MPa; fark %−0,03.
- 26.11 sonrası (küçük değişim tabanı): sabit nokta serisi 281,6 → 280,0 → 279,7 → 278,75 MPa artık kabul ediliyor ve
  karar zincirinde bölge dışı maksimumdan önce geliyor. Nokta x = 14,9 mm; kiriş teorisi 277,7 MPa, fark %+0,4
  (GCI %0,57).
- Deformasyon 2,012 mm; Euler-Bernoulli + Timoshenko 2,0156 mm (%−0,16).
- Emniyet katsayısı 0,90 ve "akmayı aşıyor" bulgusu doğru: kıyas yükü (kökte 300 MPa) bilerek yüksek seçildi.
- **Araçta hata buldu:** "Deformasyon parça boyutunun %5'inden büyük" uyarısı yanlıştı (bkz. §5 madde 6).

**K4 notları (ikinci koşu, düzeltmeden sonra).**
- Radyus serisi (global 2,26 mm, yerel 1,0 → 0,667 → 0,444 mm; radyusta 6 → 14 eleman): 154,6 → 152,8 → 152,7 MPa.
  En büyük seviye 69 158 düğüm.
- (Bu not von Mises kıyasına aittir; doğru büyüklük S1 ile fark %+13,7, bkz. §4.5.) Fark +%3,2. Bunun ~%0,5'i geometriden: modeldeki ince mil kesiti nominalden biraz küçük (uzak alan gerilmesi
  79,97 MPa, nominal F/A = 79,58 MPa). FEA'nın kendi nominaliyle Kt = 152,7 / 79,97 = 1,91; referans 1,86 (+%2,7).
  Kalan fark Kt eğri uydurmasının doğruluğu düzeyinde olabilir; uydurmanın beyan edilen doğruluğu teyit edilmedi.
- Dikkat çekici: global serinin en ince seviyesi (155,2 MPa) yakınsamış değerin **üstüne** çıktı. Radyusta 4 eleman
  ve skewness 0,93 iken ham tepe aşağıdan da yukarıdan da yanılabilir; araç bu değeri doğru şekilde reddetti.

**K4 notları (ilk koşu, 24.11, sonuçsuz).**
- Tepe doğru yerde: radyusun küçük çapa teğet olduğu bölge (ρ ≈ 20 mm, z ≈ 62–64 mm). Seviyeler arası 12 mm'lik
  "kayma" çevresel yöndedir (eksenel simetride tepe çember boyunca her yerde aynı), fiziksel bir sorun değildir.
- Global seri 119 → 132 → 142 → 155 MPa, yakınsamadı (radyusta ~4 eleman). Araç doğru davrandı: tasarım değeri
  vermedi, "çözünürlük yetersiz" dedi ve radyus serisini başlattı.
- **Araçta eksik buldu:** radyus serisinin ilk seviyesi (global 1,51 + yerel 1,0 mm) 134 848 düğümle öğrenci
  sınırını (128 000) aştı, seri hiç çözülmedi. Bkz. §5 madde 5. Düzeltmeden sonra tekrar koşulacak.

**K3 notları.**
- Düzeltmelerden sonra tekrar koşuldu (24.11 21:51): sonuç aynı (169,2 MPa), denge hatası %3,35 → %0; yüz
  normalleri Mechanical'dan okundu, 419,8 N teğet tepki çıkarıldı. Süre ölçümü darboğazı gösterdi: en ince seviyede
  çözüm 10 s, sonuç okuma 1 432 s (sabit nokta için tüm düğümlerin taranması). Hız testleri asıl nedeni gösterdi:
  Mechanical konsolu hata ayıklama için her Python satırını izliyor (sys.settrace), bu da her adımı ~1000 kat
  yavaşlatıyor. Koşu boyunca izleme kapatıldı; K3 toplam süresi ~30 dk'dan 34 s'ye indi, sonuçlar birebir aynı
  (169,2 MPa, GCI %2,85).
- Tepe delik kenarında, net kesitte (0; 15; 0), orta düzlemde. 3B levhada orta düzlemdeki gerilme düzlem gerilme
  Kt'sinin biraz üstündedir (Poisson etkisi; t/d = 0,33), bu yüzden +%1'lik fark beklenen yönde.
- Yakınsama yavaş (p = 0,70); araç bunu tanıdı, Fs = 3 aldı ve 4. seviye ekledi. İhtiyatlı tasarım değeri 174,1 MPa
  (referansın %3,9 üstü), yani güvenli tarafta.
- **Araçta hata buldu:** denge kontrolü %3,35 hata verdi. Tek gerçek mesnet (x = 0) tepkisi tam 12 500 N; fark
  taban simetri düzleminin 418,9 N'luk teğet tepkisiydi (paylaşılan kenar düğümlerinin çift sayımı). Bkz. §5 madde 4.

**K2 notları.**
- Tepe D noktasında (2000; 0; 0) bulundu; NAFEMS hedef noktasıyla aynı. Görünen mertebe p = 3,28, monoton yakınsama.
- Denge el hesabıyla: düzgün basıncın eğri yüzdeki bileşkesi = p × izdüşüm alanı. y yönünde 10 · 3250 · 100 =
  3 250 000 N, x yönünde 10 · 2750 · 100 = 2 750 000 N; iki simetri mesnedinin tepkisi bunlarla birebir aynı.
  Taban düzleminin 236 811 N'luk düzlem içi tepkisi K1'deki gibi paylaşılan kenar düğümlerinin çift sayımıdır
  (toplamdaki fazlalıkların bileşkesine eşit).
- İlk deneme (21.11) çözücü hatasıyla (SolveFailed) bitti; K1'in Mechanical oturumu açıkken koşulmuştu. Tek
  Mechanical penceresiyle tekrarında sorun çıkmadı. Kesin neden doğrulanmadı.

**K1 notları.**
- Denge: iki simetri düzleminin tepkisi tam 100 000 N = p·ri·L (100 · 50 · 20). Taban düzleminin (z = 0) raporladığı
  2 083 N'luk düzlem içi tepki, iki mesnetin paylaştığı kenar düğümlerinin iki kez sayılmasından gelir; sürtünmesiz
  mesnet teğetsel kuvvet taşımaz. Toplam tepki bu yüzden %2,08 fazla görünür; fiziksel bir hata değildir.
- Deformasyon referansı radyal (0,049167 mm) ile serbest uçtaki eksenel kısalmanın (εz = −ν(σθ+σr)/E → 0,002 mm)
  bileşkesidir.
- "İlk 3000 düğümün hepsi dışlama bölgesinde" uyarısı beklenen davranış: gerçek tepe basınç yüzünün üstünde.
  Tasarım gerilmesi yine de tekil olmayan maksimumdan doğru seçildi (tekillik tespit edilmedi).

### 4.4 Arayüzsüz otomatik regresyon (25.11)

`feacheck kiyas batch` beş kıyası Mechanical arayüzü açılmadan (`AnsysWBU.exe -b`) koştu: her vaka STEP'ten içe
aktarıldı, statik analiz eklendi, sınır şartları betikle kuruldu ve feacheck varsayılan ayarlarla çalıştı. Beşi de
toleransın içinde; gerilmeler §4.3'teki arayüzlü koşularla aynı (K3 169,232 MPa, GCI %2,848). Süreler: K1 23 s,
K2 25 s, K3 33 s, K4 53 s, K5 31 s (Mechanical açılışı dahil). İlk arayüzsüz koşu bir hata buldu: Workbench'siz
Mechanical'da `analysis.SystemCaption` istisna atıyordu.

Kıyas setine iki L-braket eklendi (aynı sınır şartları betikle kurulur): keskin köşe 133,7 MPa (kiriş teorisi 133,3, %+0,3; geometrik tekillik, q = 0,497) ve R5 183,6 MPa (aralık 168–201; radyus yerel serisi, GCI %8,04). İkisi de 15–17.11'deki arayüzlü koşularla birebir aynı. Simetrisiz tam model olarak delikli plaka (200×50×5, Ø10, bir uç ankastre, 10 kN) eklendi: 127,4 MPa, Peterson
Kt ile 125,3 MPa (von Mises %+1,7; S1 ile %+4,1, bkz. §4.5), GCI %0,19, tekillik yok.

**GCI'nin iyimser kaldığı bir vaka ve LSR.** Tam modelli delikli plakada dört seviye 131,0 → 130,2 → 128,0 →
127,4 MPa. GCI yalnız son üç seviyeyi kullanır ve p = 3,8 (kuadratik elemanın ≈ 2'sinin çok üstünde) bulup
belirsizliği %0,19'a indirir. Oysa referansa (Peterson, 125,32 MPa) göre gerçek hata %1,7: GCI bandı gerçek
değeri kapsamıyor. Dört seviyenin hepsine uydurulan LSR (Eça & Hoekstra 2014) p = 1,12, Fs = 1,25 ve **h→0 değeri
125,33 MPa** verdi (referanstan %0,01), belirsizliği %2,45: gerçek hata bandın içinde. Araç bu çelişkiyi
"çapraz kontrol" satırında bildirir ve LSR güvenilirse belirsizlik bütçesinde mesh payı olarak büyük olanı
kullanır. Düzensiz (salınımlı) veride LSR tasarımı gereği ihtiyatlıdır (Fs = 3, K5) ve uyarı üretmez.

**ZZ enerji normu hatası** (Zienkiewicz & Zhu 1987; η = √(ΣSERR/(ΣSENE+ΣSERR)), hız log-log en küçük kareler):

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

Kuramsal kestirim ‖e‖_E ∝ h^min(p, λ): tekillik ve çözülmemiş radyus hızı düşürüyor, düzgün çözümler yüksek hızda.
ZZ sonucu tepe gerilmesinden bağımsız bir global ölçü olduğu için tekillik kararını çapraz doğruluyor. Düzgün vakalarda ölçülen k (2,7–3,2) kuadratik elemanın asimptotik değeri 2'nin üstünde. Adım adım hızlar
nedenini gösteriyor: K1 3,26 → 2,64, K2 3,87 → 2,85, K3 2,75 → 2,86 → 2,38, yani seri 2'ye yukarıdan yaklaşıyor
(kaba seviyeler asimptotik öncesi). Keskin köşede 0,74 → 0,63 (kuram 0,545), tam plakada 3,05 → 1,97 → 1,39:
ankastre kenarın tekilliği inceldikçe enerji hatasına hâkim olmaya başlıyor (h → 0'da hız λ'ya iner). h düğüm
sayısından (V/N)^(1/3) alınır; Ansys'e verilen eleman boyu oranı 1,5 iken gerçek çözünürlük oranı 1,29–1,51
çıktı, eleman boyuyla hesaplanan hızlar bu yüzden sistematik olarak düşük (K3'te 2,26). Rapor artık adım adım
hızları da verir.

### 4.15 Dördüncü set: eliptik delik, kenar yükü, şerit basıncı (25.12)

Beklentiler koşudan önce PROGRESS'e yazıldı (25.12). Inglis referansı düzlem gerilme, sonsuz levha, brüt gerilme:
Kt = 1 + 2a/b. Çeyrek levha 200×200 mm (2a/W = 0,1), üç simetri düzlemi sürtünmesiz.

| Vaka | t / ρ | Referans | Araç (ilk koşu) | Sonuç |
|---|---|---|---|---|
| Inglis Kt 5 (t = 2) | 0,8 | 100 MPa | vM 99,1 (%−0,9), σ1 103,0; U %6,2 | ✓ |
| Inglis Kt 7 (t = 1) | 0,9 | 140 MPa | "geometrik tekillik", tasarım 22,5 MPa (%−84) | ✗ emniyetsiz |
| Inglis Kt 11 (t = 1) | 2,5 | 220 MPa | "geometrik tekillik", tasarım 22,3 MPa (%−90) | ✗ emniyetsiz |
| Kenar yükü 1000 N | – | tekil (σ ~ 1/r) | tekil, büyüme üssü 1,05 | ✓ |
| Şerit basıncı 2,5 MPa, w = 4 mm | – | sonlu | "geometrik tekillik", üs 0,45 | belirsiz |

- **Kt 7 / 11.** Tepe serileri 113,5 → 127,0 → 133,0 ve 155,2 → 146,4 → 171,8 MPa (h 2,21 → 1,48 → 0,99 mm).
  Elips yüzü Ansys'te `GeoSurfaceBSpline`; radyus tanıma yalnız silindir/torus/koni idi, tepe düzlem + B-spline
  yüzde "keskin köşe" sayıldı. Düzeltme sonuç görüldükten sonra yapıldı; bu iki vaka artık kör değil, regresyon
  testidir. Kalan zayıflık (GPT eleştirisi): yüz tipi fiziksel düzgünlüğü belirlemez; daha sağlam ayırt edici,
  tepe çevresindeki yüz eğriliği ile yerel eleman boyunun oranı (h/ρ) olur. Yapılmadı.
- **Kt 5.** σ1 referansa %+3,0, vM %−0,9. Fark kalınlık yönü gerilmesinden beklenen yönde (σzz/σyy = 0,1 vM'yi
  ~%4,6 düşürür); She ve Guo (2007) eğilimine göre t/ρ < 1'de 3B sapma %0–2 beklenir.
- **Kenar yükü.** Sınıflandırma doğru. Denge %1,79 çıktı: taban x = 0'da (tam yükün altında) ikiye bölünmüş, iki
  sürtünmesiz mesnetin ortak kenar tepkisi iki kez sayıldı (taban toplamı 1013,9 N). Yan yüzlerdeki teğet tepkiler
  (normal izdüşümüyle çıkarılan) aynı kaynaktan. Rapor artık bunu söylüyor.
- **Şerit basıncı (negatif kontrol).** Tepe şerit kenarının (x = −2) serbest yan yüzle kesiştiği köşede
  (y = 100). En ince global eleman 7 mm, şerit 4 mm: şerit çözülmedi. Ayrıca 3B köşede sonlu tepe garantisi yok
  (ideal 2B şerit yükünde gerilme sınırlıdır). Negatif kontrol bu hâliyle geçersiz; yerel sıklaştırma ya da 2B
  düzlem şekil değiştirme modeli gerekir.

#### 4.15.1 İkinci tur (GPT tartışması, 25.12)

| Değişiklik | Ön kayıt | Sonuç |
|---|---|---|
| Tepe dışı/tepe < 0,3 → değer yok | 73 modelde değişiklik yok | ✓ 0 / 73 |
| Kuadratik yüzey uydurmayla ρ | Inglis ρ ±%20 | ✗ Kt 5 +%38, Kt 7 +%124, Kt 11 +%540 |
| Yerel seri global bandın üstündeyse seçilir | (sonradan) | Kt 7 133,1 → 140,0 (tam 140); 73 model aynı |
| Şerit, düzlem ş.d. (40×10×20, w = 4) | tekil değil, ±%5 | tekil değil ✓, 1,711 / 1,471 = %+16,3 ✗ |
| Ortalamasız fark D | şerit > %5; doğru vakaların ≥ %80'i ≤ %5 | ✓ 19,8; 7/7 ≤ 0,5 |

- **ρ kestirimi.** En yakın 20 düğüm çözülmemiş uçta eğriliği ortalıyor; bağıl uyum hatası (%0,1–1,6) bunu
  göstermiyor. Yine de ρ < 20·h koşulu yerel seriyi tetikledi; Kt 7 doğru değere bundan ulaştı.
- **Şerit.** Tepe şerit kenarının 0,57 mm içinde, 0,74 mm derinde (≈ 1 eleman): yük süreksizliğinde düğüm
  ortalamasının aşması ile yavaş yakınsama ayrılamadı. D bunu işaretliyor (artan, q_D = −0,36). Yük kenarı
  tespiti (komşu yüzde traction sıçraması) yapılmadı.
- **D'nin sınırı.** Düşük tahmini göstermez: Kt 7 kaba seride D = 0, hata %−5. Gerçek hata değil, iki gerilme
  kestirim yöntemi arasındaki uyuşmazlıktır; düşük D güvenilirlik onayı sayılmaz.

### 4.14 Bölge dışı değerin bölge sınırına duyarlılığı (23.12)

Elips burulmada bölge dışı değerin bildirilen belirsizliği %0,14, gerçek hatası %+1,7 idi. En büyük değer her
seviyede bölge sınırında okunuyordu. Ama bu tek başına bir ölçüt değil: eğilme ve burulma vakalarının neredeyse
hepsinde alan boy boyunca düzgün olduğu için en büyük değer zaten sınırda çıkıyor.

Şablon artık bölge dışı en büyük gerilmeyi bölge 1,25 kat genişletilmiş hâlde de okuyor (v₂). Aday kural ve kabul
ölçütü, kalan 19 kör vakanın sonuçları görülmeden PROGRESS'e yazıldı (commit 86c9aa1): v₂ verilir, U = max(GCI,
|v₁ − v₂|/v₁); hiçbir vakada hata %0,1'den fazla kötüleşmeyecek ve kapsama azalmayacak.

| Vaka | v₁ hatası | v₂ hatası | Fark | |
|---|---|---|---|---|
| Elips burulma | %+1,69 | %+0,66 | %1,02 | ayar vakası |
| 2:1 burulma | %+2,06 | %+0,85 | %1,18 | ayar vakası |
| Kare burulma | %+0,01 | %0,00 | %0,00 | ayar vakası (kontrol) |
| 3:1 burulma | %+0,89 | %+0,28 | %0,61 | doğrulama |
| Yuvarlak çekme | %+0,52 | %+0,08 | %0,45 | doğrulama |
| Kiriş 40×12 | %+0,35 | %+0,21 | %0,14 | doğrulama |
| Keskin eğri çubuk | %−0,40 | %−44,40 | %44,2 | doğrulama, **kötüleşti** |

Basınç, küre ve silindir vakalarında fark 0. 19 doğrulama vakasında kapsama 13'ten 16'ya çıktı, ama keskin eğri
çubukta genişleyen bölge gerilmenin yüksek olduğu iç yüzü yuttu. Ölçüt tutmadığı için **kural uygulanmadı**: v₂
yalnız raporda yazılıyor, fark büyükse iki olası neden (sönmemiş uç etkisi ya da yutulan gerçek yığılma) belirtiliyor.
Tasarım değerleri değişmedi (kör set özeti 23.12 ile 05.12 aynı).

### 4.13 Üçüncü kör set: yeni kesitler ve yükler (04.12)

**Düzeltmeler (§4.12'deki zayıflıklar, set tanımlanmadan önce):**

1. Dışlama üst sınırı Lc/2 yerine **max(Lc/2, L/4)** (L = parçanın en büyük boyu). İki uç bölgesi birlikte parçanın
   yarısından fazlasını yutmaz.
2. Kapalı daire kenarlı yüzün (boru ucu halkası) açıklığı 2r. Önceden dikiş noktalarından ro − ri okunuyordu
   (40/30 boruda 5 mm).
3. Düzgün yayılı **basınç** yüzleri tekil sınır şartı sayılmıyor. Basınç sınırlı gerilme üretir (Lamé,
   Boussinesq yaması); kör setlerdeki dört basınç vakasında "mesnet bölgesinde tepe, güven düşük" yanlış alarmı
   veriyordu.

**Üçüncü kör set** (`KOR3_*`, düzeltmelerden sonra, sonuçlara bakılmadan tanımlandı). Yeni aileler:

- elips ve eşkenar üçgen kesit burulması;
- dolu ve boru milde eğilme + burulma birlikte;
- eksenel çekme;
- eğri çubuğun saf eğilmesi. Golovin çözümü kullanıldı; iki yan yüz sürtünmesiz, yani tam düzlem şekil
  değiştirme. Çözüm testte dengeyle doğrulandı: kesitte kuvvet 0, moment M, σr yüzlerde 0, düz çubuğa
  yakınsıyor.
- ince cidarlı silindir (ri/ro = 0,95).

Bir ad çakışması (`KOR3_egri_cubuk` ⊂ `KOR3_egri_cubuk_keskin`) koşudan önce mevcut testte yakalandı.

| Vaka | Tam çözüm [MPa] | En ince mesh | Bildirilen U | Kapsıyor | Bölge dışı değer |
|---|---|---|---|---|---|
| Eşkenar üçgen burulma | 81,19 | 81,19 (%−0,01) | %0,72 | ✓ | 81,18 |
| Boru, eğilme + burulma | 126,50 | 126,50 (%0,00) | %0,06 | ✓ | 126,59 |
| Eğri çubuk, b/a = 1,75 | 217,93 | 217,80 (%−0,06) | %0,27 | ✓ | 217,81 |
| İnce cidarlı silindir | 200,32 | 200,31 (%0,00) | %0,00 | ✓ | 200,31 |
| Elips burulma (60×30) | 32,67 | 37,08 (%+13,5) | %0,52 | ✗ | 34,00 (%+4,1) |
| Dolu mil, eğilme + burulma | 89,97 | 96,23 (%+7,0) | %3,2 | ✗ | 89,95 (%−0,02) |
| Dolu mil, eksenel çekme | 159,15 | 226,53 (%+42) | %5,4 | ✗ | 159,99 (%+0,52) |
| Eğri çubuk, b/a = 2,5 | 251,67 | 256,30 (%+1,8) | %0,72 | ✗ | 250,67 (%−0,40) |

- **Kapsama:** uç etkisi tepeyi belirlemeyen 4 vakanın 4'ünde. Tasarım değeri 8 vakanın 8'inde tam çözümün
  üstünde (ihtiyatlı).
- **Kapsanmayan 4 vaka:** dördünde de en büyük gerilme ankastre yüzün etki bölgesinde. Araç güveni "düşük"
  yaptı ve bölge dışı değeri verdi.
- **Bölge dışı değerin hatası:** dairesel ve eğri kesitlerde en çok %0,52. Elipste %+4,1: elips kenarında Radius
  yok, açıklık √A = 37,6 mm kaldı (çap 60).

Düzeltme sonrası (aşağıdaki regresyon):

- Kapalı dış bükey kenarlı yüzde açıklık için **çevre/π** alt sınırı (Barbier: çevre ≤ π·çap).
- Bölge dışı değer tepeyle belirsizlik içinde aynıysa tepe sınır şartıyla büyümemiş sayılır ve güven
  düşürülmez. Kapalı uçlu silindirde tepe 232,87, bölge dışı değer 232,80 MPa idi; güveni düşürmek yanlış alarmdı.
- Değişimi gürültü düzeyinde, bandı ≤ %0,5 olan seri "düşük" değil "orta" güvenli. İnce silindirde bant %0,001,
  borunun eğilme + burulmasında %0,06 iken ikisi de "düşük" çıkıyordu.
- CLI özeti cp1252 konsolda "≥" karakterinde çöküyordu; düzeltildi.

**Yeni kuralla eski kör setler** (artık kör değil; aynı geometri, dışlama kuralı değişti). Bölge dışı değerin
tam çözüme farkı:

| Vaka | Önce | Sonra |
|---|---|---|
| 2:1 dikdörtgen burulma | %+6,3 | %+2,1 |
| 3:1 burulma | %+6,1 | %+0,9 (sonda, fark %+5,2'den %+1,1'e) |
| Kare burulma | %+0,16 | %+0,01 |
| Boru eğilme | %+0,22 | %+0,16 |
| Kutu kesit eğilme | %+0,52 | %+0,05 (sonda) |

Dört basınç vakasındaki "düşük güven" yanlış alarmı kalktı.

**Regresyon (04.12):**

- Referanslı kıyaslar değişmedi: K1 %−0,1, K2 %0,0, K3 %+2,2, K6 %−0,1, K7 %+0,5, L keskin %+0,3, L R5 aralıkta,
  plaka %+4,1. K4 bilinen istisna (%+13,7).
- K5'in sondası kökten uzaklaştı (dışlama √A = 14,1 → köşegen 22,4 mm) ve 266,8 MPa okudu. Referans aralığının
  alt sınırı eski kurala göre sabit yazılmıştı (270,4). O noktadaki kiriş teorisi 6F(L − x)/(bh²) = 266,5 MPa,
  yani fark %+0,1. Alt sınır aracın kuralıyla eşitlendi (258,5); aralıkta.
- Kalibrasyon kapsaması 13/13 (değişmedi).
- Gece 01:23'teki elektrik kesintisi Ansys ayar dosyalarını yine null baytla doldurdu ve arayüzsüz koşu takıldı.
  Dosyalar yedeğe taşındı, Mechanical bir kez açıldı.
- 22 kör vaka son kuralla 05.12'de yeniden koşuldu ve sayılar değişmedi: uç etkisiz 10/10 kapsandı.
- Yeni koşu iki araç hatası buldu, ikisi de düzeltildi:
  - Elips milde Mechanical mesh'i gerçekte inceltmedi (düğüm 4569 → 5923, oran 1,09). GCI sabit nokta
    iterasyonunda p 34'ten büyüyüp taştı (OverflowError) ve rapor hiç üretilmedi. Artık p > 30'da durur (zaten
    P_MAX'a kırpılıyor).
  - Yalnız moment yüklü modelde denge kontrolü atlanınca konsol özeti KeyError veriyordu.
- Düzeltmeden sonra elips:
  - Dışlama 37,5 → 46,3 mm (çevre/π), bölge dışı değer 33,27 MPa: %+4,1 → %+1,8.
  - Karar "şüpheli (mesh gerçekte incelmedi)", güven düşük. Doğru davranış bu.
- **Zorla inceltme (08.12):** seviye gerçekte incelmediyse eleman boyu bir oran daha küçültülür.
  - Elips milde 3,64 mm 2,43 mm'ye indi: düğüm 5923 → 14300, gerçek oran 1,09 → 1,46.
  - Karar "güvenilir", bölge dışı değer 33,22 MPa (%+1,7).
  - K1, K3, K5 ve L-braket R5'te devreye girmedi; sonuçlar aynı.
  - Elips içe aktarımı bir kez boş gövdeyle döndü ("hazir: []"); ikinci denemede sorunsuz koştu, aralıklı bir
    Mechanical içe aktarma sorunu.
- Uç etkili 12 vakada bölge dışı değer 10 vakada tam çözüme %1 içinde. Kalan ikisi 2:1 dikdörtgen burulma (%+2,1)
  ve elips (%+1,7).
- 2:1 burulmanın nedeni (23.12): etki bölgesi parça boyuyla kırpıldı (Saint-Venant boyu 44,7 mm, L/4 = 37,5 mm).
  Kırpılan dört kör vaka %−0,4 (keskin eğri çubuk), %+0,01 (kare burulma), %+0,35 (40×12 kiriş) ve %+2,1; boy oranı
  (1,13–1,39) bunları ayırmıyor. Kural kör sonuca göre değiştirilmedi; rapor artık kırpmayı ve bu aralığı yazıyor.
  Kayıtlı 40 koşunun 13'ünde çıkıyor; gerçek parçalarda oran 5'e kadar (rover braketi 134/30 mm).

### 4.12 İkinci kör set ve 13 internet parçası (30.11–02.12)

**Düzeltmeler (§4.11'deki zayıflıklar):** (1) dışlama mesafesi max(√A, yüz açıklığı); (2) salınımlı seride Fs = 3
denendi ve geri alındı: kanıt yoktu (kare burulma farkı sayısal değildi; salınımlı delikli plakada yarım aralık %3,9
gerçek hatayı %2,6 kapsıyor); (3) yakınsayan ama mesnet/yük bölgesinde duran en büyük gerilmeye güven "düşük" ve
bölge dışı değerli uyarı.

**İkinci kör set** (düzeltmelerden sonra, sonuçlara bakılmadan tanımlandı; `KOR2_*`):

| Vaka | Tam çözüm | Tasarım değeri | Kapsıyor | Bölge dışı değer | Araç ne dedi |
|---|---|---|---|---|---|
| Küre, iç + dış basınç | 229,59 | 229,38 (%−0,09) | ✓ (U %0,21) | – | güvenilir |
| Kalın silindir, kapalı uç | 247,44 | 246,82 (%−0,25) | ✓ (U %0,59) | – | güvenilir |
| Dolu yuvarlak eğilme | 150,90 | 170,25 | ✗ | 150,68 (%−0,15) | etki bölgesi uyarısı, güven düşük |
| Boru eğilme | 116,41 | 142,18 | ✗ | 116,66 (%+0,22) | etki bölgesi uyarısı, güven düşük |
| Kutu kesit eğilme | 120,09 | 120,70 (%+0,50) | ✗ (U %0,02) | 120,71 | köşe tekilliği → sonda |
| 3:1 dikdörtgen burulma | 81,03 | 85,24 (%+5,2) | ✗ (U %0,92) | 85,94 | sonda, güven yüksek |

İki kör setin toplamı (14 vaka): **uç etkisi olmayan 6 basınç vakasının 6'sında** bant hatayı kapsıyor; uç etkili
8 vakanın hiçbirinde kapsamıyor, çünkü fark sayısal değil (mesnet/yük idealleştirmesi). Tasarım değeri 14 vakanın
12'sinde tam çözümün üstünde; diğer ikisi en çok %0,25 altında ve bandın içinde. Uyarı (3) uç etkili 8 vakanın
4'ünde devreye girdi ve bölge dışı değeri verdi; bu değerler tam çözüme %0,16–0,22 yakın (2:1 burulmada %6,3).

Kalan zayıflık: ince uzun çubuklarda dışlama mesafesini **Lc/2 üst sınırı** (Lc = V^(1/3)) kırpıyor; düzeltme (1)
yedi uç etkili vakanın altısında bu yüzden etkisiz kaldı. Dikdörtgen kesitlerin burulmasında çarpılmayı
(warping) engelleyen ankastrenin etkisi kesit boyundan uzağa uzanıyor (3:1'de sonda %+5,2, güven "yüksek").
Lc/2 sınırı ince parçada kritik bölgenin yutulmaması için var; değiştirilirse üçüncü bir kör setle sınanmalı.

**13 internet parçası** (FreeCAD-library, github.com/FreeCAD/FreeCAD-library, CC-BY 3.0; otomatik kurulum: en
büyük düz yüz ankastre, en uzak düz yüzde 1 kN). Referans yok; aracın davranışı değerlendirildi:

| Parça | Araç ne dedi |
|---|---|
| L ve T bağlantı plakası (t = 4), MakerBeam 90° (t = 2) | tepe tekil; yüksek gerilmeli bölgenin tamamı etki bölgesinde → tasarım değeri **verilmedi**, nedeni yazıldı |
| SK08 mil desteği, T8 yatak braketi | tepe mesnet tekilliği, tasarım değeri verilmedi |
| SHF08 flanş | tekillik → sonda 8,1 MPa, GCI %6,4, güven düşük |
| NEMA-17 braketi | keskin köşe (geometrik tekillik) → tepeden uzak değer, radyus önerisi |
| Köşebentler L50×50×5 ve 80×40×6, 2020 köşe braketi, MakerBeam T | tepe yakınsadı ama etki bölgesinde → uyarı (3), güven düşük |
| Altıgen kaplin | GCI %7, ZZ tekillik gösteriyor → şüpheli (çapraz kontrol) |
| Menteşe (3 gövde, otomatik bonded temas) | çözücü pivot hatası → **yeni:** "rijit cisim hareketi; sorunlu düğüm 'Fusion001' gövdesinde" |

Bulunan iki araç hatası: (a) internetten inen STEP'lerde gövde adı dosya adını içermiyordu ("Body", "Fusion") ve
arayüzsüz kurulum vakayı tanıyamıyordu → sürücü vaka adını doğrudan veriyor; (b) pivot hatasında yalnız
Mechanical'ın genel mesajı vardı → neden ve sorunlu gövde artık bulgularda. Denge hatası 12 koşunun hepsinde %0,0.

### 4.11 Kör doğrulama: kalibrasyonda kullanılmamış 8 tam çözüm (28.11)

§4.10'daki kural seçildikten sonra, sonuçlarına bakılarak kurala dokunmamak şartıyla yeni bir set tanımlandı
(`feacheck kalibrasyon batch --kor`, `KOR_VAKALAR`). Yeni yük tipleri ve kesitler: dış basınçlı silindir, iç + dış
basınçlı silindir, kapalı uçlu silindir (kapak kuvveti düzgün çekme), dış basınçlı küre, saf eğilmede iki dikdörtgen
kiriş (ankastre taban, uçta moment), kare ve 2:1 dikdörtgen kesit burulması (Saint-Venant seri çözümü, Timoshenko &
Goodier §109). Referanslar testlerde Roark katsayılarıyla (0,208; 0,246) da denetlenir.

| Vaka | Tam çözüm | FEA | Hata | U | Kapsıyor | Değerin alındığı yer |
|---|---|---|---|---|---|---|
| Silindir, dış basınç | 156,25 | 156,18 | %−0,05 | %0,10 | ✓ | iç yüzey |
| Silindir, iç + dış basınç | 169,27 | 168,99 | %−0,17 | %0,36 | ✓ | iç yüzey |
| Silindir, kapalı uç | 232,86 | 232,81 | %−0,03 | %0,16 | ✓ | iç yüzey |
| Küre, dış basınç | 114,80 | 114,59 | %−0,18 | %0,33 | ✓ | iç yüzey |
| Kiriş 20×30, eğilme | 166,67 | 166,92 | %+0,15 | %0,04 | ✗ | sonda, ankastreden 25 mm (dışlama 22,4 mm) |
| Kiriş 40×12, eğilme | 156,25 | 156,70 | %+0,29 | %0,09 | ✗ | sonda, ankastreden 24 mm (dışlama 19,3 mm) |
| Kare burulma 30×30 | 92,45 | 107,61 | %+16,4 | %3,23 | ✗ | moment yüzünde (z = 150), salınımlı seri |
| 2:1 burulma 40×20 | 88,05 | 99,96 | %+13,5 | %0,14 | ✗ | moment yüzüne 11 mm, salınımlı seri |

**Kapsama 4/8. Tasarım değeri 8/8 vakada tam çözümün üstünde (ihtiyatlı).** Kapsananların hepsi uç etkisi olmayan
basınç vakaları; kapsanmayanların hepsinde değer mesnet ya da yük yüzünün Saint-Venant etki bölgesinden okundu.
Bu farklar mesh hatası değil, model biçimi farkıdır: tam çözümler uçlardan uzaktaki alanı verir. Aynı koşularda
bölge dışı değerler tam çözüme yakın: kare burulma 92,60 (%+0,16), kiriş 20×30 166,97 (%+0,18). 2:1 burulmada
bölge dışı tepe 93,58 (%+6,3); kesitin çarpılmasını (warping) engelleyen ankastrenin etkisi daha uzağa uzanıyor,
ortadaki değer 89,04 (%+1,1).

Bulunan iki zayıflık (kural bu sete bakılarak değiştirilmedi; değişirse yeni bir kör setle sınanacak):
1. **Dışlama mesafesi** yüz alanının karekökü (√A). Uzun ya da dikdörtgen yüzlerde bu, Saint-Venant sönüm boyundan
   (yaklaşık kesitin en büyük boyutu) kısa kalıyor: kiriş 20×30'da 22,4 mm < 30 mm.
2. **Salınımlı seri** belirsizliği yarım aralıkla (Fs = 1) veriliyor; p > 2,1 kuralındaki Fs = 3 ile tutarsız. Kare
   burulmada son adım %6,6 sıçradığı halde "güvenilir (salınımlı)" denildi (güven düşük).
3. **Mesnet/yük yüzündeki tekil olmayan tepe sessizce kabul ediliyor.** Burulma vakalarında tepe moment yüzünde ve
   ıraksamıyor; araç onu tasarım değeri yaptı, güveni "düşük" verdi ama "değer mesnet/yük bölgesinden" uyarısı
   yazmadı (bu uyarı yalnız radyus tepesi için var, §4.9). Kirişlerde tepe tekil bulunup bölge dışı sondaya geçildi
   ve dışlama uyarısı çıktı.

Sonuç: aracın sayısal bandı, uç etkisi olmayan vakalarda örneklem dışında da tuttu (4/4). Uç bölgesinden okunan
tepe için bant sayısal hatayı ölçer, idealleştirilmiş mesnet/yükün model biçimi etkisini ölçmez; araç bunu kirişlerde
söyledi, burulmada söylemedi (zayıflık 3).

### 4.10 Belirsizlik bandının kalibrasyonu: 13 tam çözüm (27.11)

Soru: bildirilen sayısal belirsizlik U, gerçek hatayı kapsıyor mu? Yaklaşık referanslar (Kt eğrisi, kiriş teorisi)
burada kullanılmadı; onların farkı model biçimi hatasıdır ve kalibrasyonu bozar. Vakalar: K1, K2, K6, K7 ve
`feacheck/kalibrasyon.py` ile otomatik üretilen dokuz vaka (Lamé açık uçlu silindir ri/ro = 0,8 / 0,5 / 0,25; Lamé
küre 0,8 / 0,33; dolu mil D = 10 ve 40; boru mil d/D = 0,5 ve 0,85). Geometri cadquery ile, sınır şartları yüz
merkezi/alanıyla, koşu `feacheck kalibrasyon batch` ile arayüzsüz (vaka başına ~30 s).
U = GCI; güvenilir LSR daha büyükse o.

| Durum | Kapsama | En büyük \|hata\| | Kapsamayan vakalar |
|---|---|---|---|
| Önce (Celik GCI, p ∈ [0,5; 4] → Fs 1,25) | 8 / 13 | %0,84 | silindir ince/orta, küre kalın (%−0,84, U %0,21), dolu mil ince (%+0,75, U %0,43) ve kalın (%+0,32, U %0,10) |
| Sonra (p > 2,1 → p = 2, Fs = 3) | 13 / 13 | %0,84 | – (en sıkı: K1 %0,07 / U %0,08) |

Teşhis: kapsamayan beş vakanın hepsinde görünen mertebe kuramsal değerin (kuadratik elemanda gerilme için 2)
üstündeydi (p = 2,6–3,4). Richardson bu durumda hatayı küçümser. Eça & Hoekstra (2014) ve araçtaki LSR'nin zaten
uyguladığı kural GCI'ye de uygulandı. Kural 13 vakanın 11'inde devreye giriyor: gerilme tepeleri bu mesh
aralığında genellikle asimptotik değil.

Dürüst sınırlar:
- Sonuç örneklem içi: kural aynı vakalara bakılarak seçildi (ama serbest parametre yok, literatürdeki kural).
  13/13 için kapsama oranının %95 tek taraflı alt güven sınırı 0,05^(1/13) ≈ %79; %95 iddiası için daha çok vaka gerekir.
- Bant hatayı kapsıyor ama tasarım değeri (ince mesh / ekstrapolasyon) 13 vakanın 4'ünde tam çözümün biraz altında
  (en çok %0,84). İhtiyatlı değer için "değer + U" kullanılmalı; rapor U'yu ayrı verir.
- Regresyon: 25 kıyas/kör vakanın hiçbirinde karar ve güven değişmedi; değişen yalnız bant
  (K2 %0,10 → %0,53, K6 %0,14 → %0,45, delikli plaka %0,19 → %1,27; plakada gerçek hata %1,7, LSR yine gerekli).
- Rapor artık el hesabı farkını ikiye ayırır: sayısal kısım (≤ U) ve kalan model biçimi/referans farkı.

### 4.9 Üçüncü tur: K7 burulma, CTC-03 sac kutu, kendi çizdiğim rover braketi (26.11)

**K7, dolu mil burulması (tam çözüm).** Ø20×150 mil, bir uç ankastre, diğer uca 100 N·m (kıyas kurulumuna moment yükü
eklendi). Saint-Venant burulmasında dairesel kesit çarpılmaz, ankastre uç çözümü bozmaz: τ = 16T/(πd³) = 63,66 MPa,
σvM = √3·τ = 110,27 MPa; dış yüzde uç yer değiştirmesi TL/(GJ)·d/2 = 0,1241 mm.

| | Tam çözüm | feacheck | Fark |
|---|---|---|---|
| σvM | 110,27 MPa | 110,82 MPa | %+0,5 |
| u | 0,1241 mm | 0,1241 mm | %0,01 |

Global tepe 114,3 → 112,4 → 110,8 yavaş iniyor (GCI %8,6, güven düşük, ihtiyatlı değer 120,3); bölge dışı 110,62
(GCI %0,19, tam çözümden %+0,3). İlk koşu bir hata buldu: milin dış yüzeyi silindirik olduğu için araç onu çözülmemiş
radyus sanıp yerel seri açtı. İlk düzeltme (dışbükey yüzlerde seri açma) yanlıştı: CTC-05'in kritik radyusu dışbükeydi
ve gerçekten çözülmemişti. Doğru ayrım davranışta: tepe zaten oturmuşsa (son adımlar eşik/2'nin altında) seri açılmaz.

**NIST CTC-03, 1,9 mm bükülmüş sac kutu (elle kurulum).** Katı elemanla düğüm sınırına sığması için eleman 2,8 mm'ye
büyütüldü: kalınlık boyunca 0,7 eleman, kalite 0,055. Araç "güvenilir" diyordu. Artık kalınlık boyunca 1 elemanın
altında karar "şüpheli" ve sac parça için yüzey (shell) modeli önerilir. İki flanşın ankastresi y yönünde net tepkinin
%23'ü kadar iç kuvvet yarattı; eksen içi aşırı kısıtlama uyarısı doğru verildi.

**Kendi çizdiğim nervürlü rover braketi** (taban 120×60×8, gövde 8 mm, üçgen nervür, gövde–taban R5, Ø12 pim, 4×Ø8,5;
taban ankastre, pime +x 3 kN). Ankastre taban kenarı tekil (q = 0,50) ayrıldı; tasarım değeri bölge dışından 80,6 MPa
(GCI %1,1). R5 radyusu tabana 8 mm uzaklıkta, 23,6 mm'lik dışlama bölgesinin içinde: bu değer o radyusu kapsamaz.
Araç artık tasarım değeri bölge dışından alındığında bunu ve ne yapılması gerektiğini (gerçek bağlantıyı modelle)
açıkça yazar.

**CTC-05.** Bu koşuda global tepe salınımlı çıktı; radyus serisi yeniden çalıştı ama 2,62 → 2,80 → 2,92 MPa ile henüz
yakınsamadı. Karar "şüpheli (mesh gerçekte incelmedi)". Radyus serisi artık global sonuç zayıfken (salınımlı/geniş)
aday olarak değerlendirilir; temiz yakınsamış global seride (delikli plaka) dokunulmaz.

**Radyus serisinin genelleştirilmesi ve tam regresyon.** Radyus serisi artık global sonuç zayıfken de aday: NIST FTC-06'da
global seri %23,6 belirsizlikle değer veremezken bir radyus 9,64 → 9,30 → 9,25 MPa ile yakınsadı (GCI %0,45);
FTC-07'de global mesh bir radyustaki tepeyi kaçırmıştı (15,2 MPa), yerel seri 21,34 → 21,55 MPa buldu. Radyus
tepesinin mesnet/yük yüzüne uzaklığı da ölçülür; etki bölgesindeyse güven düşük ve açıklama: FTC-10'da radyus
ankastre tabana 0,1 mm uzaklıktaydı. Bu turun sonundaki tam regresyonda (25 vaka) referanslı on kıyasın sonuçları
değişmedi.

### 4.8 K6: Lamé kalın küre (26.11)

Kalın cidarlı küre (ri = 50, ro = 100 mm), iç basınç 100 MPa; sekizde bir model, üç simetri düzlemi. Tam çözüm
iç yüzeyde σθ = σφ = p(ro³ + 2ri³)/(2(ro³ − ri³)) = 71,43 MPa, σr = −100 MPa, σvM = 171,43 MPa; iç yüzey yer
değiştirmesi 0,0200 mm.

| | Tam çözüm | feacheck | Fark |
|---|---|---|---|
| σvM (iç yüzey) | 171,43 MPa | 171,24 MPa (4 seviye, GCI %0,14) | %−0,11 |
| u (iç yüzey) | 0,0200 mm | 0,0200 mm | %0,01 |

ZZ adım hızları 2,51 → 2,36 → 2,02: kuadratik elemanın kuramsal hızına iniyor. **İlk koşu iki hata buldu:**
1. Global tepe 170,45 → 170,70 → 171,19 MPa ilerliyordu (adımlar %0,15 / %0,29). Adımlar aynı yönde büyüdüğü
   için "hızlanan artış" kuralı tepeyi "yakınsamıyor" sayıp sabit noktaya (113,9 MPa, %−33,5) düşüyordu. Kurala taban
   eklendi: adımların hepsi eşik/10'un (%0,5) altındaysa değer oturmuş sayılır. 120 ham sonuçta yalnız adımları
   %0,5'in altında kalan yedi seri etkilendi.
2. Bir önceki turda eklenen boy kontrolü parça boyunu yüz merkezlerinden ölçüyordu; küre diliminde merkezler 0–50 mm,
   parça 100 mm. Hacmi "bozuk" sayıp mesh'i 3,3 kat yanlış ölçekledi. Boy artık yüz köşeleriyle ölçülür ve kontrol
   1,5 kat pay bırakır.

### 4.7 Kör test, ikinci tur: NIST setinin tamamı (26.11)

Aynı paketteki diğer parçalar için sınır şartları elle değil, `examples/kor_test_kurulum.py` ile otomatik üretildi:
en büyük düz yüz ankastre, ankastreden en uzak düz yüze 1 kN enine kuvvet. Bu kurulum gerçek kullanımı temsil
etmez; amaç aracın çok farklı geometrilerde (inç birimli dosyalar, yüzlerce delik, bozuk ikinci gövdeler, 1 m'lik
parçalar) tutarlı ve dürüst davranmasıdır. CTC-03'te yüz eşleşmesi belirsiz kaldığı için alınmadı.

| Parça | Araç sonucu | Yorum |
|---|---|---|
| FTC-06 blok | tasarım değeri yok: tepe 9,72 → 8,54 → 7,95 MPa, GCI %23,6 | yakınsıyor ama belirsizlik yüksek; ZZ k = 0,84. İlk koşuda kurulum betiği yükü bulamadı (inç dosyada Mechanical alanı %1,1 farklı): tolerans %2 |
| FTC-07 gövde | "şüpheli (mesh gerçekte incelmedi, oran 1,09)" | parçanın küçük özellikleri mesh'i belirliyor |
| FTC-08 plaka | ankastre tekilliği ayrıldı; bölge dışı 6,28 → 6,43 → 6,46 MPa (GCI %0,86) | doğru davranış |
| FTC-09 sac | **66,71 MPa, GCI %0,09** (önce %6,3, güven düşük) | bölge dışı tepe R6,35 kanal ucundaydı; radyus serisi artık bölge dışı tepe için de çalışıyor ve kapsamlı sonuçla yalnız radyusu okuyor |
| FTC-10 braket | "şüpheli (çapraz kontrol: ZZ tekillik gösteriyor)" | tepe ankastre bölgesinde |
| FTC-11 disk | tasarım değeri yok, açıklayıcı bulgu | 3 mm diskin tabanının tamamı ankastre: her yer mesnet etki bölgesinde |
| CTC-01 plaka | tasarım değeri yok, açıklayıcı bulgu | aynı neden (1170 mm plakanın tabanı ankastre) |
| CTC-02, CTC-04 | "en kaba mesh'te bile düğüm sınırına sığmıyor (157 794 / 154 362 düğüm)" | yüzlerce küçük delik mesh'i belirliyor; ilk koşuda bozuk ikinci gövde yüzünden 4424 / 2986 mm eleman boyu hesaplanmıştı |
| CTC-05 gövde | **2,61 → 2,81 → 2,91 MPa, GCI %4,1** (radyus serisi) | ilk koşuda radyus serisi hiç başlamadı: yüzün kenarlarında yay yoktu; yarıçap yüzün kendisinden okunuyor ve yerel seri bütçeye sığdırılıyor |

Kendi ürettiğim kulak (lug) parçası (80 mm gövde + R20 baş, t = 10, Ø20 pim deliği, 10 kN), iki kurulumla:

| Kurulum | Araç sonucu |
|---|---|
| doğru: taban ankastre, delikten çekme | tepe pim deliği kenarında 77,9 MPa (GCI %0,27), tekillik yok, ZZ k = 1,50; net kesit nominali 50 MPa |
| bilerek hatalı: delik ankastre, tabandan çekme | "Fixed Support silindirik yüze (R ≈ 10 mm)" uyarısı; delik kenarındaki tepe tekil sayılıp dışlandı (41,5 → 49,6 MPa büyüyor); tasarım değeri bölge dışından 29,2 MPa (brüt kesit nominali 25 MPa) |

İkinci turun bulduğu ve düzeltilen altı zayıflık:
1. **Bozuk ikinci gövde** (sıfır ya da tüm kutudan büyük hacim): koşu boyunca bastırılır, sonda geri açılır.
2. **Karakteristik boy sağlamlığı:** V^(1/3) parçanın en büyük boyundan büyükse hacim bozuk sayılır, boyun 1/3'ü alınır.
3. **Bölge dışı tepenin radyusu:** global tepe tekilse tasarım değerinin alınacağı bölge dışı tepe bir radyustaysa o
   radyus yerel olarak çözülür; radyus serisi radyus yüzlerine kapsamlı sonuçla okunur (global tekil tepe karışmaz).
4. **Kenarında yay olmayan radyus:** yarıçap yüzün `Radius` özelliğinden okunur.
5. **Yerel seri düğüm bütçesi:** global boyu büyütmek yetmezse yerel boylar ölçeklenir.
6. **Açıklayıcı mesajlar:** aday kalmadığında ve en kaba mesh bile sığmadığında kullanıcıya neden ve ne yapacağı söylenir.

### 4.5 Kıyaslanan büyüklük: von Mises mi, en büyük asal gerilme mi? (25.11)

Peterson ve Roark'ın Kt değerleri en büyük asal gerilmeye (S1) göre tanımlıdır; araç ise el hesabını tasarım
değeriyle, yani von Mises ile kıyaslıyordu. Tek eksenli tepede (ince levhada delik kenarı, kiriş yüzeyi) ikisi
aynıdır, çok eksenli tepede değildir. Şablona S1 okuması eklendi ve S1 **von Mises tepesinin düğümünde** okunur:
global S1 maksimumu başka bir yerde olabilir (R5'te ankastre kenardan 198 → 217 MPa büyüyordu, tepe düğümünde
199,9 → 200,9). Kt tabanlı referanslar (delikli levha, mil omzu, R5 aralığı) artık S1 ile kıyaslanır.

| Vaka | von Mises | S1 (tepe düğümü) | Referans | Fark (S1) |
|---|---|---|---|---|
| K3 delikli levha | 169,2 | 171,3 | 167,6 | %+2,2 |
| Tam delikli plaka | 127,4 | 130,4 | 125,3 | %+4,1 |
| K4 mil omzu | 152,7 | 168,3 | 148,0 | **%+13,7** |
| L-braket R5 | 185,0 | 200,9 | 168–201 | aralıkta |

- **K4:** S1 radyus serisinde 152,5 → 152,9 → 152,6 → 152,7 → 152,6 (vM) ve 168,6 → 168,3 (S1) ile yaydaki 6 → 32
  elemanda ±%0,1 içinde sabit; mesh kaynaklı değil. FEA'nın kendi uzak alan nominaliyle (79,97 MPa) Kt = 2,10,
  eğri 1,86. Katsayılar bağımsız bir kaynakla (AmesWeb, Pilkey/Roark uydurması) birebir doğrulandı, yani formül
  doğru aktarılmış. Tipton, Sorem & Schmidt'in (Tulsa Üniv.; Machine Design, 2009) FEA çalışması klasik Peterson
  mil omzu değerlerinin %24'e kadar düşük kalabildiğini raporlar; bu vakanın yükleme ve aralığı için o çalışmanın
  sayısı doğrulanmadı. Önceki "%+3,2, geçti" sonucu yanlış büyüklüğün kıyaslanmasından geliyordu.
- **Bağımsız sayısal kontrol (26.11):** aynı mil 2B eksenel simetrik modelle (farklı eleman tipi, düzenli incelen
  mesh, radyusta 0,25 → 0,075 mm, en ince 114 bin düğüm) çözüldü: S1 167,72 → 167,90 → 167,86 → 168,15 → 168,17,
  vM 151,86 → 152,54 MPa. 3B sonuçla (S1 168,3, vM 152,7) ±%0,1 içinde örtüşüyor: FEA değeri sağlam, Kt_FEA = 2,11
  (S1). Yalnız yay kenarı inceltilip global boy sabit tutulunca seri 156–181 MPa arasında salındı (bozuk geçiş
  elemanları); düzenli incelme şart.
- **Literatür:** Aynı geometriyi (D = 60, d = 40 mm) ANSYS eksenel simetrik modelle inceleyen bir çalışma (DAAAM 2011,
  "Determination of the stress concentration factor...") sayısal Kt'nin Pilkey'den en çok %5,4 yüksek çıktığını
  bildiriyor; σmax'ın tanımı (asal ya da eşdeğer) belirtilmemiş. Bizim von Mises farkımız (%3,2) o aralıkta, S1
  farkımız (%13,7) değil. Fotoelastik ölçümde yüzeydeki meridyen gerilmesi ölçüldüğü için Kt'nin tanımı S1'dir; bu
  yüzden doğru kıyas S1 ile, ancak klasik eğriyle aradaki farkın kaynağı bu çalışmada kesinleştirilemedi.
- **Delikler:** %2–4'lük S1 farkı 2B (düzlem gerilme) Kt'nin kalın levhanın orta düzlemindeki 3B artışı içermemesiyle
  tutarlı (t/d = 0,5).
- **R5:** radyus serisi 4 seviyede p = 0,70 ile kalıp GCI %8 veriyordu; yavaş yakınsamada ek seviye kuralıyla 6 seviyeye
  çıktı (111 bin düğüm) ve 185,4 → 185,0 MPa ile oturdu: GCI %0,51.

### 4.6 Kör test: NIST test parçaları (25.11)

Kaynak: NIST MBE PMI doğrulama projesi STEP dosyaları (`nist-pmi-step-files`, 14 MB, nist.gov; "The test cases,
CAD models, and STEP files can be used without any restrictions"). Yalnız "AP203 geometry only" dosyaları kullanıldı;
on bir parçanın hepsi tek gövdeli. Büyük CTC parçaları (1 m'ye kadar) öğrenci düğüm sınırına sığmadığı için iki FTC
parçası seçildi. Sınır şartları tipik bir kurulumdur, parçanın gerçek kullanımı değildir; analitik referans yoktur.
Değerlendirilen: aracın davranışı.

| Parça | Kurulum | İlk koşuda | Düzeltmeden sonra |
|---|---|---|---|
| FTC-09, 190×279×3 mm delikli sac | alt kenar ankastre, üst kenarda 5 kN çekme | 3. seviye 178 bin düğümle sınırın üstünde; yalnız 2 seviye, GCI yok, tasarım değeri yok | seri bütçeye sığdırıldı (3,54 / 2,36 / 1,57 mm, 110 bin düğüm); ankastre kenar tekilliği ayrıldı (q = 1,0); bölge dışı 57,8 → 62,9 → 66,2 MPa, GCI %6,3, güven düşük |
| FTC-10, 158×31×75 mm braket | taban yüzü ankastre, uç yüzde 2 kN düşey | kaba seviyelerde düğüm 30,8k → 32,9k (mesh incelmedi); tepe 9,28 → 9,73 MPa "güvenilir (salınımlı)"; bölge dışı tarama 3000 düğümde boş | etkisiz seviye atlandı; ZZ k = 0,87 ile tekillik işareti → karar "şüpheli"; bölge dışında gerilme 0,75–0,83 MPa: tepe ankastre bölgesinde |

Kör testin ortaya çıkardığı ve düzeltilen dört zayıflık:
1. **Düğüm bütçesi planı yoktu:** ince sacta üçüncü seviye sınırı aşınca GCI hesaplanamıyordu. Artık yalnız mesh
   atılarak düğüm/eleman boyu üssü ölçülür ve seri üç seviye sığacak şekilde büyütülür.
2. **Mechanical mesh'i inceltmeyebiliyor:** küçük özelliklerin eğrilik/yakınlık boyutlandırması global boyu
   bastırınca kaba seviyeler bilgi taşımıyor. Düğüm oranı 1,3'ün altındaki kaba seviyeler atlanır; son iki gerçek
   oran 1,1'in altındaysa karar "şüpheli (mesh gerçekte incelmedi)".
3. **ZZ çapraz kontrolü karara bağlanmamıştı:** tepe tekil sayılmadığı hâlde enerji hatası tekil bölge gösteriyorsa
   karar artık "güvenilir" değil "şüpheli".
4. **Bölge dışı tarama 3000 düğümle sınırlıydı:** gerektiğinde 30 bin düğüme uzar (izleme kapalıyken birkaç saniye).

## 5. Çalışma sırasında bulunan ve düzeltilen hatalar

Doğrulama çalışmasının asıl değeri aracın kendi hatalarını ortaya çıkarmasıdır.

1. **Aynı yönlü aşırı kısıtlama yakalanmıyordu** (öz test, 17.11).
   - İkinci bir Fixed yükün %99,9'unu aldı ve tepe gerilme 183 MPa'dan 65 MPa'ya düştü. Uyarı çıkmadı,
     çünkü iç kuvvet oranı ≈ 1 kaldı.
   - Eklenen kontrol: "toplam tepkinin %5'inden azını taşıyan mesnet".
2. **Simetri düzlemleri yanlış işleniyordu** (kıyas seti tasarımı, 18.11).
   - Frictionless simetri düzlemleri hem dışlama bölgesine hem de "yüksüz mesnet" kontrolüne giriyordu.
   - K1–K4'te gerçek tepe simetri düzlemine değdiği için dışlanacak ve yanlış uyarı çıkacaktı.
   - Frictionless mesnetler artık iki hesaptan da çıkarılıyor.
3. **Çözülemeyen vakalar hata gibi sayılıyordu** (R2 öz testi). Artık ayrı bir "çözülemedi" sonucu var.
4. **Sürtünmesiz mesnet tepkisi yanlış dengeye giriyordu** (K3 kıyası, 24.11).
   - Ansys mesnet tepkisini seçili düğümlerdeki tüm bileşenlerin toplamı olarak verir; iki mesnetin paylaştığı
     kenar düğümündeki tepki ikisinde de görünür. K1, K2 ve K3'te taban düzlemi %2–3'lük sahte teğet tepki taşıdı.
   - K3'te bu, gerçek olmayan "denge hatası %3,35" bulgusuna yol açtı.
   - Düzeltme: sürtünmesiz mesnetin tepkisi yüz normaline izdüşürülüyor (normal Mechanical'dan okunuyor). K3'ün ham
     verisi normallerle yeniden değerlendirildi: denge hatası %0,00.
5. **Radyus serisi düğüm sınırına takılıyordu** (K4 kıyası, 24.11).
   - Seri global boyutu en ince global seviyede sabit tutuyordu; küçük radyuslu, uzun parçada ilk yerel seviye bile
     sınırı aştı.
   - Düzeltme: seri başlamadan en ince yerel seviye yalnız mesh'lenir (çözülmez), sınıra sığana kadar global boyut
     1,5 katına çıkarılır (en çok 4 kez). Uzak alan global seride zaten yakınsadığı için bu güvenlidir; raporda
     yazılır.
6. **Büyük deformasyon uyarısı narin parçada yanlış alarm veriyordu** (K5 kıyası, 24.11).
   - Parça boyu ∛V ile ölçülüyordu: konsolda 34 mm. Oysa boy 200 mm; δ = 2 mm boyun %1'i iken "%5'i aştı" denildi.
   - Düzeltme: mesnet ve yük yüz merkezleri arasındaki en büyük mesafe de hesaplanıyor, büyüğü alınıyor.
7. **Eksen içi aşırı kısıtlama kaçıyordu** (arayüzsüz öz test, K3, 25.11).
   - Yan yüze eklenen Fixed, simetri mesnediyle y yönünde ±3808 N iç kuvvet taşıdı (net tepkinin %30'u): Poisson
     daralması engellendi, tepe 169 → 263 MPa. Toplam oran Σ|R|/|ΣR| = 1,39 (< 3) olduğu için uyarı çıkmadı.
   - Düzeltme: eksen başına iç kuvvet (Σ|R_a| − |ΣR_a|)/2 net tepkinin %10'unu aşarsa uyarı. 90 kayıtlı ham
     sonuçta yalnız bu vakada tetiklendi (yanlış alarm yok).

## 6. Sınırlılıklar

- **Tolerans eşikleri.** Referansın kendi doğruluğuna göre seçildi, istatistiksel bir güven aralığı
  değildir.
- **Model boyutu.** Öğrenci lisansındaki 128k düğüm sınırı, küçük radyuslarda (r/t < 0,2) yakınsamayı
  engelliyor.
- **Okunan sınır şartları ve yükler.**
  - Denge kontrolü yalnız Force yüklerinde otomatik yapılır; basınçlı modellerde atlanır ve raporda
    yazılır.
  - Araç yükü kıyası teker başına eşit yük paylaşımı varsayar; bağlantı kolları için geçerli değildir.
  - Aynı düzlemde bitişik mesnetlerin ortak kenar tepkisi iki kez sayılır; denge hatası büyük görünür (§4.15).
- **Radyus tanıma yüz tipine dayanır.** B-spline yüzde büyüme hızına bakılır; mesh düzensizliği bir tekilliği
  radyus, ya da yavaş yakınsayan bir radyusu tekillik gösterebilir (§4.15).
- **Kapsam.**
  - Kıyaslar tek gövdeli, doğrusal statik, izotrop malzemeli problemlerdir.
  - Temas, plastisite ve montajlar kapsam dışıdır.
- **Geçerleme yapılmadı.** Gerçek parçayla deney karşılaştırması (gerinim ölçer vb.) yapılmamıştır.

## 7. Kaynaklar

- ASME V&V 10-2019, *Standard for Verification and Validation in Computational Solid Mechanics*.
- Celik, I. B. vd. (2008). Procedure for estimation and reporting of uncertainty due to discretization
  in CFD applications. *J. Fluids Eng.* 130(7), 078001.
- Roache, P. J. (1994). Perspective: a method for uniform reporting of grid refinement studies.
  *J. Fluids Eng.* 116(3), 405–413.
- Roache, P. J. (1998). *Verification and Validation in Computational Science and Engineering*.
  Hermosa.
- Eça, L., Hoekstra, M. (2014). A procedure for the estimation of the numerical uncertainty of CFD calculations
  based on grid refinement studies. *J. Comput. Phys.* 262, 104–130 (LSR).
- Zienkiewicz, O. C., Zhu, J. Z. (1987). A simple error estimator and adaptive procedure for practical engineering
  analysis. *Int. J. Numer. Methods Eng.* 24(2), 337–357 (ZZ).
- Williams, M. L. (1952). Stress singularities resulting from various boundary conditions in angular
  corners of plates in extension. *J. Appl. Mech.* 19, 526–528.
- Timoshenko, S. P., Goodier, J. N. *Theory of Elasticity*, kalın cidarlı silindir (Lamé).
- Pilkey, W. D., Pilkey, D. F. *Peterson's Stress Concentration Factors*, 3. bs., Wiley.
- DAAAM International (2011). Determination of the stress concentration factor of shoulder fillet in round bar
  (eksenel simetrik ANSYS): https://www.daaam.info/Downloads/Pdfs/proceedings/proceedings_2011/090.pdf
- NIST, MBE PMI Validation and Conformance Testing, CAD models and STEP files (FTC-09, FTC-10):
  https://www.nist.gov/el/systems-integration-division-73400/mbe-pmi-validation-and-conformance-testing/download-free-cad
- Mraz, S. J. (2009). Shoulder-fillet stresses finesse. *Machine Design*, 9 Ocak 2009 (Tipton, S. M., Sorem, J. R.,
  Schmidt, C. A., Tulsa Üniversitesi, FEA ile mil omzu Kt değerleri): https://www.machinedesign.com/3d-printing-cad/fea-and-simulation/article/21832451/shoulderfillet-stresses-finesse
- AmesWeb, Shoulder fillet in a stepped circular shaft (Pilkey/Roark Kt uydurma katsayıları):
  https://amesweb.info/StressConcentrationFactor/SteppedShaftWithShoulderFillet.aspx
- Young, W. C., Budynas, R. G. *Roark's Formulas for Stress and Strain*, Tablo 17.1.
- Davies, G. A. O., Fenner, R. T., Lewis, R. W. (1993). *Background to Benchmarks*. NAFEMS.
  - LE1 hedef değeri: [Abaqus Benchmarks Guide, LE1](https://abaqus-docs.mit.edu/2017/English/SIMACAEBMKRefMap/simabmk-c-le1.htm)
  - [Altair OptiStruct doğrulama, LE1](https://help.altair.com/hwsolvers/os/topics/solvers/os/nafems_test_problem_le1_r.htm)
