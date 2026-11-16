# CALIBRATION.md — Faz 2 kalibrasyon paketi (domain `calib`)

> Otomatik üretildi: `uv run python -m agentvar.reports.calib_summary && uv run python -m agentvar.reports.calib_doc`.
> Kaynak: `runs/calib/*` (ham JSONL git dışı) → `results/calib/summary.json`. Bu dosyadaki her sayı oradan gelir.
> Bu veriler **yalnız kalibrasyon** içindir (domain `calib`); doğrulayıcı analize girmez.
> **Üç (ya da on) aynı çıktı determinizm kanıtı değildir**: yalnız test edilen koşullarda farklılık gözlenmediğini söyler.

Kurulum: model Qwen3-4B-Instruct-2507 Q8_0, llama.cpp `dd099a6`, bayraklar `docs/ENVIRONMENT.md §4`, görevler: Faz 1'in iki
örnek görevi (`ex_files_easy`, `ex_inv_medium`; ana görevler Faz 3'te). Tekil çağrı kontrolleri, `repeats` koşusunda
toplanan 18 farklı gerçek odak istemi üzerinde (`runs/calib/single_prompts.json`) yapıldı.

## (c) Uzun sabit-seed tekrarları (×10, `--parallel 4`, boşta)
| task | cell | rep | n | distinct_texts | distinct_actions | outcomes |
|---|---|---|---|---|---|---|
| ex_files_easy | D0S0E0 | 0 | 10 | 1 | 1 | {'success': 10} |
| ex_files_easy | D1S0E1 | 0 | 10 | 1 | 1 | {'success': 10} |
| ex_inv_medium | D0S0E0 | 0 | 10 | 1 | 1 | {'success': 10} |
| ex_inv_medium | D1S0E1 | 0 | 10 | 1 | 1 | {'fail_verifier': 10} |

Logprob düzeyinde kontrol: aynı boşta D0 çağrılarının 81 tekrar çiftinde sıfırdan farklı logprob farkı
sayısı **0** (maks |Δ| = 0.0000). Boşta sistem bit düzeyinde tekrarlanabilir görünüyor; D1'de
sabit seed ile örnekleme de tekrarlanabilir (E1 dahil).

## (d) `n_probs` açık/kapalı eşleştirmesi
- Tekil çağrı: D0'da n_probs=5 ile 0 arasında aynı metin 18/18, D1 (sabit seed)
  18/18; n_probs=5 kendi tekrarı D0 18/18,
  D1 18/18.
- Episod düzeyi (n_probs=0, ×3) ile `repeats` (n_probs=5, ×10) karşılaştırması:
| task | cell | n_a | n_b | texts_identical | actions_identical |
|---|---|---|---|---|---|
| ex_files_easy | D0S0E0 | 3 | 10 | True | True |
| ex_files_easy | D1S0E1 | 3 | 10 | True | True |
| ex_inv_medium | D0S0E0 | 3 | 10 | True | True |
| ex_inv_medium | D1S0E1 | 3 | 10 | True | True |

Sonuç: test edilen koşullarda logprob istemek üretilen metni değiştirmedi. Protokol gereği `n_probs=5` bütün hücrelerde sabit.

## (b) Farklı önceki istek geçmişi
Her istem için: geçmişsiz / kısa önceki istek / uzun önceki istek / tekrar geçmişsiz (aralarda sunucu boşta beklenir).
Dört varyantın tümü aynı: 18/18 istem (kısa: 18,
uzun: 18). `cache_prompt=false` + `--cache-ram 0` altında önceki istek, sonrakini etkilemedi;
slot silme (bu sürümde 501) gerekmiyor.

## (a) `--parallel 1` ve `--parallel 4` (boşta)
- Tekil çağrı (aynı 18 istem): D0 aynı 18/18, D1 aynı 18/18.
- Episod düzeyi (`--parallel 1`, ×3) ile `repeats` (`--parallel 4`, ×10):
| task | cell | n_a | n_b | texts_identical | actions_identical |
|---|---|---|---|---|---|
| ex_files_easy | D0S0E0 | 3 | 10 | True | True |
| ex_files_easy | D1S0E1 | 3 | 10 | True | True |
| ex_inv_medium | D0S0E0 | 3 | 10 | True | True |
| ex_inv_medium | D1S0E1 | 3 | 10 | True | True |

Slot sayısı ayarı boşta çıktıyı değiştirmedi; dolayısıyla S0/S1 farkı "ayar farkı" ile karışmıyor (her iki düzey `--parallel 4`).

## (e) S1 yükünün gerçekten uygulandığının kanıtı ve oran seçimi
`/slots` her odak çağrı boyunca 100 ms aralıkla örneklendi (S0'da da). Bir çağrı "yüklü" ⇔ örneklerin medyanı ≥2 işlenen slot
(odak dahil; ölçüt veriden önce `docs/DECISIONS.md`'ye yazıldı).

| koşu | episod | odak çağrı | medyan≥2 payı | tüm örnek≥2 payı | ort. aktif slot | ort. episod s | S0'a oran | bg istek/hata | ort. boşaltma s |
|---|---|---|---|---|---|---|---|---|---|
| load_r0.05 | 6 | 27 | %100 | %100 | 3.77 | 13.6 | 1.26 | 21/0 | 4.7 |
| load_r0.1 | 6 | 27 | %100 | %100 | 3.79 | 13.4 | 1.24 | 22/0 | 5.7 |
| load_r0.2 | 6 | 27 | %100 | %100 | 3.94 | 13.5 | 1.26 | 25/0 | 5.9 |
| load_s0 | 6 | 27 | %0 | %0 | 1.00 | 10.8 | 1.00 | 0/0 | 0.0 |

S0'da ≥2 aktif slot görülen çağrı payı: %0 (beklenen 0).
Şekil: `docs/figs/calib_load.png` (çağrı sırasında aktif slot dağılımı).

**Seçim (önceden yazılmış kural):** ölçütü sağlayan en düşük oran → **0.05 istek/s/istemci**.
Aday sonuçları: 0.05: yüklü %100, süre ×1.26, 0.1: yüklü %100, süre ×1.24, 0.2: yüklü %100, süre ×1.26. Kısa kalibrasyon episodlarında yükü t=0'daki ilk üç arka plan isteği domine ediyor; daha uzun ana görevlerde düşük oranda boşluk oluşabilir — pilotta yeniden doğrulanır (Açık nokta 1).

## Mekanizma: yük sayısal olarak etkiliyor mu? (keşifsel kalibrasyon gözlemi)
- **Metin düzeyi:** D0'da S1 odak episodları S0 karşılıklarıyla aynı metni üretti: 18/18 episod
  (3 oran × 2 görev × 3 rep). Kasıtlı prefill çakışması testinde (odak decode'u sırasında 3 uzun arka plan prefill'i)
  metin aynı: t=0 18/18, kademeli 18/18.
- **Logprob düzeyi:** yük altında logprob'lar **değişiyor**:

| koşu | eşleşen çağrı | logprob farkı >0 | medyan maks abs Δ | maks abs Δ |
|---|---|---|---|---|
| load_r0.05 | 27 | 27 | 0.0315 | 0.1877 |
| load_r0.1 | 27 | 27 | 0.0319 | 0.1877 |
| load_r0.2 | 27 | 27 | 0.0370 | 0.1877 |

  Prefill çakışması testinde (ilk 3 token): t=0 18/18 çağrıda fark (maks |Δ| 0.0262),
  kademeli 18/18, boşta tekrar 0/18.
- **Yorum (dar):** bu sürüm/donanımda sunucu **batch-invariant değil**: eşzamanlı yük, aynı istemin logprob'larını sayısal olarak
  kaydırıyor; boşta ise kayma yok. İki kolay örnek görevde model çok emin olduğu için (seçilen tokenların logprob'u ≈0) bu kayma
  argmax'ı değiştirmedi. Greedy altında S'nin eylem düzeyinde etkisi, büyük olasılıkla ilk iki aday arasındaki marjın küçük olduğu
  karar noktalarının sıklığına bağlı olacaktır (RQ3 "ayrışma tokeninde logprob farkı" bunu ölçer). Bu bir **hipotezdir**; ana görevlerdeki
  durum pilot (Faz 4) ve ana deneyde ölçülür. S etkisinin sıfır çıkması da protokol §8'e göre raporlanacak geçerli bir sonuçtur.

## Termal kontrol (MacBook Air, fansız)
`repeats` koşusundaki 200 S0 odak çağrısında üretim hızı: ilk %10 ort. 26.7 tok/s, son %10 ort.
26.0 tok/s (min 23.9, maks 27.4). Şekil `docs/figs/calib_thermal.png`.
Hız dalgalanması boşta metni değiştirmedi (bkz. (c)); uzun koşularda izlenmeye devam edilir.

## Açık noktalar (sonraki fazlar)
1. Kalibrasyon yalnız 2 kolay/orta örnek görevle yapıldı; episodlar kısa. Yük ölçütü ana görevlerde pilotta (Faz 4) yeniden doğrulanır
   (≥%80 yüklü çağrı); sağlanmazsa oran önceden belirlenen sırayla (0.1 → 0.2) yükseltilir ve DECISIONS'a yazılır.
2. `n_probs` + `json_schema` birlikteyken dönen top-k olasılıkların grammar öncesi mi sonrası mı olduğu doğrulanmadı (adaylarda grammar
   dışı tokenlar görülüyor → büyük olasılıkla öncesi). RQ3 logprob farkı yorumunda belirtilecek.
3. Tekil çağrı kontrolleri 18 istemle sınırlı.
