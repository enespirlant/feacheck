# feacheck — Ajan günlüğü

## 2026-11-21 (yol haritasından 3 görev, ajan çalıştırması)
**Yapılanlar**
- Belirsizlik bütçesi (`feacheck/uncertainty.py`): GCI + yük/akma/E toleransları RSS ile (ASME V&V 20 yaklaşımı).
  Gerilme bandı, emniyet katsayısı alt sınırı, deformasyon. E yalnız deformasyona girer (kuvvet yüklü doğrusal model).
- Yorulma ön değerlendirmesi (`feacheck/fatigue.py`, Shigley Bölüm 6): Marin katsayıları, Goodman, Basquin; GCI
  bandının iki ucundaki ömür. Örnek: Sut 770, Se 262 MPa, σ = 300 ± %5 → ömür 2,4·10⁵–5,2·10⁵ çevrim.
- Varsayılan malzeme uyarısı: modelde 'Structural Steel' varsa raporda uyarı.
- Girişler elhesap.yaml'da (yuk_toleransi, akma_toleransi, e_toleransi, yorulma: {...}); raporda iki yeni bölüm.
  10 yeni test (Marin katsayıları ve RSS elle; S-N eğrisi 10³/10⁶ uç noktaları). 120 test geçiyor.

**Doğrulanmadı:** f kesri eğri uydurması (Sut > 490 MPa) kitaptaki şekille karşılaştırılmadı.

## 2026-11-18 (doğrulama çalışması, ajan çalıştırması)
**Yapılanlar**
- Kıyas seti K1–K5: geometri (`examples/make_kiyas.py`), referanslar ve sınır şartları (`feacheck/kiyas.py`),
  Mechanical kurulum scripti, `feacheck kiyas hazirla/ozet`. NAFEMS LE1 hedefi (92,7 MPa) Abaqus ve Altair
  doğrulama kılavuzlarından teyit edildi. Testler: referanslar elle, BC yüzleri cadquery geometrisiyle birebir.
- Kıyas tasarımında hata bulundu ve düzeltildi: Frictionless simetri düzlemleri dışlama bölgesine ve yüksüz mesnet
  kontrolüne giriyordu.
- `docs/DOGRULAMA.md`: tez düzeninde yöntem, kıyas matrisi, mevcut sonuçlar (L-braket, keskin köşe q = 0,497 vs
  Williams 0,455), sınırlılıklar, kaynaklar.

**Kullanıcı yapacak:** beş kıyas parçasını Ansys'te koş (`feacheck_kiyas.py`), sonra `feacheck kiyas ozet`.
**Ansys'te denenmedi:** kurulum scripti (AddFrictionlessSupport, AddPressure, bileşenli Force, yüz eşleme).

## 2026-11-17 (buton + araç yükü penceresi Ansys'te)
**Yapılanlar**
- R5 modelinde buton koşusu: pencereye 1 (düşey) girildi, `yuk_tipleri.txt` model adına `duzey` yazdı.
  Rapor: 183,6 MPa (GCI %8, el hesabı 168–201 içinde), "Araç yükü" satırı sarı, 1000 N / 215 N = 4,65
  "çok ihtiyatlı". Araç yükü özelliği artık Ansys'te doğrulandı.
- Raporda "çekiş sınırı" notu yalnız çekiş kıyasında gösteriliyor (düşey kıyasta anlamsızdı).

## 2026-11-15 (ajan çalıştırması 1)
**Yapılanlar**
- Faz 1a koşuları (keskin köşe 133,7 MPa; R5 "çözünürlük yetersiz") doğru adla golden teste bağlandı.
  Cihazdaki `lbraket_r5_v2.json` ve `lbraket_keskin_v2.json` adları birbirinin tersiydi.
- Radyus yüzüne otomatik yerel sıklaştırma: global seri bitince tepe eğri bir yüzdeyse ve radyusta
  < 8 eleman varsa, global boyut sabit tutulup o yüze R/4 → R/6 → R/9 yerel boyutla ek seri çözülüyor.
  Seri yakınsar ve tepe radyusta kalırsa tasarım gerilmesi oradan (güven "orta"); yakınsamazsa gösterge
  değer bu seriden. Rapora rozet, GCI satırı ve "Radyus yerel sıklaştırma serisi" tablosu eklendi.
  Ayar: `radyus_siklastirma: true` (ayarlar.yaml).
- Dışlama bölgesi: Lc/2 yerine en büyük mesnet/yük nesnesinin √(yüz alanı); alt sınır 2·h0, üst sınır Lc/2.
  Mevcut 9 gerçek vakada karar değişmedi; ince parçalarda (ör. 500×40×3) bölge 19,6 → 11 mm.
  Şablondaki IronPython kodu CPython fonksiyonuyla test içinde karşılaştırılıyor.
- Testler: 29 → 38 (hepsi geçiyor). Radyus serisi testleri SENTETİK veriyle (fixture'da işaretli).

**Takılanlar / dikkat**
- Radyus serisi Mechanical'da hiç çalıştırılmadı; API çağrıları (AddSizing, PlotData) mevcut kodla aynı
  kalıpta ama gerçek koşu şart.
- Cihazda git kullanılamıyor (silme izni yok → kilit dosyaları); geçmiş ajan ortamında tutuldu.

**Sıradaki**
1. Ansys'te R5 koşusu → gerçek radyus serisi verisi → golden test (görev 12)
2. Görev 4: R5 için Peterson el hesabı
3. Görev 6–7: eleman derecesi ve kalınlıkta eleman sayısı uyarıları

## 2026-11-15 (ajan çalıştırması 2) — ilk gerçek radyus serisi
**Sonuç:** Radyus serisi Mechanical'da sorunsuz çalıştı (188,5 s). Yerel seri 178,4 → 179,5 → 181,9 MPa,
tepe her seviyede radyusta. Araç önce "yerel seri de yakınsamadı" dedi: artışlar %0,6 ve %1,3 olduğu
için ε oranı testi bunu "ıraksıyor" sayıyordu.
**Düzeltme:** Iraksayan görünen ama her adımı ≤ eşik/2 (%2,5) olan seriler artık "güvenilir (küçük
değişim)", güven düşük, belirsizlik = son üç değerin aralığı × 1,25. Tekillik bu kurala takılmaz
(r = 1,5'te tekillik adım başı > %4). Gerçek koşu golden teste eklendi.
**R5 sonucu:** tasarım gerilmesi 186,2 MPa (ince 181,9 ± %2,4), GK 1,34. Köşe hariç 133,7 MPa ile
Kt ≈ 1,36–1,40. Önceki "185–195" beklentisinin alt ucu; Peterson abağıyla teyit gerekiyor (görev 4).
**Gözlem:** Global en ince mesh (radyusta ~4 eleman) 183,1 verdi, yani yerel serinin hepsinden yüksek.
Kaba mesh'te radyusun çokgen gibi temsil edilmesi tepeyi biraz şişiriyor olabilir; kesin değil.

## 2026-11-15 (ajan çalıştırması 3)
- **R5 el hesabı (görev 4):** L köşesi için Peterson'da birebir abak yok, iki sınırla kıstırıldı.
  Alt: kademeli düz çubuk omuz radyusu, eğilme, Peterson eğri uydurması (h/r = 12, 2h/D ≈ 0,92) → Kt ≈ 1,27,
  σ ≈ 168 MPa. Üst: Winkler eğri kiriş iç lifi (ri = 5, ro = 15) → 198 + 3,3 ≈ 201 MPa.
  feacheck 181,9 (ihtiyatlı 186,2) MPa: aralığın içinde. Golden testte sabitlendi. Bu bir sınırlama,
  % düzeyinde doğrulama değil; daha sıkı referans için yayınlanmış bir L-köşe FEA/deney çalışması gerekir.
  Kaynak (formül): amesweb.info, Peterson/Pilkey omuz radyusu eğri uydurmaları.
- **Görev 6–7:** Mesh eleman derecesi okunuyor; Linear ise bulgu. Etkin kalınlık / en ince eleman < 2 ise
  "kalınlık boyunca az eleman" bulgusu. L-brakette ≈ 3,7 eleman (uyarı yok).
- Testler: 42.
**Sıradaki:** görev 8 (mesnet başına tepki, iç kuvvet oranı), görev 9 (deliğe Fixed uyarısı), sonra rover pilotu.

## 2026-11-15 (ajan çalıştırması 4, dar bütçe: 1 görev)
- **Görev 8:** Her mesnedin tepkisi ayrı okunuyor; iç kuvvet oranı Σ|R_i|/|ΣR_i| hesaplanıyor. En az iki
  mesnet varken oran > 3 ise "mesnetler birbirine karşı çalışıyor / aşırı kısıtlama olabilir" bulgusu
  (karar değil, soru olarak). Raporda denge bölümüne mesnet tablosu. Eşik 3 geçici; hata kataloğuyla ayarlanacak.
- Mechanical tarafı (reactions_by_support) Ansys'te henüz denenmedi. Testler: 43.
**Sıradaki:** görev 9 (silindirik yüze Fixed uyarısı), görev 10 (hata kataloğu), rover pilotu.

## 2026-11-15 — ajan çalıştırması 5 (tek görev, %10 bütçe)
- Görev 9: Şablon artık her mesnet/yük yüzünün yüzey tipini (`surface`) ve kenar yarıçaplarını kaydediyor.
  Analiz, bastırılmamış bir Fixed Support silindirik/konik/torus yüze uygulanmışsa bulgu üretiyor
  (yarıçapla birlikte; Cylindrical Support / ön yük + temas / rondela izi önerisi). Eski JSON'larda alan
  yoksa uyarı çıkmıyor. Test eklendi, 44 test geçiyor.
- Doğrulanmadı: `SurfaceType` değerinin Mechanical'da "Cylinder" içeren bir ad döndürdüğü (radyus
  hedeflemesinde aynı özellik kullanılıyor ve çalışıyordu, o yüzden düşük risk).
- Sıradaki: 10 (hata kataloğu), 11 (PyMechanical yolu), README + demo (LinkedIn hazırlığı).

## 2026-11-15 — ajan çalıştırması 6 (tek görev)
- Görev 14: İngilizce README (amaç, yöntem, 5 doğrulama vakası, kurulum, sınırlamalar, kaynaklar; "verification, not validation" açıkça yazıldı). Türkçe README'deki "test ediliyor" satırı gerçek sonuçlarla değiştirildi.
- Sıradaki: 15 (demo raporları), 10 (hata kataloğu), 11 (PyMechanical yolu).

## 2026-11-15 — ajan çalıştırması 7 (3 görev; kullanıcı bütçe sınırını kaldırdı)
- Görev 15: `examples/reports/` altına 4 demo rapor (keskin köşe, R5, delikli plaka, aks) + 2 ekran görüntüsü;
  `examples/make_reports.py` ile yeniden üretilir. README'lere eklendi.
  Bu sırada hata bulundu ve düzeltildi: radyus yerel seriyle çözüldüğünde rapor hâlâ "ÇÖZÜNÜRLÜK YETERSİZ … tasarım
  değeri olarak kullanılmaz" bulgusunu gösteriyordu (rozetle çelişki). Test eklendi.
- Görev 11: `feacheck converge` artık butonla aynı `template_cfg` yapılandırmasını kullanıyor: boyutları kendisi
  hesaplamıyor (şablon kalınlık sınırını uyguluyor), ayarlar.yaml (seviye, oran, düğüm limiti, GCI eşiği,
  radyus seçenekleri) uygulanıyor; raporda gerçekten kullanılan boyutlar görünüyor. Sahte oturumla test edildi.
- Görev 13: Radyus serisinde değişim gürültü düzeyinde (≤ eşik/2) ama yönü belirsizse (salınım ya da son adım
  büyüyor) 4. seviye çözülüyor (`radyus_ek_seviye: true`). Gerçek R5 serisi (178,4 → 179,5 → 181,9) bunu tetikler.
  GCI son üç seviyeden; raporda not. 48 test geçiyor.
- Ansys'te denenmedi: 4. seviye ve silindirik yüz uyarısı. Bir sonraki R5 koşusu ikisini de sınar.
- Sıradaki: 10 (hata kataloğu: bozuk modeller + beklenen sonuç tablosu), 5 (R1/R2 STEP), rover pilotu.

## 2026-11-15 — ajan çalıştırması 8 (3 görev)
- Rapor sayfası yeniden tasarlandı: üstte tek cümlelik hüküm ve kullanılacak sayı, reddedilen ham tepe /
  tasarım değeri / akmayı aynı eksende gösteren gerilme cetveli, 6 maddelik kontrol listesi, bulgular;
  karar izi, GCI, mesh seviyeleri, sınır şartları, denge ve ayarlar katlanır "Teknik ayrıntılar"da.
- Kullanıcı "5 mesh seviyesi?" diye sordu: düğüm limiti en ince mesh'i sabitlediği için 5 seviye en kaba mesh'i
  asimptotik bölgenin dışına iter. Yerine global seride uyarlamalı 4. seviye eklendi (aday değer gürültü
  düzeyinde ama yönü belirsizse ve sonraki seviye limite sığıyorsa). 12 gerçek koşudan yalnız birini tetikler.
  Sıfır değişimin "belirsiz" sayılması hatası test sırasında bulunup düzeltildi.
- Hata kataloğu `docs/HATA_KATALOGU.md`: 12 vaka (nasıl bozulur / beklenen sonuç / test durumu) ve
  yakalanamayan hatalar. Akma aşımı ve büyük deformasyon için test eklendi. 51 test geçiyor.
- Sıradaki: katalog vakalarının Ansys koşuları (kullanıcı), ondalık virgül, rover pilotu.

## 2026-11-15 — ajan çalıştırması 9 (kullanıcı: rapor daha ayrıntılı ve görsel olsun)
- Yeni `feacheck/report_viz.py` (bağımlılıksız SVG): eleman boyuna karşı yakınsama grafiği (ham tepe vs tasarım
  büyüklüğü, h→0 ekstrapolasyonu, GCI bandı), büyüme üssü q göstergesi (yakınsıyor / çözünürlük / tekillik,
  0,455 keskin köşe işareti), iki izdüşümlü konum haritası (mesnet/yük yüzleri, dışlama bölgeleri, ham tepe,
  tasarım noktası), denge ve mesh çubuk grafikleri, radyus serisi grafiği.
- Rapor: bölüm gezinmesi, özet sayılar, her kontrolün ne anlama geldiği, GCI hesabı gerçek sayılarla adım adım,
  tüm büyüklükler tablosunda seviye değerleri ve tasarım satırı vurgulu, Türkçe ondalık virgül, baskı stili.
- Ekran görüntüsüyle gözden geçirilip düzeltilenler: etiket çakışması, sıfır eksenlerde gürültü değerleri,
  bilimsel gösterim, küçük değişimlerin eksen ölçeğiyle abartılması. 51 test geçiyor.

## 2026-11-15 22:30 — R5 gerçek koşusu (4 seviye) ve düzeltme
- Ansys'te ilk kez çalışan ve doğrulanan: yüzey tipi (GeoSurfacePlane), mesnet başına tepki (1000 N),
  eleman derecesi (ProgramControlled), radyus 4. seviye (21 eleman/yay, 83 bin düğüm), yeni rapor.
- Bulunan hata: radyus serisi 178,4 → 179,5 → 181,9 → 186,2; adımlar aynı yönde ve büyüyor. "Küçük değişim"
  kuralı bunu gürültü sayıp güvenilir diyordu (önceki 3 seviyeli koşuda da 181,9'u yanlışlıkla kabul etmişti).
  Kural düzeltildi: salınım ya da küçülen adım gerekiyor. Gerçek 4 seviyeli koşu fixture olarak eklendi,
  eski yanlış kararı kodlayan testler yeniden yazıldı, README/demo düzeltildi.
- Olası neden ve önlem: yalnız yüzey inceldiği için radyus altındaki hacim kaba. Radyus serisinde mesh
  büyüme oranı 1,2'ye düşürülüyor (Mesh.GrowthRate; sonra eski haline dönüyor). Ansys'te denenmedi.

## 2026-11-15 22:40 — büyüme oranı etkisiz kaldı
- 22:34 koşusu: radyus serisi değerleri ve düğüm sayıları önceki koşuyla birebir aynı; Mesh.GrowthRate hatasız
  atandı ama "Use Adaptive Sizing = Yes" iken yok sayılıyor. Rapor yine de "büyüme oranı 1,2" yazıyordu.
- Düzeltme: seri boyunca UseAdaptiveSizing = False (sonra geri yükleniyor); rapor istenen değeri değil Ansys'ten
  geri okunan değeri ve adaptive sizing durumunu yazıyor; bulgu metni buna göre değişiyor. Gerçek koşu fixture
  olarak eklendi. 52 test geçiyor.

## 2026-11-15 22:45 — ajan çalıştırması (kullanıcı yokken, 3 görev)
- GCI kodu Celik vd. (2008) Tablo 1 örneğini birebir üretiyor (p 1,537 / φ_ext 6,1682 / e_a %1,50 / e_ext %1,71 /
  GCI %2,17); kalıcı test. Çıktıya ve rapora e_ext eklendi.
- handcalc.py: kiriş, burulma, sehim, von Mises, Winkler (198,05 MPa = önceki el hesabı), delikli levha Kt
  (Heywood; 2,506 → 125,3 MPa), mil omzu Kt (Roark Tablo 17.1 / Pilkey uydurması, kaynak amesweb; grafiklerle
  ±%7). Aralık dışı ValueError. elhesap.yaml (model adı eşleşmesi) → rapor karşılaştırması; uyuşmazsa bulgu.
- Rapor: cetvel gösterge değeri ve el hesabı bandını da çiziyor; "El hesabı" kontrol satırı ve bölümü.
  Demo raporlarının el hesapları handcalc ile üretiliyor. 59 test geçiyor.

## 2026-11-15 23:10 — R5 yakınsadı
- Adaptive sizing kapatılınca büyüme oranı uygulandı (radyus düğümleri 30.297 → 52.355; önce 33.486 → 83.204).
  Radyus tepesi 181,9 → 179,8 → 182,0 → 183,6: son üç seviye yakınsıyor, p = 0,695, ext 188,5.
- Yeni kurallar: (1) 0,5 ≤ p < 1 → Fs = 3 ("low_order", Roache 1998), güven düşük, ihtiyatlı değer GCI bandının
  üstü; (2) yakınsayan seride GCI ≤ 2 × eşik → "güvenilir (geniş belirsizlik)", düşük güven; (3) 4+ seviyede
  erken yön değişimi notu. Diğer tüm fixture'larda tasarım değeri değişmedi.
- R5 sonucu: ince 183,6, ihtiyatlı 198,3 MPa (GCI %8), GK 1,26, el hesabı 168–201 içinde, Kt ≈ 1,37. 60 test.

## 2026-11-17 02:30 — ajan çalıştırması (3 görev)
- 16.11 R5 koşusu 15.11 23:04 koşusuyla birebir aynı (düğüm, gerilme son haneye kadar) → tekrarlanabilirlik testi.
- Düz `pytest` artık yeşil: cadquery yoksa boru hattı testleri atlanıyor (importorskip). GitHub Actions iş akışı
  (ubuntu + windows, Python 3.10/3.12; yalnız pyyaml + pytest). Ansys/mcp/cadquery engellenmiş ortamda doğrulandı.
- Montaj bağlantıları: şablon Connections altındaki temas bölgelerini (tip, kaynak/hedef yüzler), mafsalları, kiriş
  bağlantılarını ve gövde sayısını okuyor (ANSYS'TE DENENMEDİ). Analiz: bağlantısız çok gövde, bonded temas,
  doğrusal olmayan temas, tepe temas yüzü yakınında. Rapor tablosu, katalog 13–14. Sentetik testler.
- Bulgu/karar izi/not metinlerinde Python biçimli sayılar Türkçeye çevriliyor; sayı gruplarında ';' ayırıcı.
- 63 test geçiyor (+1 atlanan).

## 2026-11-17 03:00 — ajan çalıştırması (kullanıcı "tamamen özgürsün", 3 görev)
- Öz test: build_selftest şablonun son çağrısını 6 vakalık döngüyle değiştirir (temel, lineer, yuk_x5, ikinci_fixed,
  egri_yuze_fixed, mesnetsiz); her vaka try/finally ile geri alınır; CFG vakalar arası derin kopyayla sıfırlanır (şablon
  sizes_mm listesine yerinde ekleme yapıyordu). `feacheck katalog` geçti/kaldı özeti. setup ikinci düğmeyi kurar.
  Sentetik klasörle test: 5 geçti + 1 ölçüm.
- 0.2.0: CHANGELOG (her düzeltme gerçek koşuya bağlı), KULLANIM.md, --version, rapor altbilgisi.
- NASIL_CALISIR.md: tüm modüller, gerekçeler, R5 hikâyesi, 10 soru, 60 sn anlatım. Rehberi yazarken büyüme üssü
  göstergesinin bölgeleri (0,3 eşiği) ile karar mantığı (q > 0,1 + yüz tipi) arasında tutarsızlık bulundu, düzeltildi.
- 66 test geçiyor (+1 atlanan).

## 2026-11-17 — ajan çalıştırması (PC, kullanıcı uyurken, 3 görev)
- PC kopyası git deposu yapıldı (önceki commit geçmişi bundle'da, PC'de yok). .gitignore: *.tgz, *.bundle, egg-info, .feacheck/.
- Görev 5: `examples/make_lbraket.py`; ölçüler L_braket_R5.step'ten ölçüldü (80×70, t 10, W 30). R0/R5 yeniden üretimi
  orijinalle birebir (V 42000 / 42160,95 mm³, radyus yüzü 235,62 mm²). `parts/L_braket_R1.step`, `R2.step` yazıldı.
- Rover pilotu: `rover_wheel_loads` + `rover_girdi.yaml` (veri klasörüne de kopyalandı). k_dyn 2,5, μ 0,8, μy 0,5 varsayım.
- 89 test geçiyor (PC'de cadquery var, atlanan yok).

## 2026-11-17 — araç yükü kıyası (kullanıcı: "her seferinde form doldurmayayım")
- Karar: ayrı arayüzlü program yok; araç bilgisi bir kez `arac.yaml`'a, parça bilgisi modelden. Buton yalnız kuvvetin
  türünü sorar ve hatırlar. `feacheck/vehicle.py`, `finalize --yuk-tipi`, rapor satırı.
- Dünkü `rover_girdi.yaml` formu kaldırıldı (`?` YAML'da geçersizdi); yerine `examples/arac.yaml`. Veri klasörüne
  `arac.yaml` yazıldı. Veri klasöründeki eski `rover_girdi.yaml` silinmedi (silme izni yok), kullanılmıyor.
- Buton penceresi ANSYS'TE DENENMEDİ (ASCII + sözdizimi testli).
- 94 test geçiyor.

## 2026-11-17 16:00 — ilk Ansys son kontrolleri
- Öz test iki kez 2 vakadan sonra durdu (temel, lineer tamam; özet yok). Neden: yuk_x5 vakasındaki hata yakalanmıyordu,
  tüm döngü düşüyordu. Düzeltme: her vaka kurulumu genel hatada "atlandı (neden)" olur, döngü sürer; yük x5 önce
  SetDiscreteValue ile dener, olmazsa listeyle; hata olursa değiştirdiği alanları geri alır. ANSYS'TE TEKRAR DENENECEK.
- R1 (yeni STEP): radyus serisi 354,8 → 357,9 → 365,6 MPa, tepe radyus ortasında; 4. seviye düğüm limiti (191 751).
  Hüküm "yakınsamıyor, gösterge 365,6". Winkler el hesabı ≈ 350 MPa (%4,5). Golden test eklendi.
- İlk R1 denemesi UnderDefined ile durdu (muhtemelen mesnet henüz atanmamıştı); ikinci deneme sorunsuz.
- R2 ve araç yükü penceresi henüz koşulmadı (arac.yaml boş).
- 95 test geçiyor.

## 2026-11-17 — araç yükü düzeltmesi (kullanıcının araç programıyla karşılaştırma)
- Çekiş ortalama teker yüküyle hesaplanıyordu (59 N); en zor durumda en yüklü teker daha fazla taşır. `k_teker`
  (en yüklü / ortalama) ve doğrudan `cekis_tasarim` eklendi. Gerçek araç: 45 kg, 6 teker, Ø216, M365 göbek motoru
  16 N·m → çekiş 148 N (temkinli; engel 86 N), k_teker 1,17 (rampada fren).
- Verim torku tekrar çarpıyordu; artık yalnız dişli kaybı (milde ölçülen torkta 1). "Aks momenti" adı yanlıştı:
  Fx·r teker torkudur → `T_teker_Nmm`.
- L-braket 1000 N: düşey tasarım 215 N'a göre 4,65× → "çok ihtiyatlı" (değişmedi). 97 test geçiyor.

## 2026-11-17 17:00 — öz test Ansys'te tamamlandı
- Düzeltilmiş öz test: 5 geçti + 1 ölçüm. Temel R5 179,8 → 182,0 → 183,6 (üçüncü kez birebir). Yük ×5 çalıştı (−5000 N).
- ikinci_fixed ölçümü bir açık gösterdi: ikinci Fixed (yan yüz, y = 30) 1000,65 N, asıl Fixed 0,9 N; tepkiler aynı yönde
  → iç kuvvet oranı 1, uyarı yok; tepe 183 → 65 MPa (tehlikeli iyimser). "Mesnet neredeyse yüksüz" (pay < %5) eklendi;
  vaka artık geçti/kaldı. Gerçek koşu golden test: 6 geçti, 0 kaldı.
- R2 + araç yükü penceresi hâlâ koşulmadı. 97 test geçiyor.

## 2026-11-17 17:15 — öz test R2'de
- Kullanıcı öz testi R2 modelinde koştu (buton değil). Temel: radyus serisi 253,3 → 261,0 → 260,6 MPa, Winkler 255,7 (%1,9).
  Seri R5 / R2 / R1 Winkler (M = F·60 mm) ile tutarlı: 183,6/186,1; 260,6/255,7; 365,6/349,9.
- ikinci_fixed ve egri_yuze_fixed Ansys'te NotSolved (anında, çözüm süresi yok); neden bilinmiyor, Mechanical mesajları
  görülmedi. Öz test artık bunları "kaldı" değil "çözülemedi" sayıyor. Golden test: 4 geçti, 0 kaldı, 2 çözülemedi.
- Butondaki araç yükü penceresi hâlâ denenmedi. 98 test geçiyor.

## 2026-11-25
- Hız testi 3: yavaşlığın kaynağı mesnet yüzüne mesafe taraması (Mechanical konsolunda tek mesafe ~0,5 ms; 3000 düğüm × 708 nokta ≈ 25 dk). Izgara (grid) aramasıyla değiştirildi; kesin mesafe yalnız kaydedilen düğümlerde hesaplanıyor. Tam taramayla eşdeğerlik testi eklendi (124 test geçti). K3 ile süre doğrulaması bekliyor.
- K3 yeniden koşusu: toplam 670 s (önce ~30 dk), sonuç değişmedi (169,2 MPa, el hesabı %+1,0). İnce seviyede tepe taraması hâlâ 299 s: dışlama bölgesi parçaya göre büyük, komşu hücreler yüzlerce nokta içeriyor. Kontrol "h içinde nokta var mı" sorusuna çevrildi, ilk yakın noktada duruyor; kesin mesafe yalnız kaydedilen 3 düğümde. K3 ile doğrulama bekliyor.
- K3: 531 s. Hız testi 4 asıl nedeni buldu: Mechanical konsolu sys.settrace ile her satırı izliyor (döngü turu 0,13 ms; kapatınca ~0). Şablon başta izlemeyi kapatıp sonda geri yüklüyor. K3 ile doğrulama bekliyor.
- K3 doğrulandı: toplam 34 s (önce ~30 dk), okuma en ince seviyede 0,1 s; sonuçlar birebir aynı. DOGRULAMA ve CHANGELOG güncellendi.
- Kullanıcı isteği: "elle hesap her zaman olmayacak, arayüzü tamamla". Karar (kullanıcı seçti): önce Ansys içi pencere, sonra masaüstü paneli; el hesabı yoksa hazır şablonlar. Bu çalıştırmada: sablonlar.py (10 şablon, K1/K3/K4/K5 referanslarını üretiyor), pencere.py (WinForms formu, model başına hafıza, girdi → elhesap girişi), rapor şablon girdilerini gösteriyor. 138 test geçti. Pencere IronPython'da henüz denenmedi: önizleme betiği `feacheck_pencere_onizleme.py`. Sıradaki: masaüstü paneli (geçmiş koşular, karşılaştırma, ayarlar).
- Kullanıcı tam serbestlik verdi ("tez projesi gibi"). Eça & Hoekstra 2014 makalesi ve ITTC 7.5-03-01-01 okundu (Ek A/B); lsr.py yazıldı, ITTC örneğini %5 içinde üretiyor. K3'te LSR %1,01, GCI %2,85: tutarlı. Pencereye modelden yük doldurma ve daralma eklendi. 144 test.
- Masaüstü paneli (panel.py): 91 gerçek koşuyla tarayıcıda denendi; tablo, karşılaştırma, eğilim kartları çalışıyor. Masaüstüne "feacheck paneli.bat". 147 test.
- ZZ (Zienkiewicz–Zhu) enerji normu hata tahmini eklendi (şablon + analiz + rapor sütunu); Mechanical'da denenmedi, API try/except ile korunuyor. 150 test.
- K3 koşusu (pencere + şablon + LSR): el hesabı pencereden doğru geldi (%+1,0), LSR %1,01. Bulunanlar: (1) 2024 R1'de Solution.AddStrainEnergy yok → ZZ artık yalnız ΣSERR ile azalma hızı veriyor; (2) simetrik modelde pencere F'yi 12 500 N (1/4 kuvvet) dolduruyordu → sürtünmesiz mesnet varsa doldurmuyor, uyarı gösteriyor; (3) süre pencerede geçen zamanı da sayıyordu → düzeltildi. 151 test.
- Kullanıcı Ansys kullanımına izin verdi. Arayüzsüz Mechanical (AnsysWBU -b) ile K1–K5 otomatik koşuldu (feacheck kiyas batch): beşi toleransta, ~165 s; SystemCaption hatası bulundu/düzeltildi. ZZ ilk kez gerçek veride: düzgün vakalarda k 2,7–3,2, K4 1,2, K5 0,95 → tekillik kararını bağımsız doğruluyor. README TR/EN yeniden yazıldı, ekran görüntüleri (headless Edge), sürüm 0.3.0. 152 test.
- Arayüzsüz öz test (feacheck kiyas oztest): K3 ilk 5/6 → eksen başına iç kuvvet kontrolü eklendi → 6/6; K1 5/5; K5 4/5 (temel kaldı: yük bilerek akma üstünde; yük×5 oran hatası katalogda düzeltildi). L-braket keskin/R5 kıyas setine eklendi: 7/7 toleransta, sonuçlar elle koşularla birebir; keskin köşede ZZ hızı 0,68 (kuram 0,545). 157 test.
- Çapraz kontrol (GCI/LSR/ZZ + tekillik kararı) eklendi. Delikli plaka (tam model) kıyası: GCI %0,19 (p = 3,8) gerçek hatayı (%1,7) kapsamıyor; LSR h→0 125,33 MPa = Peterson 125,32; LSR güvenilirse güven bir düzey düşüyor, bütçede mesh payı LSR. Tam regresyon 8/8 (~5 dk). 163 test.
- Sorun düzeltme turu: (1) öz test temel ölçütü akma aşımını hata saymıyor → K5 5/5; (2) ZZ >2 açıklandı: adım hızları yukarıdan 2'ye iniyor, rapora eklendi; (3) K4 radyusu 5 seviyede S1/vM sabit → fark mesh değil; Kt tanımı S1 → el hesabı artık S1 (tepe düğümü) ile; K4 %+13,7, literatür notu (Tipton vd.); (4) R5 yavaş yakınsama: ek seviye kuralı, GCI %8 → %0,51; simetri önerisi. Tam regresyon: 7/8 + K4 açıklamalı. 170 test.
- Kör test (kullanıcı onayıyla NIST STEP zip'i indirildi, 14 MB): FTC-09 ve FTC-10. Dört zayıflık bulundu ve düzeltildi (bütçe planı, etkisiz kaba seviye, ZZ→karar, tarama 30k). Regresyon sonrası eski 8 kıyas değişmedi. 170 test (+2 atlanan: NIST dosyası depoda yok).
- 26.11 gece: Kör test 2. tur — NIST setinin kalan parçaları (FTC-06/07/08/11, CTC-01/02/04/05) otomatik kurulumla (examples/kor_test_kurulum.py). Altı zayıflık bulundu ve düzeltildi (bozuk gövde bastırma, Lc sağlamlığı, bölge dışı radyus çözümü + kapsamlı radyus okuma, yüzden yarıçap, yerel seri bütçesi, açıklayıcı mesajlar). FTC-09 GCI %6,3 → %0,09; CTC-05 radyus serisi GCI %4,1. Tam regresyon değişmedi. 177 test.

## 2026-11-26 (gece, kullanıcı uyurken)
- Yapılanlar: K6 Lamé kalın küre kıyası (171,24 / 171,43 MPa, %−0,11; deformasyon %0,01) — iki hata buldu ve düzeltildi (küçük değişim tabanı %0,5; boy kontrolü yüz köşeleriyle). K4 için bağımsız 2B eksenel simetrik model: S1 168,2 / vM 152,5 MPa, 3B ile ±%0,1 — FEA sağlam; DAAAM 2011 aynı geometride sayısal Kt'yi Pilkey'den ≤%5,4 yüksek bulmuş (tanım belirsiz), farkın kaynağı kesinleşmedi, belgelerde dengeli yazıldı. Kendi ürettiğim kulak parçası (doğru + deliğe Fixed) beklenen davranışı verdi. Tam regresyon: 9 kıyasın 8'i toleransta + K4 açıklamalı; K5 artık sabit noktadan (278,75, kiriş teorisi %+0,4). Belge sayıları tutarlı. 178 test.
- Takılanlar: 2B modelde yalnız yay kenarı inceltilince seri salındı (düzenli incelmeyle çözüldü; araçla ilgisiz). CTC-03 otomatik kurulumda yüz kararsız.
- Sıradaki: K4 için Peterson güncel baskı değeri (kitap erişimi), CTC-03 elle kurulum, kullanıcının rover parçası ile gerçek koşu.

## 2026-11-26 (gündüz)
- Yapılanlar: K7 mil burulması (tam çözüm; kıyasa moment yükü desteği) %+0,5; NIST CTC-03 elle kuruldu (1,9 mm sac → 'kalınlık < 1 eleman → şüpheli + shell önerisi'); kendi çizdiğim nervürlü rover braketi (dışlama bölgesi uyarısı); radyus serisi: tepe oturmuşsa açılmaz (dışbükey kuralı denenip geri alındı, CTC-05 dışbükey radyusu gerçekten çözülmemişti), zayıf global sonuçta aday (FTC-06 GCI %23,6 → radyus %0,45; FTC-07 kaçırılan tepe 21,6 MPa), radyus tepesi mesnet bölgesindeyse güven düşük (FTC-10). Tam regresyon (25 vaka): referanslı 10 kıyas değişmedi (9/10 + K4). 181 test.
- Takılanlar: CTC-05 radyus serisi bu koşuda yakınsamadı (şüpheli), mesh gerçekte incelmiyor.
- Sıradaki: kullanıcının rover parçası, K4 için Peterson güncel baskı.

## 2026-11-27
- Yapılanlar: Belirsizlik kalibrasyonu — 9 otomatik tam çözümlü vaka (Lamé silindir/küre, dolu/boru mil) + K1/K2/K6/K7 arayüzsüz koşuldu. Bildirilen bant gerçek hatayı 8/13 vakada kapsıyordu; kapsamayanların hepsinde p > 2 (2,6–3,4). GCI'ye Eça & Hoekstra p > 2,1 kuralı (p = 2, Fs = 3) → 13/13, hiçbir kıyasın kararı değişmedi. Raporda el hesabı farkı sayısal / model biçimi diye ayrıldı. `feacheck kalibrasyon` komutu. 187 test. DOGRULAMA §4.10.
- Takılanlar: sonuç örneklem içi (13/13 → %95 alt güven sınırı ≈ %79); tasarım değeri 4 vakada tam çözümün biraz altında (≤ %0,84).
- Sıradaki: kalibrasyon setini büyütmek (farklı mesh/geometri, örneklem dışı vakalar), "değer + U" ihtiyatlı tasarım değerini raporda öne çıkarmak, kullanıcının rover parçası.

## 2026-11-28
- Yapılanlar: Kör doğrulama — kalibrasyon kuralını görmemiş 8 tam çözüm (dış basınç, iç+dış basınç, kapalı uç, dış basınçlı küre, iki kiriş eğilmesi, kare ve 2:1 burulma) arayüzsüz koşuldu (`feacheck kalibrasyon batch --kor`). Kapsama 4/8; tasarım değeri 8/8 ihtiyatlı. Kapsanan dördü uç etkisi olmayan basınç vakaları; kapsanmayan dördünde değer mesnet/yük yüzünün etki bölgesinden okundu (model biçimi, %0,15–16). Kurala dokunulmadı. DOGRULAMA §4.11. 189 test.
- Takılanlar: üç zayıflık bulundu: dışlama √A Saint-Venant boyundan kısa; salınımlı seride Fs = 1; mesnet/yük yüzündeki tekil olmayan tepe uyarısız kabul.
- Sıradaki: üç zayıflığı ilkesel olarak düzelt, ardından YENİ bir kör setle sına (bu set artık kör değil).

## 2026-12-02
- Yapılanlar: §4.11 zayıflıkları: dışlama max(√A, yüz açıklığı); mesnet bölgesindeki yakınsayan tepeye uyarı + bölge dışı değer; salınımlı Fs = 3 denendi, kanıt olmadığı için geri alındı. İkinci kör set (6 tam çözüm) ve FreeCAD-library'den 13 internet parçası (kullanıcı onayıyla indirildi, CC-BY 3.0). İki kör sette uç etkisi olmayan 6/6 kapsandı; uç etkili 8 vakada fark model biçimi, uyarı 4'ünde çıktı. İnternet parçalarında iki araç hatası bulunup düzeltildi (gövde adı eşleşmesi, pivot hatası açıklaması). Referanslı 10 kıyas değişmedi. 191 test. DOGRULAMA §4.12.
- Takılanlar: 30.11 güç kesintisi Ansys v241 ayar XML'lerini null baytla bozdu, -b koşuları takıldı; dosyalar yedeğe taşındı, kullanıcı Mechanical'ı bir kez açtı, düzeldi. NIST CTC-03 arayüzsüz kurulamıyor (sac, gövde içe aktarılmıyor; elle kurulumluydu).
- Sıradaki: Lc/2 dışlama üst sınırını ince uzun parçalar için gözden geçir (üçüncü kör setle sına); dikdörtgen burulmada warping uyarısı; kullanıcının rover parçası.

## 2026-12-04

**Yapılan:**
- Dışlama üst sınırı max(Lc/2, L/4) oldu.
- Daire ve kapalı eğri kenarlı yüzlerin açıklığı 2r, çevre/π oldu.
- Basınç yüzleri tekil sınır şartı sayılmıyor.
- Mesnet bölgesindeki tepe, bölge dışı değerle aynıysa güven düşürülmüyor.
- Dar bantlı gürültülü seride güven "orta".
- Üçüncü kör set (8 tam çözüm: elips/üçgen burulma, eğilme+burulma, çekme, eğri çubuk, ince cidar):
  - Uç etkisiz 4/4 kapsandı, tasarım değeri 8/8 ihtiyatlı.
  - Bölge dışı değer tam çözüme dairesel kesitlerde en çok %0,52, elipste %4,1.
- Regresyon: referanslı kıyaslar değişmedi, KAL 13/13. K5 referansının alt sınırı yeni kurala eşitlendi.
- CLI Unicode çökmesi ve null baytlı geçmiş satırı düzeltildi. 198 test.

**Takılan:** 01:23'te elektrik kesintisi, Ansys v241 ayar XML'leri yine null bayt. Arayüzsüz koşu takılıyor; 22 kör vakanın yeni kuralla toplu koşusu yarıda kaldı.

**Sıradaki:**
1. Ayar dosyalarını yedeğe taşı (kullanıcı onayı); kullanıcı Mechanical'ı bir kez açsın.
2. Kör set toplu koşusunu tamamla (`kalibrasyon batch --kor`).
3. Elips burulmasında açıklık (çevre/π) düzeltmesinin etkisini gör.

## 2026-12-05

**Yapılan:**
- Bozuk Ansys ayarları yedeğe taşındı (`_bozuk_yedek_0412`). Kullanıcı Mechanical'ı açtı; arayüzsüz koşu düzeldi.
- 22 kör vaka son kuralla yeniden koşuldu. Uç etkisiz 10/10 kapsandı; uç etkili 12 vakanın 10'unda bölge dışı değer %1 içinde.
- İki hata düzeltildi: GCI taşması (elips mil, mesh incelmedi) ve denge atlanınca özet çökmesi. 200 test.

**Sıradaki:**
1. Mesh'in gerçekte incelmediği koşularda (eğrilik boyutlandırması) seviyeyi zorla incelt.
2. Dikdörtgen burulmada çarpılma kısıtı (%+2,1).
3. Rover parçası ve K4 Peterson güncel baskısı.

## 2026-12-08

**Yapılan:**
- Kapsam sabitlendi: tek parça, doğrusal statik mukavemet. Kapsam README ve README.en'de yazılı.
- Zorla inceltme eklendi: incelmeyen mesh seviyesi küçültülüyor. Elips milde oran 1,09'dan 1,46'ya çıktı, karar "güvenilir". Regresyon değişmedi.
- Sürüm 0.4.0.

**Kalan (isteğe bağlı):** dikdörtgen burulmada %+2,1; rover parçası; K4 Peterson güncel baskı; push ve LinkedIn kullanıcı onayıyla.

### Kapanış (2026-12-08)

Proje bu hâliyle duraklatıldı. Kullanıcı kodu kendisi inceleyecek; geliştirmeye sonra devam edilecek.

- LinkedIn Projeler metni: `docs/LINKEDIN_PROJE.md`. Görseller: `docs/gorseller/ss1–ss3`, `sekil1–2`. Hepsi push edildi (2191790).
- Kod incelemesi için önerilen sıra (yaklaşık satır sayısı):
  1. `feacheck/mech_converge.py` (1560): Mechanical içinde çalışan IronPython şablonu. Mesh serisi, çözüm, okuma, dışlama mesafesi ve zorla inceltme burada. Yalnız ASCII.
  2. `feacheck/analysis.py` (1029): karar mantığı (tekillik, güven, mesnet bölgesi).
  3. `feacheck/gci.py`, `lsr.py`, `uncertainty.py`: belirsizlik hesapları.
  4. `feacheck/report.py` (825): HTML rapor.
  5. `feacheck/kiyas.py`, `kalibrasyon.py`: referans ve kör doğrulama setleri.
  6. `tests/`: 200 test; `cadfea` ortamında `python -m pytest -q`.
- Devam edildiğinde ilk adaylar: dikdörtgen burulmada %+2,1; K4 Peterson güncel baskı; rover parçasıyla uçtan uca koşu.
- Kapsam dışı (bilinçli): ısıl, montaj/temas, doğrusal olmayan, dinamik.

## 2026-12-23

**Yapılan:**
- Kullanıcı devam istedi. Kodda kullanıcı değişikliği yoktu.
- 2:1 dikdörtgen burulmadaki %+2,1'in nedeni bulundu: etki bölgesi L/4 ile kırpılıyor (Saint-Venant boyu 44,7, kullanılan 37,5 mm).
- Kural kör sonuca göre oynatılmadı. Kırpılan dört kör vakada sapma %−0,4…%+2,1 ve oran bunları ayırmıyor. Rapor artık kırpmayı ve bu ölçülmüş aralığı yazıyor; güven değişmiyor.
- Kayıtlı 40 koşunun 13'ünde uyarı çıkıyor. Test 201.

**Sıradaki:** K4 Peterson güncel baskı (internet gerekir); rover parçasıyla uçtan uca koşu; elips burulmada %+1,7'nin nedeni.

**Önceden yazılan kural (23.12, kalan 19 kör vakanın sonuçları görülmeden):**
- Aday: bölge dışı değer olarak 1,25× bölgede okunan v₂ verilir; belirsizliği U = max(GCI, |v₁ − v₂|/v₁).
- Kabul: (1) 19 vakanın hiçbirinde |hata(v₂)| > |hata(v₁)| + %0,1 olmayacak; (2) 19 vakada kapsama (|hata(v₂)| ≤ U)
  eski değerin kapsamasından az olmayacak. Biri tutmazsa kural uygulanmaz, ikinci okuma yalnız raporlanır.
- Tasarım değeri (ham tepe) ve güven kuralları bu adımda değişmez.

**Sonuç (23.12):** Kural geçmedi. 19 doğrulama vakasında kapsama 13 → 16 ama keskin eğri çubukta v₂ %−44 (genişleyen
bölge iç yüzü yuttu). Ölçüt (1) tutmadı; v₂ yalnız raporlanıyor. Tasarım değerleri değişmedi. Test 202.

**Sıradaki:** v₂'yi yalnız "genişleyen bölge tepe bölgesini yutmuyorsa" kullanan bir kural yeni bir kör sette önceden
yazılarak sınanabilir (ör. v₂ konumu v₁ ile aynı yüz ailesinde). K4 Peterson güncel baskı internet ister.

**Regresyon (23.12):** referanslı 10 kıyas aynı (K1 %−0,1, K2 %0,0, K3 %+2,2, K4 %+13,7 bilinen, K5 266,8 aralıkta, K6 %−0,1, K7 %+0,5, L keskin %+0,3, L R5 aralıkta, plaka %+4,1).

## 2026-12-25

**GPT ile eleştiri (oturum açık sohbet "FEA doğrulama eleştirisi"):** en zayıf nokta geometrik dışlama kuralı;
kapsama oranları küçük örneklem (Wilson aralığı verilmeli); "çok keskin ama sonlu" yığılma (Inglis) ile noktasal/kenar
yükü test sette yok; P99 yardımcı gösterge olabilir ama tepe yerine geçmez; ikinci mesnet idealleştirmesi tekillik değil
mesnet duyarlılığı ölçer.

**Yapılan:** kapsama çıktısına Wilson %95 aralığı (13/13 → %77–100).

**KOR4 beklentisi (sonuçlardan önce):** Inglis eliptik delik Kt 5 / 7 / 11 (çeyrek levha, 2a/W = 0,1).
- Üçünde de tepe "tekillik" sınıflandırılmayacak.
- Kt 5 ve Kt 7'de tasarım değerinin tam çözüme |hatası| ≤ %3 (sonlu genişlik ~%+1 dahil).
- Kt 11 keşif vakası (ρ = 0,4 mm, t/ρ = 2,5): ±%5; tutmazsa nedeni (3B etkisi, mesh çözünürlüğü) ayrıca yazılacak.
- Kural değişikliği yok; yalnız ölçülecek.

**KOR4 kenar/şerit beklentisi (sonuçlardan önce; GPT önerisinden uyarlandı):**
- Kenar yükü (200×100×100 blok, üst yüz ortasındaki 100 mm kenara 1000 N, mesnetler sürtünmesiz): tepe tekil
  sayılacak (singularity.detected = True) ve ham tepeye "güvenilir" denmeyecek.
- Şerit basıncı (aynı kuvvet 4×100 mm şeride 2,5 MPa): tekil sayılmayacak; ham tepe yakınsayacak.
- İkisinde de denge hatası < %1. Tutmazsa neden yazılacak; kural ayarı bu adımda yok.

**KOR4 sonuçları (25.12):**
- Inglis Kt 5: ✓ tekillik değil, vM %−0,86 (σ1 %+3,0, U %6,2 kapsıyor).
- Inglis Kt 7 / 11: ✗ "geometrik tekillik", tasarım değeri tepe dışından 22,5 MPa (%−84 / %−90, **emniyetsiz**).
  Neden: elips yüzü GeoSurfaceBSpline; radyus tanıma yalnız silindir/torus/koni. Düzeltme: B-spline yüz, büyüme
  tekillik imzası (sürekli pozitif, azalmayan adım üssü) taşımıyorsa radyus sayılır. İki vaka artık "çözülmemiş
  radyus" ve tasarım değeri verilmiyor; kayıtlı 73 modelin diğer 71'inde sınıflandırma değişmedi. Bu bir kural
  düzeltmesi: KOR4 Inglis artık kör değil.
- Kenar yükü: ✓ tekil (büyüme üssü 1,05; Flamant 1/r ile uyumlu), ✓ ham tepe yakınsamıyor, ✗ denge %1,79
  (çok yüzlü sürtünmesiz mesnetlerde paylaşılan kenar düğümleri; bilinen sınırlama).
- Şerit basıncı: ✗ "geometrik tekillik" (üs 0,45). Şerit kenarındaki gerilme süreksizliği ve şeridin serbest yüzle
  kesiştiği köşe; negatif kontrol temiz değil ya da basınç yüzleri mesnet bölgesinden hariç tutulduğu için tür
  yanlış etiketleniyor. Açık konu.

**GPT eleştirisi (KOR4 sonrası, 25.12):**
- Kabul: B-spline kuralı güvenlik önlemi, ayırt edici değil; sağlam yol yüz eğriliği ile h/ρ (yapılmadı, sırada).
- Kabul: şerit negatif kontrolü geçersiz (tepe şerit kenarı × serbest yüz köşesinde; h_min 7 mm > w 4 mm).
- Kabul: denge %1,79 incelendi → aynı düzlemdeki iki mesnetin ortak kenarı çift sayılıyor; bulgu metni eklendi.
- Ret: GPT şerit büyüme üssünü 0,22 hesapladı (h'nin yarıya indiğini varsaymış); gerçek oran 1,5, üs 0,45 doğru.
- Açık öneri: "tekillik tespiti" ile "tasarım değeri verme yetkisi" ayrılsın; tepe dışı değer tepenin ~%17'si
  olduğunda ikinci bir kontrol. Gerçek keskin köşe vakalarında oran bilinmeden eşik konmadı.

**Sıradaki:** h/ρ eğrilik ölçütü; şerit kontrolünü yerel sıklaştırmayla tekrarla; tepe dışı/tepe oranı için
keskin köşe vakalarından veri topla.

## 2026-12-25 (2) — İkinci güvenlik katmanı ve eğrilik kestirimi (GPT tartışması 3)

GPT: tasarım/tepe oranı tekillik ayırt edicisi değil (Flamant α = 1, d/h = 10 → ~0,09), ama geçici, ihtiyatlı bir
"tasarım değeri verme" filtresi olarak tutulabilir. ρ için tepe yüzündeki düğümlere yerel kuadratik yüzey.

**Ön kayıt (uygulamadan önce):**
- Kural A: tür "geometrik" ve tasarım değeri tepe dışından alınıyorsa, değer/tepe < 0,3 ise tasarım değeri
  verilmez (gösterge olarak kalır). Beklenti: kayıtlı 73 modelde hiçbir sonuç değişmez (oranlar 0,59–0,71).
- Kural B: en ince seviyede tepe düğümünün silindir/torus/koni dışı eğri yüzlerinde (B-spline vb.) 2–3 eleman
  halkası içindeki düğümlere z = ax² + bxy + cy² + dx + ey + f uydurulur, ρ = 1/max|κ|. Uyum hatası ≤ %2 ve
  ρ < 20·h ise yüz radyus sayılır (büyüme imzasından önce). Beklenti: Inglis Kt 7 → ρ ≈ 1,11 mm, Kt 11 → ρ ≈
  0,40 mm (±%20); her ikisi radyus. Düzlem yüzde ρ = ∞ (kuralı tetiklemez).
- Kural B'nin devamı (ön kayıt, yerel seri koşusundan önce): uydurulan ρ kabul edilirse şablon o yüze yerel
  radyus serisi (ρ/4, ρ/6, …) uygular. Beklenti: Kt 7 tasarım değeri (vM) 140 MPa'nın ±%5'inde; Kt 11 keşif ±%8
  (düğüm sınırı ρ = 0,4 mm'yi çözmeye yetmeyebilir; yetmezse araç "çözülemedi" demeli, değer vermemeli).

## 2026-12-25 (3) — Düzeltilmiş şerit negatif kontrolü

Önceki şerit vakası geçersizdi (tepe şerit kenarı × serbest yan yüz köşesinde, h_min 7 mm > w 4 mm).
Yeni vaka KOR4_serit_ds: 40×10×20 blok, w = 4 mm, p = 2,5 MPa; taban, x = −L/2 ve iki y yüzü sürtünmesiz
(düzlem şekil değiştirme). **Ön kayıt:** tekil sayılmayacak; tasarım değeri (vM) 1,471 MPa'nın ±%5'inde
(yarı düzlem tam çözümü, max vM = 0,588 p, şeridin altında α ≈ 95°).

**Sonuçlar (25.12-2/3):**
- Kural B ρ kestirimi: ✗ ±%20 ölçütü tutmadı. Uydurma ρ'yu büyük buluyor: Kt 5 3,46 / 2,50 (+%38), Kt 7 2,49 / 1,11
  (+%124), Kt 11 2,56 / 0,40 (+%540). En yakın 20 düğüm, çözülmemiş uçta eğriliği ortalıyor (GPT'nin uyardığı
  durum). Yine de ρ < 20·h koşulu sağlandı ve yerel seri tetiklendi.
- Yerel seri: Kt 7 140,1 → 139,3 → 142,2 → 140,0 (tam çözüm 140). Ama global seri "güvenilir" sayıldığı için
  (133,1, GCI %3,2, gerçek hata %−4,9, bant kapsamıyor) kullanılmıyordu. Sonradan yapılan düzeltme: yerel seri
  güvenilir yakınsar ve global ihtiyatlı değerin üstündeyse o seçilir. Kt 7 → 140,0 (%+0,03); 74 modelin diğer
  73'ünde değişiklik yok. Kt 11: seri 122 → 194 → 206 (%−6,4), hâlâ artıyor, "şüpheli" (keşif ±%8 içinde).
- Şerit ds: ✓ tekil değil. ✗ değer 1,711 MPa / 1,471 (%+16,3), U %5,9 kapsamıyor. Tepe şerit kenarının hemen
  içinde, 0,7 mm derinde: yük süreksizliği. Basınç yüzleri "düzgün" sayılıp bölge dışı tutuluyor; kenarı hesaba
  katılmıyor.

## 2026-12-25 (4) — Ortalamasız gerilme göstergesi (GPT önerisi)

Şablon her seviyede ortalamasız (eleman-düğüm) eşdeğer gerilmenin en büyüğünü de okuyor (max_vm_unavg).
D = (ortalamasız − ortalamalı) / ortalamalı, en ince seviyede.
**Ön kayıt (keşif, koşudan önce):** alt küme K1, K2, K3, K4, K6, K7, L keskin, delikli plaka, Inglis Kt 5 / 7,
şerit ds. Beklenti: şerit ds'de D > %5; ortalamalı tepesi referansa |hata| ≤ %3 olan vakaların en az %80'inde
D ≤ %5. Tutarsa D > %5 rapora bulgu olarak eklenir (karar değişmez); tutmazsa yalnız veri olarak kalır.

**Sonuç (25.12-4):** ✓ ön kayıt tuttu. D (en ince): şerit ds %19,8 (10,8 → 14,7 → 18,1 → 19,8, büyüyor);
K1 0,0, K2 0,0, K3 0,0, K6 0,0, K7 0,3, delikli plaka 0,1, Inglis Kt 5 0,5 (7/7 ≤ %5). Diğerleri: K4 6,9
(tasarım yerel seriden), L keskin 51,9 (tekil), Kt 7 0,0 (kaba seri %−5: gösterge düşük tahmini yakalamaz).
D > %5 ve tasarım değeri global tepeden ise bulgu eklendi; karar değişmedi.
- D eğilimi q_D (GPT): şerit −0,36 "artan", K4 +2,26 "azalan", L köşe +0,07 "kalıcı". Yalnız raporlanır.

**Sıradaki:** kısmi yük kenarı tespiti (basınç yüzünün komşu yüzünde traction sıçraması, tepe ≤ 2h ise uyarı);
ρ'yu yerel serinin her seviyesinde yeniden uydurma; GPT'nin 12 vakalık yeni kör seti (V-çentik açıları, kosinüs
profilli şerit, kaba mesh Inglis) ön kayıtla.

## 2026-12-26 — Haftalık zorlama testinin iki açık hatası (defter 26.12, kod 2191790)

Test Python FEM taklidiyle yapılmıştı; yerel kodda sentetik ham veriyle yeniden üretildi (iki kırmızı test).
**Ön kayıt (düzeltmeden önce):**
- Hata 1 (dışlama dar bölümü yutuyor, 61,5 MPa önerildi; doğrusu 100): tek kuvvet yükü varsa nominal yük
  yoğunluğu σ_nom = |F| / A_yük yüzü. Tasarım değeri bölge dışı/tepe dışı okumadan geliyor ve σ_nom'un %80'inden
  küçükse değer verilmez, bulgu: taranmayan bölgede (yük yüzü ve tekil köşe çevresi) gerilme en az σ_nom.
  Beklenti: kayıtlı 74 modelde referansla doğrulanmış hiçbir tasarım değeri düşmez.
- Hata 2 (q ≤ 0,1 sığ köşede tekillik adı yok): seri artıyor, en az 2 adım üssü var, hepsi > 0,03 ve azalmıyor
  (son ≥ 0,9·ilk) ise q ≤ 0,1 de olsa "geometrik". Beklenti: 74 modelde yeni "geometrik" etiketi yalnız düzlemsel
  keskin köşeli modellerde çıkar ya da hiç çıkmaz.

**Sonuç (26.12):** iki kırmızı test yeşil, 217 test geçiyor.
- Hata 1: nominal yük yoğunluğu alt sınırı (0,8·|F|/A). Kademeli çubuk taklidi: 61,5 MPa artık verilmiyor, bulgu
  taranmayan kesitte en az 100 MPa olduğunu söylüyor. 74 modelde karar değişmedi ✓ (σ_nom 37 modelde
  hesaplanabiliyor; okumadan değer alınan 6 modelde en küçük değer/σ_nom = 1,94, lug_parca). Rapor cümlesi
  "parçanın geri kalanı" yerine taranan bölgeyi söylüyor (dışlama mesafesiyle).
- Hata 2: azalmayan sabit adım üssü (her biri > 0,03) q ≤ 0,1'de de "geometrik". 74 modelde değişiklik yok ✓.
- Sınır: ikisi de haftalık testin Python taklidinden ve sentetik ham veriden; Ansys'te kademeli çubukla teyit
  edilmedi. 45° köşede (oran 0,19) kural A zaten değer vermiyordu.
