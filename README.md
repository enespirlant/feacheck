# feacheck: Ansys Mechanical için otomatik FEA çözüm doğrulama

[![tests](https://github.com/enespirlant/feacheck/actions/workflows/tests.yml/badge.svg)](https://github.com/enespirlant/feacheck/actions/workflows/tests.yml)

> "Bu FEA sonucuna güvenebilir miyim?" sorusunu tek düğmeyle, ölçülmüş bir belirsizlik ve gerekçeli bir kararla
> cevaplar. (English: [README.en.md](README.en.md))

Ansys Mechanical'da modelini her zamanki gibi kurarsın (geometri, malzeme, mesnet, yük). feacheck düğmesine
basınca araç modeli değiştirmeden sistematik bir mesh serisi çözer ve tek sayfalık bir rapor verir: tepe gerilmesi
**gerçek mi yoksa sayısal bir yapay sonuç mu** (tekillik), sonucun **mesh kaynaklı belirsizliği yüzde kaç**,
tasarımda **hangi değeri** kullanmalısın ve kurulumda **hangi hatalar** var.

| | |
|---|---|
| **9 / 10** kıyas toleransın içinde; 10.su bilinen bir referans sapması | Lamé silindir ve küre, mil burulması, NAFEMS LE1, iki delikli levha, konsol kiriş, iki L-braket ✓; mil omzunda FEA, klasik Peterson Kt'den %13,7 yüksek (literatürde bu eğrilerin %24'e kadar düşük kaldığı raporlanmış) |
| **3 bağımsız** sayısal belirsizlik tahmini ve çapraz kontrol | GCI (Celik 2008), en küçük kareler (Eça & Hoekstra 2014), ZZ enerji normu (Zienkiewicz & Zhu 1987). Delikli plakada GCI %0,19 ile gerçek hatayı (%1,7) kaçırdı (27.11 kuralıyla %1,27, yine dar); LSR'nin h→0 değeri 125,33 MPa, Peterson 125,32 MPa |
| **~30 dk → 34 s** | 116 bin düğümlü dört seviyeli koşu; Mechanical konsolunun satır izleme kipi kapatılarak |
| **Arayüzsüz regresyon** | `feacheck kiyas batch`: 10 referanslı kıyası ve 28 kör testi (13'ü internetten indirilen gerçek parça) STEP'ten kurup Mechanical'da `-b` kipinde koşar; `kiyas oztest` öz test kataloğunu koşar |
| **13 / 13** tam çözümde bant hatayı kapsıyor | 9'u otomatik üretilen 13 tam çözümlü vakada (Lamé silindir/küre, dolu/boru mil) bildirilen belirsizlik gerçek hatayı kapsıyor. Kalibrasyon öncesi 8/13'tü; düzeltme Eça & Hoekstra'nın p > 2,1 kuralı. Örneklem içi sonuç: `feacheck kalibrasyon`. Kuralı görmemiş üç kör sette (22 vaka; elips/üçgen burulma, eğilme+burulma, eğri çubuk dahil): uç etkisinin tepeyi belirlemediği 10 vakanın 10'u kapsandı; uç etkili 12 vakadaki fark sayısal değil, mesnet/yük idealleştirmesi: araç güveni düşürüp mesnet bölgesi dışındaki değeri veriyor, bu değer 12 vakanın 10'unda tam çözüme %1 içinde, kalan ikisi dikdörtgen ve elips burulması: %+2,1 ve %+1,7 (DOGRULAMA §4.11–4.13) |
| **200** birim testi | karar mantığı Ansys olmadan sınanır; yayımlanmış örnekler (Celik Tablo 1, ITTC) yeniden üretilir |

![K3 raporu](docs/gorseller/rapor_k3.png)

## Ne yapar

| Kontrol | Nasıl |
|---|---|
| **Mesh yakınsaması** | 3–4 seviye, r ≈ 1,5, öğrenci lisansının 128 bin düğüm sınırı içinde. GCI + Richardson ekstrapolasyonu; 4+ seviyede en küçük kareler (LSR) ile ikinci tahmin; Structural Error ile enerji normu hata hızı |
| **Tekillik ayrımı** | Tepe gerilmesinin büyüme üssü σ ∝ h^−q ölçülür, tepenin bulunduğu yüz okunur: keskin kenar / sınır şartı kenarı → tekillik (reddedilir), silindirik yüz → çözülmemiş radyus (yarıçapa göre yerel sıklaştırma ile çözülür) |
| **Tasarım gerilmesi** | Karar zinciri: global maksimum → sabit nokta (probe) → dışlama bölgesi dışı; her adımın gerekçesi raporda |
| **Kurulum denetimi** | Kuvvet dengesi (sürtünmesiz mesnette normal izdüşümü), aşırı kısıtlama, mesh kalitesi, kalınlık boyunca eleman sayısı, lineer eleman, varsayılan malzeme, büyük deformasyon, akma aşımı |
| **El hesabı** | 10 hazır şablon (delikli levha, kademeli mil çekme/eğilme/burulma, kiriş, Lamé…); Peterson ve Roark eğri uydurmaları geçerlilik aralığı kontrolüyle |
| **Belirsizlik bütçesi** | Mesh + yük + akma + E toleransları (RSS, ASME V&V 20 yaklaşımı) |
| **Yorulma ön değerlendirmesi** | Shigley: Marin katsayıları, Goodman, Basquin; GCI bandının ömre yansıması |
| **Panel** | Tüm koşular tek sayfada: arama, sıralama, iki koşu karşılaştırması, model başına eğilim |

## Nasıl kullanılır

1. Mechanical'da modelini kur, ağaçta analizine tıkla, feacheck düğmesine bas.
2. **Kontrol ayarları penceresi** açılır: akma dayanımı malzemeden dolu gelir; el hesabı, toleranslar ve yorulma
   isteğe bağlıdır. Çoğu zaman doğrudan "Kontrolü başlat".
3. Rapor tarayıcıda açılır. Masaüstündeki **feacheck paneli** tüm geçmiş koşuları gösterir.

Ayrıntılı kullanım: [docs/KULLANIM.md](docs/KULLANIM.md)

## Doğrulama

Ansys 2024 R1. Geometriler betikle üretildi, araç hiçbir ayar değiştirilmeden çalıştırıldı.

| Vaka | Referans [MPa] | feacheck [MPa] | Büyüklük | Fark | GCI |
|---|---|---|---|---|---|
| K1 Lamé kalın silindir | 233,3 (tam çözüm) | 233,16 | von Mises | %−0,06 | %0,08 |
| K2 NAFEMS LE1 | 92,7 (hedef) | 92,69 | von Mises | %−0,01 | %0,53 ‡ |
| K3 delikli levha | 167,6 (Peterson Kt) | 171,3 | S1 | %+2,2 | %2,85 (LSR %1,0) |
| K4 kademeli mil | 148,0 (Roark/Peterson Kt) | 168,3 (radyus serisi) | S1 | **%+13,7** † | %0,03 |
| K5 konsol kiriş | 277,7 (x = 14,9 mm'de kiriş teorisi) | 278,75 | von Mises | %+0,4 | %0,57 |
| K6 Lamé kalın küre | 171,43 (tam çözüm) | 171,24 | von Mises | %−0,11 | %0,45 ‡ |
| K7 mil burulması | 110,27 (tam çözüm) | 110,82 | von Mises | %+0,5 | %8,6 (bölge dışı 110,62: %0,19) |
| L-braket keskin köşe | 133,3 (kiriş teorisi, köşeden uzakta) | 133,7 | von Mises | %+0,3 | %0,05 |
| L-braket R5 | 168–201 (Peterson Kt / Winkler) | 200,9 (radyus serisi, 6 seviye) | S1 | aralıkta | %0,51 |
| Delikli plaka, tam model, bir uç ankastre | 125,3 (Peterson Kt) | 130,4 | S1 | %+4,1 | %1,27 ‡ (LSR %2,45) |

‡ 27.11 kalibrasyonundan sonra (görünen mertebe p > 2,1 → p = 2, Fs = 3); önceki değerler %0,10 / %0,14 / %0,19. Hiçbir vakanın kararı değişmedi.

**Kıyaslanan büyüklük.** Peterson/Roark Kt'leri en büyük asal gerilmeye (S1) göre tanımlıdır; feacheck bu
referansları von Mises tepesinin düğümündeki S1 ile kıyaslar. Çok eksenli tepede ikisi farklıdır: mil omzunda
vM 152,7, S1 168,3 MPa. Eskiden vM ile kıyaslanan K4 %+3,2 ile "geçiyordu"; doğru tanımla fark %+13,7.
† S1 radyus serisinde yaydaki 6 → 32 elemanda ±%0,1 içinde sabit (FEA Kt = 2,11); bağımsız 2B eksenel simetrik model
de 168,2 MPa verdi. Klasik Peterson mil omzu
eğrilerinin FEA'ya göre %24'e kadar düşük kalabildiği raporlanmıştır (Tipton, Sorem & Schmidt, Tulsa Üniv.);
bu vakanın yükleme/aralığı için o çalışmanın sayısı ayrıca doğrulanmadı. Delik vakalarındaki %2–4 fark, 2B
(ince levha) Kt'nin kalın levhanın orta düzlemindeki 3B gerilme artışını içermemesiyle tutarlı.

K5'te ankastre kenardaki tepe 313 → 356 → 406 → 461 MPa büyüdü (sabit q ≈ 0,37); araç bunu sınır şartı tekilliği
olarak ayırdı ve değeri dışlama bölgesinin dışından aldı. Keskin köşeli L-brakette ölçülen q = 0,497, Williams'ın
90° köşe değeri 0,455. ZZ enerji hatasının azalma hızı bağımsız bir çapraz kontrol veriyor: düzgün vakalarda
k = 2,7–3,2, çözülmemiş radyusta (K4 global) 1,2, ankastre tekilliğinde (K5) 0,95, keskin köşede 0,68 (kuram 0,545). On kıyas ve 28 kör test `feacheck kiyas batch`
ile arayüzsüz Mechanical'da tek komutla yeniden koşulur (referanslı on kıyas ~8 dk). Kıyaslar, öz test ve kör testler araçta 20 hata buldu; hepsi düzeltildi ve DOGRULAMA'da tek tek yazılı.
**GCI'nin iyimser kaldığı vaka.** Tam modelli delikli plakada GCI son üç seviyeden p = 3,8 bulup belirsizliği %0,19'a indirdi; gerçek hata %1,7. Dört seviyenin hepsine uydurulan LSR'nin h→0 değeri 125,33 MPa, Peterson 125,32 MPa. 27.11 kalibrasyonundan sonra GCI bu vakada p'yi 2'ye indirip Fs = 3 alıyor ve %1,27 veriyor: daha dürüst ama hâlâ %1,7'nin altında. Çapraz kontrol bunu yakalar, güveni düşürür ve LSR bandını kullanır:

![delikli plaka çapraz kontrol](docs/gorseller/rapor_plaka.png)

Ayrıntı: [docs/DOGRULAMA.md](docs/DOGRULAMA.md) · Öz test kataloğu: [docs/HATA_KATALOGU.md](docs/HATA_KATALOGU.md)

## Panel

Tüm koşular tek sayfada; iki koşuyu yan yana karşılaştırma ve model başına eğilim:

![panel](docs/gorseller/panel.png)

## Kör test: gerçek tasarım parçaları

NIST'in serbest kullanımlı test parçalarından ikisi (FTC-09 ince delikli sac, FTC-10 braket) referanssız koşuldu. Kıyas
setinde görünmeyen dört zayıflık çıktı ve düzeltildi: düğüm bütçesine göre seri planı, Mechanical'ın inceltmediği
kaba seviyelerin atlanması, ZZ çapraz kontrolünün karara bağlanması (FTC-10'da tepe ankastre bölgesinde: karar
"şüpheli"), bölge dışı taramanın genişletilmesi. Ayrıntı: [docs/DOGRULAMA.md](docs/DOGRULAMA.md) §4.6.

İkinci turda setin geri kalanı (10 parça, sınır şartları `examples/kor_test_kurulum.py` ile otomatik) koşuldu. İnç
birimli dosyalar, yüzlerce delikli 1 m'lik parçalar ve içe aktarmada oluşan bozuk ikinci gövdeler altı yeni zayıflık
ortaya çıkardı, hepsi düzeltildi. Örnek: FTC-09'da tasarım değerinin alındığı tepe bir kanal ucu radyusundaydı; artık
o radyus da yerel sıklaştırmayla çözülüyor (GCI %6,3 → %0,09). §4.7.

## Örnek raporlar

| Keskin köşe (tekillik ayrıldı, köşe hariç 133,7 MPa) | R5 radyus (yerel sıklaştırmayla yakınsadı) |
|---|---|
| ![keskin köşe](examples/reports/lbraket_keskin_kose.png) | ![R5](examples/reports/lbraket_r5_radyus.png) |

## Belgeler

- [docs/MAKALE.md](docs/MAKALE.md): teknik rapor (yöntem, doğrulama, performans, sınırlar, kaynakça)
- [docs/NASIL_CALISIR.md](docs/NASIL_CALISIR.md): yöntemin adım adım anlatımı ve formüller
- [docs/KULLANIM.md](docs/KULLANIM.md): kurulum, pencere, rapor okuma, el hesabı, ayarlar
- [CHANGELOG.md](CHANGELOG.md)

## Kurulum (Windows)

```
conda create -n cadfea python=3.12 -y
conda activate cadfea
pip install -e .
feacheck setup
```

`feacheck setup`, Mechanical'a yapıştırılacak tek satırı ve masaüstü kısayollarını üretir:

```
execfile(r"C:\Users\<kullanıcı>\feacheck\feacheck_button.py")
```

Düğme her çalıştığında en güncel kodu kendisi üretir. Kıyas seti: `feacheck kiyas hazirla`.

## Mimari

```
Mechanical (IronPython 2.7)                      CPython 3.12
┌───────────────────────────────┐  raw.json  ┌─────────────────────────────────────┐
│ giriş penceresi (WinForms)     │ ─────────► │ analysis.py  karar mantığı, tekillik │
│ mesh serisi → çözüm → okuma    │            │ gci.py / lsr.py  belirsizlik         │
│ tepkiler, yüz tipleri, SERR    │            │ sablonlar.py / handcalc.py  el hesabı│
└───────────────────────────────┘            │ uncertainty.py / fatigue.py          │
                                             │ report.py → HTML,  panel.py → panel  │
                                             └─────────────────────────────────────┘
```

Karar mantığı Mechanical dışında olduğu için Ansys açmadan test edilir.

## Sınırlar

**Kapsam: tek parça, doğrusal statik mukavemet analizi** (katı eleman, izotrop malzeme). Montaj ve temas, plastisite,
büyük deformasyon, ısıl, modal ve dinamik analizler kapsam dışıdır. Araç bunları çözmeye çalışmaz. Kapsam dışı
bir modelde (örneğin bağlantısız çok gövde) nedenini söyleyen bir bulgu verir.

Araç *doğrulama* yapar: denklem bu mesh'te doğru çözüldü mü? Modelin gerçek parçayı temsil edip etmediğini
(*geçerleme*) ölçmez. Malzeme, yük ve mesnet yanlış girilirse sonuç tutarlı görünür ama yanlış olur.

Ölçülmüş sınırlar:

- Öğrenci lisansındaki 128 bin düğüm sınırında ince sac parçalar çoğu zaman çözülemez; araç bunu yazar.
- Yüksek gerilmeli bölgenin tamamı mesnet etki bölgesindeyse tasarım değeri verilmez.
- Ankastre uca yakın tepeler mesnedin idealleştirmesine bağlıdır. Araç güveni düşürür ve bölge dışındaki değeri
  verir: kör setlerde 12 vakanın 10'unda tam çözüme %1 içinde. Dikdörtgen kesit burulması %+2,1 ile istisna
  (DOGRULAMA §4.13).

## Lisans

MIT, bkz. [LICENSE](LICENSE). Mühendislik kararı için tek başına yeterli değildir.
