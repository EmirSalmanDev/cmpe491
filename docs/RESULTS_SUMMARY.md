# Sonuç özeti — ana deney (`runs/main`)

> Otomatik üretildi: `python -m agentvar.reports.results_doc --results results`. Kaynak: `results/numbers.json`
> (dondurulmuş analiz `analysis-v1`), keşifsel: `results/exploratory/`. Sınıflandırma PROTOCOL §8, δ = 0.1.

## 1. Veri ve bütünlük
- Alan `main`, 24 görev × 8 hücre × r = 6; beklenen birim 1152, kullanılan 1152,
  eksik 0 (infra_error_final 0); infra_error satırı 0.
- Veri commit'i `5d014dc6b90c`, config hash `17318a49388c`; birincil aralık yöntemi A, %95.
- Ön kayıtlı yük kabulü (D0 kapsamı): **sağlandı**:
  en düşük yüklü çağrı payı 1.00 (ikinci yarı 1.00),
  |E1−E0| ort. aktif slot farkı 0.001, S0 kontrolünde >1 slot payı 0.000.
- Tüm hücrelerde her zaman başarılı görev: 7 (c01, c02, f01, f03, i01, i02, i04); hiçbir zaman başarılı olmayan: 5 (c08, f05, f08, i03, i08) — panelde kalır, V'ye 0 katkı verir.
- Donanım sapması (ön kayıt §13): ana blok, ön kayıttaki fansız Apple M5 MacBook Air yerine tek bir Apple M5 MacBook Pro'da (Mac17,2) sıfırdan koşuldu; Air'de ısınma nedeniyle durdurulan 19 episodluk blok (`runs/main_aborted_m5_20261117/`) analize girmez (`docs/DECISIONS.md`, `docs/ENVIRONMENT.md` §7).

## 2. Hücreler
| hücre | başarı | V | eylem uzaklığı |
|---|---|---|---|
| D0S0E0 | 0.708 | 0.000 | 0.000 |
| D0S0E1 | 0.583 | 0.228 | 0.319 |
| D0S1E0 | 0.708 | 0.000 | 0.000 |
| D0S1E1 | 0.562 | 0.219 | 0.318 |
| D1S0E0 | 0.674 | 0.053 | 0.046 |
| D1S0E1 | 0.569 | 0.239 | 0.336 |
| D1S1E0 | 0.674 | 0.053 | 0.044 |
| D1S1E1 | 0.576 | 0.242 | 0.336 |

Şekil: `results/figs/fig_cells.pdf`.

## 3. Ana sonuç (RQ2, H_main)
θ = **-0.014**, %95 aralık [-0.074, 0.046] (yöntem A) → sınıf **precise bound**.
Yorum: aralık tamamen [−δ, +δ] içinde → **hassas sınır** (yalnız test edilen sistem için pratik önemsizlik sınırı; genel "etki yok" iddiası değildir).
Ayrık-çift nokta tahmini -0.014, tüm-çift tahmini -0.008; S-uyuşmazlık k/N = 2/72
(sınır ±0.170); düşen/kullanılamayan çift 0/0.
- Yoğunlaşma (açıklama; sınıf değişmez): görev düzeyi (tüm-çift) θ katkıları 24 görevin 23'inde 0; sıfırdan farklı olanlar: c03 (-0.200). Sınıf ön kayıtlı yöntem A'dan gelir; ancak sonuç az sayıda göreve dayanır ve birlikte raporlanan S-uyuşmazlık sınırı (±0.170) δ = 0.1 değerinden geniştir. Bu durum makalede sınırlılık olarak belirtilmelidir.

## 4. Kontrast ailesi (RQ1)
| kontrast | nokta (ayrık-çift) | tüm-çift | %95 aralık | aralık kaynağı | sınıf | Holm (α=0.05) |
|---|---|---|---|---|---|---|
| θ = S×E ∣ D0 (birincil) | -0.014 | -0.008 | [-0.074, 0.046] | yöntem A | precise bound | — |
| S ∣ D0,E0 | 0.000 | 0.000 | [-0.050, 0.050] | sıfır-olay sınırı | precise bound | ret yok |
| E ∣ D0,S0 | 0.278 | 0.228 | [0.190, 0.365] | yöntem A | informative effect | ret |
| D ∣ S0,E0 | 0.042 | 0.053 | [-0.017, 0.101] | yöntem A | inconclusive | ret yok |
| S×D ∣ E0 | 0.000 | 0.000 | [-0.082, 0.082] | S-uyuşmazlık sınırı (k=0/N=72) | precise bound | ret yok |
| θ (eylem uzaklığı) | 0.000 | -0.001 | [-0.170, 0.170] | S-uyuşmazlık sınırı (k=2/N=72) | inconclusive | ret yok |

Şekil: `results/figs/fig_contrasts.pdf`. Holm ile reddedilen ikincil kontrast sayısı: 1.
Nokta tahmini, aralığın merkezlendiği ön kayıtlı ayrık-çift tahminidir (prereg §6.2/1); tüm-çift sütunu §2'deki hücre V
farklarıyla eşleşen betimsel U-istatistiğidir, bu yüzden ikisi farklı olabilir.
- **H1** (D0'da S1 > 0 ayrışma): S | D0,E0 sınıfı **precise bound**; S-uyuşmazlık k/N = 0/72. Sıfır olay gözlendi; bu, etki yokluğunun kanıtı değildir (üst sınır verildi).
- **H2** (D en büyük tek kaynak): D | S0,E0 = 0.042 (inconclusive); S | D0,E0 = 0.000; E | D0,S0 = 0.278 (informative effect).
  Hüküm: bu panelde **desteklenmedi** — D | S0,E0 inconclusive. D ile E arasında ön kayıtlı bir karşılaştırma yoktur; E'nin noktasal olarak büyük olması yalnız betimseldir, çıkarımsal bir "E > D" iddiası kurulmaz.
- **H3** (E1 tutarsızlığı değiştirir): E | D0,S0 sınıfı **informative effect**. E1 tek bir **bileşik perturbasyondur** (hata + sıra
  etkileri birlikte; bileşenlere ayrılmaz, prereg §3). V(D0,S0,E0) = 0 tasarım gereğidir (prereg §6.0); bu nedenle E | D0,S0, tekrarlar
  arasında değişen ortam seed'lerinin deterministik tabana eklediği ayrışmayı ölçer ve yalnız bu sistem/panel için geçerlidir.

## 5. Duyarlılık (doğrulayıcı değil)
θ için: B: [-0.993, 0.992] (inconclusive) · C: [-0.030, 0.027] (precise bound) · TB: [-0.025, 0.000] (precise bound). (Görev bootstrap'ı yalnız yaklaşık duyarlılık analizidir.)

## 6. Nerede ayrışıyor? (RQ3, yalnız betimsel)
| hücre | koşu çifti | araç düzeyinde ayrışan pay | medyan ilk farklı araç / token | medyan top-1 − top-2 logprob farkı (grammar öncesi) | aynı yol & ikisi başarılı | farklı yol & ikisi başarılı | ikisi başarısız aynı / farklı yol | uyuşmaz sonuç |
|---|---|---|---|---|---|---|---|---|
| D0S0E0 | 360 | 0.00 | — / — | — | 0.71 | 0.00 | 0.29 / 0.00 | 0.00 |
| D0S0E1 | 360 | 0.75 | 2.0 / 45.0 | 11.35 | 0.18 | 0.29 | 0.06 / 0.24 | 0.23 |
| D0S1E0 | 360 | 0.00 | — / — | — | 0.71 | 0.00 | 0.29 / 0.00 | 0.00 |
| D0S1E1 | 360 | 0.75 | 2.0 / 45.0 | 11.36 | 0.17 | 0.28 | 0.07 / 0.26 | 0.22 |
| D1S0E0 | 360 | 0.18 | 4.0 / 90.0 | 0.74 | 0.62 | 0.03 | 0.19 / 0.11 | 0.05 |
| D1S0E1 | 360 | 0.78 | 2.0 / 43.0 | 5.38 | 0.17 | 0.28 | 0.06 / 0.26 | 0.24 |
| D1S1E0 | 360 | 0.17 | 3.0 / 90.0 | 0.73 | 0.62 | 0.03 | 0.21 / 0.09 | 0.05 |
| D1S1E1 | 360 | 0.78 | 2.0 / 41.5 | 4.81 | 0.17 | 0.29 | 0.05 / 0.25 | 0.24 |

Not: bir görev × hücre içindeki çiftler koşuları paylaşır (r koşudan r(r−1)/2 çift); bağımsız gözlem değildir.
Logprob farkı sütunu yalnız iki koşu ilk farklı tokende **aynı istemi** gördüğünde "örneklemede yakın eşitlik" anlamı taşır; E1
hücrelerinde ayrışma çoğunlukla farklı ortam gözlemlerinden (hata/sıra) kaynaklanır ve iki koşu farklı istem görür, bu yüzden oradaki
büyük farklar yakın eşitlik ölçüsü değildir. İlk ayrışmanın başarısızlığa *neden olduğu* iddia edilmez. Şekil: `results/figs/fig_firstdiv.pdf`.
Nitel örnekler (`results/examples/`): example1_discordant_outcome_D0S0E1.md, example2_diff_path_both_success_D0S0E1.md, example3_diff_path_both_success_D1S0E0.md, example4_load_only_D0E1.md, example5_load_outcome_change_D0E1.md.

## 7. Keşifsel (ön kayıtsız) — yük tek başına bir koşuyu değiştiriyor mu?
- D0: CRN eşli 288 S1/S0 koşu çiftinin 4'sinde metin değişti (tek yönlü %95 üst sınır 0.031).
- D0 E kırılımı — E0: metin 0/144, eylem 0, sonuç 0; E1: metin 4/144, eylem 3, sonuç 3. Değişen çiftler 2 göreve dağılıyor (c03, c06); sonuç yönü S0 başarılı → S1 başarısız 3, S0 başarısız → S1 başarılı 0.
- D1: CRN eşli 288 S1/S0 koşu çiftinin 10'sinde metin değişti (tek yönlü %95 üst sınır 0.058).
- D1 E kırılımı — E0: metin 6/144, eylem 4, sonuç 0; E1: metin 4/144, eylem 3, sonuç 3. Değişen çiftler 7 göreve dağılıyor (c03, c05, c06, f01, f05, i03, i06); sonuç yönü S0 başarılı → S1 başarısız 1, S0 başarısız → S1 başarılı 2.
- Çiftler görev içinde kümelenmiştir (aynı görevin tekrarları); yukarıdaki üst sınırlar bağımsızlık varsayar ve bu nedenle iyimserdir. Yük etkisizdir denemez: D0'da yük 3/288 CRN çiftinde doğrulanmış sonucu değiştirdi (randomize S müdahalesinin toplam etkisi; ilk farklı adımın sonucu belirlediği iddia edilmez).
- D0 odak çağrılarında (aynı istem) logprob kayması 2035/2035 çağrıda sıfırdan farklı (medyan maks |Δ| 0.0412, en çok 1.0283; grammar öncesi dağılım; aynı aday tokenlar karşılaştırıldığı için alt sınır).
- Bu bölüm **keşifseldir**; doğrulayıcı iddialara dayanak olmaz.

## 8. Sınırlılıklar
Tek küçük kuantize model, tek makine/arka uç (ön kayıttan donanım sapması: M5 MacBook Air yerine M5 MacBook Pro), sabit görev paneli (gelecek görevlere genelleme yok), r = 6 ile sınırlı güç,
S1 gerçekleşen yükünün duvar saatine bağlılığı, logprob'ların grammar öncesi dağılım olması. 
