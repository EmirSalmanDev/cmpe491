# Süreç raporu — agentvar bitirme projesi (tek sayfa)

> 2026-11-17 · Otomatik üretildi (`uv run python -m agentvar.reports.process_report`); sayılar makine üretimi
> dosyalardan okunur (kaynaklar belgenin sonunda). Ayrıntılı durum: `docs/PROGRESS.md`; kararlar: `docs/DECISIONS.md`.

## Soru ve tasarım
Aynı görev aynı yerel ajanla tekrar çalıştırıldığında sonuç ve eylem dizisi neden değişiyor? Sabit, kuantize bir modelde
(Qwen3-4B-Instruct-2507 Q8_0, llama.cpp Metal, Apple M5) üç müdahale 2×2×2 faktöriyel olarak açılıp kapatılıyor:
**D** decoding (greedy/örnekleme), **S** sunucu yükü (yalnız/3 eşzamanlı arka plan isteği), **E** ortam (temiz/sınırlı
perturbasyon: geçici hata + liste sırası). Ana ölçüt θ: greedy altında S×E etkileşimi; başarıyı yalnız kod tabanlı doğrulayıcı belirler.

## Ne yapıldı (Faz 0–7)
| Faz | Sonuç |
|---|---|
| 0–1 Altyapı | Sabit llama.cpp commit'i, model SHA kayıtlı; saf durum makinesi ortam (14 araç), çerçevesiz ajan döngüsü, JSONL log; greedy tekrarlar birebir aynı (sanity). |
| 2 Kalibrasyon | Boşta 10 tekrar: 4/4 koşulda tek metin; logprob kayması 0/81. S1 yükü (kapalı döngü) kabul: sağlandı (yüklü çağrı %100). Yük logprob'ları 57/57 çağrıda kaydırıyor, metni değiştirmiyor → sunucu batch-invariant değil. |
| 3 Görevler | 24 ana + 4 pilot görev; doğrulayıcı/oracle/bozuk çözüm testleri; iki bağımsız denetim PASS. |
| 4 Pilot | Zorluk: ilk başarı %69, ayar sonrası %59; 10/24 görev uçta değil (tavan 8, taban 6). Simülasyon: r=6, yöntem A (kapsam 0.946, θ=0.10'da güç 0.37). |
| 5 Dondurma | Ön kayıt (EN) + analiz kodu donduruldu (`protocol-v3`, `analysis-v1`); denetim BLOCK → yük etkisizken dejenere aralık sorunu S-uyuşmazlık sınırıyla çözüldü (simülasyonda bu durumda "hassas sınır" olasılığı 1.00) → OK. Danışman onayı alındı. |
| 6 Ana deney | **Yapılmadı.** M5'te 19/1152 episodda ısınma nedeniyle durduruldu (veri saklandı, analize girmez). Yerine geçici demo: 3 görev × 8 hücre × r=4 = 96 episod, bütünlük OK. |
| 7 Analiz | Rapor katmanı demo veriyle kuruldu ve denetlendi (OK); tekrar koşuda aynı `numbers.json`. |

Tüm koşu blokları (344 birim; pilot, zorluk, yük kontrolü, demo) bütünlük kontrolünden geçti: seed, köken, temiz git, yük kuralı.

## Demo'nun gösterdikleri (bulgu DEĞİL — ölçek çok küçük)
- Ortam perturbasyonu koşular arası farklılık yaratıyor: V(D0,S0,E1) = 0.33, temiz ortamda V(D0,S0,E0) = 0.00.
- Yük, aynı seed'li koşuların metnini hiç değiştirmedi: D0 0/24, D1 0/24 (üst sınır 0.12); logprob'ları ise sayısal olarak kaydırdı.
- θ = 0.00, aralık [-0.79, 0.79] → **inconclusive** (3 görevle beklenen).

## Açık işler ve kararlar
1. **Ön kayıtlı ana deney** (24 × 8 × 6 = 1152 episod, tahmini 8.8 saat) koşulmalı: bu Mac'te gecelere bölerek ya da başka bir
   Apple Silicon Mac'te (`docs/HANDOFF_PHASE6.md`). Makaledeki sonuçlar yalnız bu veriden gelebilir.
2. Sonra Faz 7'yi gerçek veride koşmak (iki komut) ve Faz 9 makalesi (LaTeX, İngilizce; sayılar makrolardan, demo sızamaz).
3. Bilinen sınırlılıklar: tek küçük model ve makine; görevlerin bir kısmı hep başarılı/başarısız; r=6 ile güç sınırlı; yük
   bu görevlerde seçimi değiştirmiyorsa ana sonuç büyük olasılıkla "hassas sınır" (pratik önemsizlik) olur.

<sub>Kaynaklar: results/calib/summary.json · results/pilot/summary.json · results/pilot/sim_intervals.json · results/demo6/numbers.json ·
results/demo6/exploratory/s_identity.json · runs/{pilot,difficulty,difficulty2,loadcheck,demo6}/integrity.json ·
runs/main_aborted_m5_20261117/progress.json (yerel).</sub>
