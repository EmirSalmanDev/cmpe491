# PILOT.md — Faz 4: pilot, zorluk kalibrasyonu, süre, aralık yöntemi simülasyonu

> Otomatik üretildi (`make pilot-report`): `results/pilot/summary.json`, `results/pilot/sim_intervals*.json`, `runs/*/integrity.json`.
> Domain `pilot` verileri ana (doğrulayıcı) analize **girmez**. Kararlar Faz 5'te dondurulur (🧑 danışman onayı).

## 1. Bütünlük ve yük kanıtı
| koşu | birim | eksik/yinelenen | seed uyuşmazlığı | temiz git | yük kuralı | sonuç |
|---|---|---|---|---|---|---|
| pilot | 96/96 | 0/0 | 0 | True | True | OK |
| difficulty | 96/96 | 0/0 | 0 | True | True | OK |
| difficulty2 | 40/40 | 0/0 | 0 | True | True | OK |
| loadcheck | 16/16 | 0/0 | 0 | True | True | OK |

Kapalı döngü S1 yükü (Faz 2 kabul kuralı, ana zor görevlerle yeniden doğrulama `loadcheck` dahil):
| koşu | S·E | odak çağrı | yüklü pay | ikinci yarı | ort. aktif |
|---|---|---|---|---|---|
| pilot | S0E0 | 141 | %0 | %0 | 1.00 |
| pilot | S0E1 | 151 | %0 | %0 | 1.00 |
| pilot | S1E0 | 141 | %100 | %100 | 3.96 |
| pilot | S1E1 | 152 | %100 | %100 | 3.95 |
| loadcheck | S1E0 | 70 | %100 | %100 | 3.96 |
| loadcheck | S1E1 | 70 | %100 | %100 | 3.93 |

## 2. Pilot (4 pilot görev × 8 hücre × 3 tekrar)
| görev | D0S0E0 | D0S0E1 | D0S1E0 | D0S1E1 | D1S0E0 | D1S0E1 | D1S1E0 | D1S1E1 |
|---|---|---|---|---|---|---|---|---|
| pilot_cal_trim | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| pilot_files_bak | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| pilot_inv_except | 3/3 | 0/3 | 3/3 | 0/3 | 3/3 | 1/3 | 3/3 | 0/3 |
| pilot_mixed_summary | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 | 0/3 |
| **V (betimsel)** | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.167 | 0.000 | 0.000 |
| **başarı** | %25 | %0 | %25 | %0 | %25 | %8 | %25 | %0 |
| **eylem uzaklığı** | 0.000 | 0.440 | 0.000 | 0.440 | 0.158 | 0.578 | 0.158 | 0.581 |

Pilot betimsel θ (V tabanlı) = 0.000. **Uyarı:** 4 pilot görevin 3'ü bütün hücrelerde başarısız
(taban); yalnız `pilot_inv_except` E0'da başarılı, E1'de başarısız. Pilot bu nedenle V büyüklükleri için çok az bilgi taşıyor; pilotun
ölçüm sistemi, yük, süre ve bütünlük amaçları karşılandı. Başarısızlıklar görev kusuru değil, gerçek model hataları
(ör. bir `.bak` dosyasını atlamak, `list_orders(customer="")` ile boş listeye takılmak).

## 3. Zorluk kalibrasyonu (24 ana görev × {D0S0E0, D1S0E1} × 2 tekrar) ve ayar
İlk test genel başarı %69 (D0S0E0 %79, D1S0E1 %58);
tavanda 11, tabanda 4 görev. Ayarlanan 10 görev (c03, c05, c07, c08, f05, f07, f08, i04, i05, i08)
yalnız talimat/başlangıç durumu ile değiştirildi (doğrulayıcı aynı; `docs/TASKS.md` "Faz 4 zorluk ayarları") ve yeni seed'lerle yeniden test edildi.
**Ayar sonrası:** genel başarı %59; tavan 8 (c01, c02, f03, f07, i01, i02, i04, i05),
taban 6 (c03, c05, c08, f05, f08, i08); uçta olmayan 10/24.

| görev | ilk test D0S0E0 | ilk test D1S0E1 | ayar sonrası (yeniden test) | p (sim girdisi) |
|---|---|---|---|---|
| c01 | 2/2 | 2/2 | (ayarlanmadı) | 0.90 |
| c02 | 2/2 | 2/2 | (ayarlanmadı) | 0.90 |
| c03 | 2/2 | 2/2 | D0S0E0: 0/2 · D1S0E1: 0/2 | 0.10 |
| c04 | 2/2 | 1/2 | (ayarlanmadı) | 0.70 |
| c05 | 0/2 | 0/2 | D0S0E0: 0/2 · D1S0E1: 0/2 | 0.10 |
| c06 | 2/2 | 1/2 | (ayarlanmadı) | 0.70 |
| c07 | 2/2 | 2/2 | D0S0E0: 2/2 · D1S0E1: 1/2 | 0.70 |
| c08 | 0/2 | 0/2 | D0S0E0: 0/2 · D1S0E1: 0/2 | 0.10 |
| f01 | 2/2 | 1/2 | (ayarlanmadı) | 0.70 |
| f02 | 2/2 | 1/2 | (ayarlanmadı) | 0.70 |
| f03 | 2/2 | 2/2 | (ayarlanmadı) | 0.90 |
| f04 | 2/2 | 0/2 | (ayarlanmadı) | 0.50 |
| f05 | 2/2 | 2/2 | D0S0E0: 0/2 · D1S0E1: 0/2 | 0.10 |
| f06 | 2/2 | 1/2 | (ayarlanmadı) | 0.70 |
| f07 | 2/2 | 2/2 | D0S0E0: 2/2 · D1S0E1: 2/2 | 0.90 |
| f08 | 0/2 | 0/2 | D0S0E0: 0/2 · D1S0E1: 0/2 | 0.10 |
| i01 | 2/2 | 2/2 | (ayarlanmadı) | 0.90 |
| i02 | 2/2 | 2/2 | (ayarlanmadı) | 0.90 |
| i03 | 0/2 | 1/2 | (ayarlanmadı) | 0.30 |
| i04 | 2/2 | 2/2 | D0S0E0: 2/2 · D1S0E1: 2/2 | 0.90 |
| i05 | 2/2 | 2/2 | D0S0E0: 2/2 · D1S0E1: 2/2 | 0.90 |
| i06 | 2/2 | 0/2 | (ayarlanmadı) | 0.50 |
| i07 | 2/2 | 0/2 | (ayarlanmadı) | 0.50 |
| i08 | 0/2 | 0/2 | D0S0E0: 0/2 · D1S0E1: 0/2 | 0.10 |

Değerlendirme: genel başarı hedef aralıkta (%30–80), ancak "görevlerin çoğu tavan/tabanda değil" hedefi **sağlanmadı**. Taban görevlerin
yeniden test izleri tutarlı **yetenek sınırları** gösteriyor (kısayol `find_free_slot` kullanımı, filtre uygulamamak, mevcut dosyanın üzerine
yazmak); bunları talimatla gidermek ipucu vermeye dönüşeceği için ikinci tur ayar yapılmadı (aşırı uyum riski; DECISIONS). Not: D0S0E0'da
iki tekrar deterministik olarak aynıdır; dolayısıyla görev başına 4 değil fiilen 3 bilgi taşıyan gözlem vardır ve "tavan/taban" sınıflaması kabadır.

## 4. Süre
Etkin episod süresi (ajan döngüsü + boşta bekleme + yük boşaltma + gecikme): S0 ort. 21.1 s (p95 43.8),
S1 ort. 33.7 s (p95 59.1); S1/S0 = 1.60.
Ana deney tahmini (24 × 8 × r, yarı S0 yarı S1): r=4 → 5.8 saat, r=6 → 8.8 saat, r=8 → 11.7 saat
(tahmin; zor görevlerin payı ve termal durum değiştirebilir).

## 5. Aralık yöntemi simülasyonu (bilinen-p, pilot türevli panel)
Panel: `results/pilot/task_p.json` (runs/difficulty + runs/difficulty2 for tuned tasks (domain pilot), (k+0.5)/(n+1) over D0S0E0+D1S0E1 x 2 reps). 1000 tekrar/senaryo, θ ∈ {0, ±0.05, ±0.10, ±0.20} + seyrek olay senaryoları,
CRN eşlemesi (görev×tekrar başına ortak U) birincil, bağımsız Bernoulli dayanıklılık. Uygunluk: tüm senaryolarda kapsam ≥0.93.

| r | yöntem | uygun | min kapsam (CRN) | min kapsam (bağımsız) | P(bilgilendirici, abs θ=0.10) | P(hassas sınır, θ=0, δ=0.10) | medyan genişlik θ=0 | ana episod |
|---|---|---|---|---|---|---|---|---|
| 4 | A | hayır | 0.904 | 0.960 | 0.175 | 0.000 | 0.261 | 768 |
| 4 | B | evet | 1.000 | 1.000 | 0.000 | 0.000 | 1.989 | 768 |
| 4 | C | hayır | 0.706 | 0.834 | 0.391 | 0.371 | 0.157 | 768 |
| 6 | A | evet | 0.946 | 0.946 | 0.368 | 0.148 | 0.191 | 1152 |
| 6 | B | evet | 1.000 | 1.000 | 0.000 | 0.000 | 1.962 | 1152 |
| 6 | C | hayır | 0.835 | 0.872 | 0.694 | 0.771 | 0.123 | 1152 |
| 8 | A | evet | 0.938 | 0.941 | 0.446 | 0.362 | 0.159 | 1536 |
| 8 | B | evet | 1.000 | 1.000 | 0.000 | 0.000 | 1.923 | 1536 |
| 8 | C | hayır | 0.862 | 0.889 | 0.800 | 0.914 | 0.101 | 1536 |

Kural ile seçilen birincil: r=4 → B, r=6 → A, r=8 → A. Görev bootstrap'ı yalnız "yaklaşık duyarlılık analizi".
**Modelleme sınırlılığı:** simülasyon her hücrede bağımsız Bernoulli tekrarı varsayar; gerçekte D0·S0·E0'da tekrarlar deterministik olarak aynıdır
(V=0) ve D0 hücrelerinde değişkenlik yalnız E1 seed'i ve S1 yükünden gelir.

## 6. Öneri (Faz 5'te dondurulacak; danışman onayı gerekir)
1. **r = 6**, birincil aralık yöntemi **A** (tekrar bloklarının ayrık çiftleri; r=6'da 3 çift): r=4'te tek uygun yöntem B pratikte hiçbir zaman
   bilgilendirici değil (genişlik ≈2). r=6'da A kapsamı 0.946, |θ|=0.10'da bilgilendirici olma olasılığı
   0.368. Süre ≈8.8 saat (gece koşusu × 2). r=8 alternatifi: A kapsamı 0.938,
   güç 0.446, ≈11.7 saat.
2. **Duyarlılık:** yöntem C (tekrar-içi bootstrap) ve görev bootstrap'ı etiketli duyarlılık analizi olarak raporlanır.
3. **δ = 0.10** (mutlak uyuşmazlık olasılığı): PROTOCOL §8 adayı; r=6'da θ=0 iken "hassas sınır" olasılığı düşük (0.148)
   — bu, büyük olasılıkla "sonuçsuz" sınıfına düşüleceği anlamına gelir; dürüstçe önceden belirtilmelidir.
4. **Yük:** kapalı döngü S1 (3 arka plan isteği sürekli) teyit edildi; değişiklik yok.
5. **Güç uyarısı:** 24 görev × r tekrarla θ için güç düşük; sonucun "sonuçsuz" çıkması olası ve protokol bunu geçerli sonuç sayar. Pozitif sonuç
   bulana kadar tekrar artırmak yasaktır (PROTOCOL §9): r ana deneyden önce sabitlenir.
