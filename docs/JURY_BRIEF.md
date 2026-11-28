# Jüriye özet (1 sayfa)

> Otomatik üretildi (`python -m agentvar.reports.jury_brief`); sayılar `results/numbers.json` ve
> `results/paper/numbers_extra.json`'dan gelir. Makale: `paper/build/main.pdf` (İngilizce).

**Soru.** Aynı LLM ajanı aynı göreve tekrar çalıştırıldığında sonuç neden değişiyor? Yerel, kuantize bir model
(Qwen3-4B-Instruct-2507, Q8_0; llama.cpp, Apple Silicon/Metal) üzerinde üç müdahaleyi faktöriyel olarak açıp kapattık:
**D** decoding (greedy / örnekleme), **S** sunucu yükü (tek episod / eşzamanlı arka plan yükü), **E** ortam (temiz /
sınırlı bileşik perturbasyon: geçici araç hataları + liste sırası). 2×2×2 = 8 hücre, 24 görev,
r = 6 → 1152/1152 episod; başarıyı yalnız kod tabanlı son-durum
doğrulayıcısı belirler.

**Ölçüt ve ana hipotez (ön kayıtlı).** V = iki bağımsız koşunun farklı başarı sonucu verme olasılığı. Ana katkı:
greedy altında yük × ortam etkileşimi θ = [V(D0,S1,E1) − V(D0,S0,E1)] − [V(D0,S1,E0) − V(D0,S0,E0)]. Protokol ve analiz
kodu ana koşudan önce donduruldu (danışman onayı); sınıflandırma δ = 0.1 ile önceden tanımlıydı.

**Ana sonuç.** θ = -0.014, %95 aralık [-0.074, 0.046] →
**hassas sınır**: test edilen sistem için etkileşim ±0.1 içinde. Bu sınır **kırılgandır**:
24 görevin 23'ünde katkı sıfır, yalnız `c03`
katkı veriyor; birlikte raporlanan S-uyuşmazlık sınırı (±0.170) δ'dan geniş. "Etki yok"
denmez.

**İkincil sonuçlar (Holm).**
- Ortam (E | D0,S0): 0.278 [0.190, 0.365] → **bilgilendirici etki** (tek bileşik perturbasyon; bu sistem ve panel için).
- Yük (S | D0,E0): temiz ortamda hiç ayrışma yok, [-0.050, 0.050] → **hassas sınır** (sıfır olay ≠ etki yok).
- Decoding (D | S0,E0): 0.042 [-0.017, 0.101] → **sonuçsuz**; "D en büyük kaynak" hipotezi desteklenmedi.

**Keşifsel (ön kayıtsız).** Yük greedy koşularda aynı istemli 2035 çağrının
2035'inde logprob'ları kaydırdı; 288 CRN çiftinin
4'ünde metni, 3'ünde doğrulanmış sonucu değiştirdi — hepsi
bozulmuş ortamda (E1). Yani yük etkisiz değil; etkisi seyrek ve göreve yoğunlaşmış.

**Sınırlılıklar.** Tek küçük kuantize model, tek makine/Metal, sabit 24 görevlik panel, r = 6
ile sınırlı güç, E1 bileşik, ön kayıttan donanım sapması (aynı M5 yongası, farklı fiziksel Mac; iptal edilen
19 episodluk blok analize girmez). Opsiyonel tanı/C2 fazı koşulmadı.

**Yeniden üretim.** `make reproduce`: arşivlenmiş loglardan tüm tablo/şekil/makroları yeniden üretir, commit'li
sonuçlarla birebir aynı olduğunu doğrular ve makaleyi derler. Claude (Anthropic) kod/metin yazımında kullanıldı;
test edilen ajan yerel modeldir (makale, "AI assistance").
