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

Slot sayısı ayarı boşta çıktıyı değiştirmedi. (Not: S0/S1'in ayar farkıyla karışmaması bu teste değil, iki düzeyin birebir aynı
sunucu komutunu kullanmasına dayanır — `runs/calib/*/server_cmd.txt` aynı; bu test yalnız `--parallel` ayarının boşta etkisiz olduğunu gösterir.)

## (e) S1 yükünün gerçekten uygulandığının kanıtı
### (e1) İlk tasarım: Poisson modu (artık protokol modu değil)
`/slots` her odak çağrı boyunca 100 ms aralıkla örneklendi (S0'da da). Bir çağrı "yüklü" ⇔ örneklerin medyanı ≥2 işlenen slot
(odak dahil; ölçüt veriden önce `docs/DECISIONS.md`'ye yazıldı).

| koşu | episod | odak çağrı | medyan≥2 payı | tüm örnek≥2 payı | ort. aktif slot | ort. episod s | S0'a oran | bg istek/hata | ort. boşaltma s |
|---|---|---|---|---|---|---|---|---|---|
| load_closed | 12 | 57 | %100 | %100 | 3.98 | 11.2 | 1.04 | 53/0 | 5.3 |
| load_r0.05 | 6 | 27 | %100 | %100 | 3.77 | 13.6 | 1.26 | 21/0 | 4.7 |
| load_r0.1 | 6 | 27 | %100 | %100 | 3.79 | 13.4 | 1.24 | 22/0 | 5.7 |
| load_r0.2 | 6 | 27 | %100 | %100 | 3.94 | 13.5 | 1.26 | 25/0 | 5.9 |
| load_s0 | 6 | 27 | %0 | %0 | 1.00 | 10.8 | 1.00 | 0/0 | 0.0 |

S0'da ≥2 aktif slot görülen çağrı payı: %0 (beklenen 0).
Şekil: `docs/figs/calib_load.png` (çağrı sırasında aktif slot dağılımı).

Önceden yazılmış kural en düşük oranı (0.05/s/istemci) seçti; ancak **seçim bilgi taşımıyor** (metodoloji incelemesi M1):
0.05 koşusunda 18/21 arka plan isteği t=0 patlamasıydı; kısa
episodlar bütünüyle bu patlamanın içinde kaldı. Ayrıca Poisson yükü episod boyunca seyrelir, daha uzun E1 episodları daha az yük alır (M2).
Bu yüzden S1 **kapalı döngüye** çevrildi (DECISIONS 2026-11-17); Poisson sonuçları yalnız kayıt içindir.

### (e2) Protokol modu: kapalı döngü (3 arka plan isteği sürekli uçuşta)
Kabul kuralı ölçümden önce yazılıp commit'lendi (DECISIONS 2026-11-17). Sonuç (KABUL):

| E | odak çağrı | yüklü pay | ikinci yarı yüklü pay | ort. aktif slot | ort. episod s | aynı E'de S0'a oran |
|---|---|---|---|---|---|---|
| E0 | 27 | %100 | %100 | 3.99 | 10.1 | 0.94 |
| E1 | 30 | %100 | %100 | 3.97 | 12.2 | 1.09 |

Tüm çağrılarda yüklü pay %100, episodun ikinci yarısında %100;
E1−E0 ortalama aktif slot farkı -0.01; arka plan istek/hata 53/0.
Ölçütler: {'a_frac_loaded_ge_0.8': True, 'b_second_half_ge_0.8': True, 'c_E_mean_active_diff_le_0.25': True, 'd_wall_ratio_le_2': True}. Sınırlılık: yalnız 2 kısa örnek görev; Faz 4 pilotunda uzun/zor görevlerle aynı kural yeniden uygulanır.

## Mekanizma: yük sayısal olarak etkiliyor mu? (keşifsel kalibrasyon gözlemi)
- **Metin düzeyi:** D0'da S1 odak episodları aynı E düzeyindeki S0 karşılıklarıyla aynı metni üretti: 30/30 episod
  (Poisson 3 oran × 2 görev × 3 rep + kapalı döngü E0/E1 × 2 görev × 3 rep). Kasıtlı prefill çakışması testinde (odak decode'u sırasında 3 uzun arka plan prefill'i)
  metin aynı: t=0 18/18, kademeli 18/18.
- **Logprob düzeyi:** yük altında logprob'lar **değişiyor**:

| koşu | eşleşen çağrı | logprob farkı >0 | medyan maks abs Δ | maks abs Δ |
|---|---|---|---|---|
| load_closed | 57 | 57 | 0.0441 | 0.1877 |
| load_r0.05 | 27 | 27 | 0.0315 | 0.1877 |
| load_r0.1 | 27 | 27 | 0.0319 | 0.1877 |
| load_r0.2 | 27 | 27 | 0.0370 | 0.1877 |

  Prefill çakışması testinde (ilk 3 token): t=0 18/18 çağrıda fark (maks |Δ| 0.0262),
  kademeli 18/18, boşta tekrar 0/18.
- **Yorum (dar):** bu sürüm/donanımda sunucu **batch-invariant değil**: eşzamanlı yük, aynı istemin logprob'larını sayısal olarak
  kaydırıyor; boşta ise kayma yok. İki kolay örnek görevde model çok emin: S0 D0 odak çağrılarında seçilen tokenların logprob medyanı
  0.00000, %5'lik dilim -0.273, en düşük -17.856 (570 token; > −0.01 olanların payı
  %91); bu kayma argmax'ı değiştirmedi. Greedy altında S'nin eylem düzeyinde etkisi, büyük olasılıkla ilk iki aday arasındaki marjın küçük olduğu
  karar noktalarının sıklığına bağlı olacaktır (RQ3 "ayrışma tokeninde logprob farkı" bunu ölçer). Bu bir **hipotezdir**; ana görevlerdeki
  durum pilot (Faz 4) ve ana deneyde ölçülür. S etkisinin sıfır çıkması da protokol §8'e göre raporlanacak geçerli bir sonuçtur.

## Termal kontrol (MacBook Air, fansız)
`repeats` koşusundaki 200 S0 odak çağrısında üretim hızı: ilk %10 ort. 26.7 tok/s, son %10 ort.
26.0 tok/s (min 23.9, maks 27.4). Şekil `docs/figs/calib_thermal.png`.
Hız dalgalanması boşta metni değiştirmedi (bkz. (c)); uzun koşularda izlenmeye devam edilir.

## Sınırlılıklar ve kayıt notları
- S1'de odak istek farklı slotlara düşebilir (`serving.id_slot` loglanır); bu S tedavisinin parçasıdır, ayrı bir karıştırıcı değildir.
- S1 gerçekleşen yükü duvar saatine bağlıdır; S1 episodları bit düzeyinde yeniden oynatılamaz (nominal dizi seed'li, gerçekleşen yük loglu).
- `runs/calib/overlap_crashed_attempt1/`: overlap kontrolünün ilk denemesi kod hatasıyla (eksik import) 1 satırda çöktü; silinmedi,
  analize alınmadı, kontrol baştan koşuldu (`runs/calib/overlap/`).
- Kalibrasyon koşuları kirli git ağacıyla loglandı (`git_sha` sonu `-dirty`); pilot/main için temiz ağaç artık zorunlu.

## Açık noktalar (sonraki fazlar)
1. Kalibrasyon yalnız 2 kolay/orta örnek görevle yapıldı; episodlar kısa. Kapalı döngü kabul kuralı pilotta (Faz 4) ana görevlerle,
   özellikle uzun/zor görevler ve episodun ikinci yarısı için yeniden uygulanır; sağlanmazsa durulur ve kullanıcıya bildirilir.
2. `n_probs` + `json_schema` birlikteyken dönen top-k olasılıklar büyük olasılıkla **grammar öncesi** dağılımdır: greedy (D0) altında
   seçilen tokenın logprob'u -17.86'e kadar iniyor (grammar'ın zorladığı token) ve adaylarda grammar dışı tokenlar görülüyor.
   Kaynak kodda doğrulanmadı. RQ3 "ayrışma tokeninde ilk iki aday logprob farkı" bu dağılım üzerinden tanımlanacak ve bu not raporda belirtilecek.
3. Tekil çağrı kontrolleri 18 istemle sınırlı.
