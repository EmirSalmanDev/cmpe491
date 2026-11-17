> ⚠️ **DEMO — geçici Faz 6 demosu (runs/demo6, 3 görev × 8 hücre × r=4, alan calib). Çalışmanın bulgusu DEĞİLDİR.**

# Sonuç özeti — DEMO (`runs/demo6`)

> Otomatik üretildi: `python -m agentvar.reports.results_doc --results results/demo6`. Kaynak: `results/demo6/numbers.json`
> (dondurulmuş analiz `analysis-v1`), keşifsel: `results/demo6/exploratory/`. Sınıflandırma PROTOCOL §8, δ = 0.1.

## 1. Veri ve bütünlük
- Alan `calib`, 3 görev × 8 hücre × r = 4; beklenen birim 96, kullanılan 96,
  eksik 0 (infra_error_final 0); infra_error satırı 0.
- Veri commit'i `2451595328d4`, config hash `6539cfe3ab1b`; birincil aralık yöntemi A, %95.
- Ön kayıtlı yük kabulü (D0 kapsamı): **sağlandı**:
  en düşük yüklü çağrı payı 1.00 (ikinci yarı 1.00),
  |E1−E0| ort. aktif slot farkı 0.016, S0 kontrolünde >1 slot payı 0.000.
- Tüm hücrelerde her zaman başarılı görev: 0 (—); hiçbir zaman başarılı olmayan: 0 (—) — panelde kalır, V'ye 0 katkı verir.

## 2. Hücreler
| hücre | başarı | V | eylem uzaklığı |
|---|---|---|---|
| D0S0E0 | 1.000 | 0.000 | 0.000 |
| D0S0E1 | 0.833 | 0.333 | 0.341 |
| D0S1E0 | 1.000 | 0.000 | 0.000 |
| D0S1E1 | 0.833 | 0.333 | 0.341 |
| D1S0E0 | 1.000 | 0.000 | 0.111 |
| D1S0E1 | 0.667 | 0.333 | 0.389 |
| D1S1E0 | 1.000 | 0.000 | 0.111 |
| D1S1E1 | 0.667 | 0.333 | 0.389 |

Şekil: `results/demo6/figs/fig_cells.pdf`.

## 3. Ana sonuç (RQ2, H_main)
θ = **0.000**, %95 aralık [-0.786, 0.786] (S-uyuşmazlık sınırı (k=0/N=6)) → sınıf **inconclusive**.
Yorum: aralık hem ihmal edilebilir hem önemli değerleri içeriyor → **sonuçsuz** ("etki yok" da "katkı kesinleşti" de denemez).
Ayrık-çift nokta tahmini 0.000, tüm-çift tahmini 0.000; S-uyuşmazlık k/N = 0/6
(sınır ±0.786); düşen/kullanılamayan çift 0/0.

## 4. Kontrast ailesi (RQ1)
| kontrast | nokta | %95 aralık | aralık kaynağı | sınıf | Holm (α=0.05) |
|---|---|---|---|---|---|
| θ = S×E ∣ D0 (birincil) | 0.000 | [-0.786, 0.786] | S-uyuşmazlık sınırı (k=0/N=6) | inconclusive | — |
| S ∣ D0,E0 | 0.000 | [-0.459, 0.459] | sıfır-olay sınırı | inconclusive | ret yok |
| E ∣ D0,S0 | 0.333 | [-0.681, 1.347] | yöntem A | inconclusive | ret yok |
| D ∣ S0,E0 | 0.000 | [-0.459, 0.459] | sıfır-olay sınırı | inconclusive | ret yok |
| S×D ∣ E0 | 0.000 | [-1.000, 1.000] | sıfır-olay sınırı | inconclusive | ret yok |
| θ (eylem uzaklığı) | 0.000 | [-0.786, 0.786] | S-uyuşmazlık sınırı (k=0/N=6) | inconclusive | ret yok |

Şekil: `results/demo6/figs/fig_contrasts.pdf`. Holm ile reddedilen ikincil kontrast sayısı: 0.
- **H1** (D0'da S1 > 0 ayrışma): S | D0,E0 sınıfı **inconclusive**; S-uyuşmazlık k/N = 0/6.
- **H2** (D en büyük tek kaynak): D | S0,E0 = 0.000 (inconclusive); S | D0,E0 = 0.000; E | D0,S0 = 0.333 (inconclusive).
- **H3** (E1 tutarsızlığı değiştirir): E | D0,S0 sınıfı **inconclusive**.

## 5. Duyarlılık (doğrulayıcı değil)
θ için: B: [-0.999, 0.999] (inconclusive) · C: [0.000, 0.000] (inconclusive) · TB: [0.000, 0.000] (inconclusive). (Görev bootstrap'ı yalnız yaklaşık duyarlılık analizidir.)

## 6. Nerede ayrışıyor? (RQ3, yalnız betimsel)
| hücre | koşu çifti | araç düzeyinde ayrışan pay | medyan ilk farklı araç / token | medyan top-1 − top-2 logprob farkı (grammar öncesi) | aynı yol & ikisi başarılı | farklı yol & ikisi başarılı | ikisi başarısız aynı / farklı yol | uyuşmaz sonuç |
|---|---|---|---|---|---|---|---|---|
| D0S0E0 | 18 | 0.00 | — / — | — | 1.00 | 0.00 | 0.00 / 0.00 | 0.00 |
| D0S0E1 | 18 | 0.78 | 1.0 / 40.0 | 5.40 | 0.22 | 0.44 | 0.00 / 0.00 | 0.33 |
| D0S1E0 | 18 | 0.00 | — / — | — | 1.00 | 0.00 | 0.00 / 0.00 | 0.00 |
| D0S1E1 | 18 | 0.78 | 1.0 / 40.0 | 5.40 | 0.22 | 0.44 | 0.00 / 0.00 | 0.33 |
| D1S0E0 | 18 | 0.22 | 1.0 / 35.0 | 1.78 | 0.78 | 0.22 | 0.00 / 0.00 | 0.00 |
| D1S0E1 | 18 | 0.78 | 1.0 / 40.0 | 2.69 | 0.22 | 0.28 | 0.00 / 0.17 | 0.33 |
| D1S1E0 | 18 | 0.22 | 1.0 / 35.0 | 1.80 | 0.78 | 0.22 | 0.00 / 0.00 | 0.00 |
| D1S1E1 | 18 | 0.78 | 1.0 / 40.0 | 2.66 | 0.22 | 0.28 | 0.00 / 0.17 | 0.33 |

Not: pairs within a task x cell share runs (r(r-1)/2 pairs from r runs); not independent observations. İlk ayrışmanın başarısızlığa *neden olduğu* iddia edilmez. Şekil: `results/demo6/figs/fig_firstdiv.pdf`.
Nitel örnekler (`results/demo6/examples/`): example1_discordant_outcome_D0S0E1.md, example2_diff_path_both_success_D0S0E1.md, example3_diff_path_both_success_D1S0E0.md, example4_load_only_D0E1.md.

## 7. Keşifsel (ön kayıtsız) — yük tek başına bir koşuyu değiştiriyor mu?
- D0: CRN eşli 24 S1/S0 koşu çiftinin hiçbirinde yükün tamamlama metnini değiştirdiği gözlenmedi (0/24); bu oran için tek yönlü %95 üst sınır 0.117. (Gözlenmemesi "etki yok" anlamına gelmez.)
- D1: CRN eşli 24 S1/S0 koşu çiftinin hiçbirinde yükün tamamlama metnini değiştirdiği gözlenmedi (0/24); bu oran için tek yönlü %95 üst sınır 0.117. (Gözlenmemesi "etki yok" anlamına gelmez.)
- D0 odak çağrılarında (aynı istem) logprob kayması 122/122 çağrıda sıfırdan farklı (medyan maks |Δ| 0.0336, en çok 0.4452; grammar öncesi dağılım; aynı aday tokenlar karşılaştırıldığı için alt sınır).
- Bu bölüm **keşifseldir**; doğrulayıcı iddialara dayanak olmaz.

## 8. Sınırlılıklar
Tek küçük kuantize model, tek makine/arka uç, sabit görev paneli (gelecek görevlere genelleme yok), r = 4 ile sınırlı güç,
S1 gerçekleşen yükünün duvar saatine bağlılığı, logprob'ların grammar öncesi dağılım olması. **Bu bir DEMO'dur: 3 görev ve r=4 ile ön kayıtlı tasarımın (24 görev × r=6) çok altındadır; hiçbir sayı bulgu olarak kullanılamaz.**
