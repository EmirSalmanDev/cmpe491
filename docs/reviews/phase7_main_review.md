# Faz 7 kapı incelemesi — ana deney sonuçları (`runs/main`, etiket `data-main-v1`)

İnceleyen: methodology-reviewer (salt-okunur; yalnız bu dosya yazıldı). Tarih: 2026-11-26. Dal: `phase/6-main-mbp-m5`.
İncelenen: `docs/RESULTS_SUMMARY.md`, `results/{numbers.json,details.json,tables,exploratory,examples,figs}`,
`runs/main/INTEGRITY.md`, `docs/PREREGISTRATION.md`, `docs/PROTOCOL.md` §7–§8, `docs/DECISIONS.md:49`, `docs/ENVIRONMENT.md` §7.

## 0. Yaptığım doğrulamalar
- `shasum -a 256 results/numbers.json` → `cb36e1739d84…` (yeniden koşumla aynı olduğu söylenen hash ile eşleşiyor).
- `git diff protocol-v3 HEAD` ve `git diff analysis-v1 HEAD` boş: `docs/PROTOCOL.md`, `docs/PREREGISTRATION.md`,
  `agentvar/analysis/confirmatory/`, `configs/main.yaml` → dondurulmuş dosyalarda değişiklik yok.
- `uv run pytest -q` → 798 passed, 1 skipped.
- `runs/main/episodes.jsonl`: 1152 episod satırı, tek `git_sha` (5d014dc6…), tek `flags_hash` (956a2dc5…). Her zaman başarılı / hiç başarılı olmayan
  görev listeleri (RESULTS_SUMMARY:13) episodlardan bağımsız olarak yeniden hesaplandı → aynı.
- CRN eşli S1-S0 farklarını episodlardan yeniden çıkardım (aşağıdaki M1/M3 bu hesaba dayanıyor):
  - D0·E0: fark yok. **D0·E1: yalnız `c03`, tekrar 2, 3, 4, üçünde de S0 başarılı → S1 başarısız.**
  - D1·E0: c05 r3, c05 r5, f05 r2, i03 r0 (yalnız eylem farkı, sonuç farkı yok). D1·E1: c03 r2, r3, r4.
- Holm (5'li aile) elle kontrol edildi: E p=2.96e-6 → p_Holm 1.48e-5 (red); D p=0.134 → 0.536; S p=1; SxD ve θ_distance p=NA → asla reddedilmez (prereg §6.2/5). Doğru.
- Sıfır olay sınırı S|D0,E0: U = 1 − 0.025^(1/72) = 0.0499 → prereg §6.2/4 ile tutarlı.

## 1. Kontrol listesi
| # | Madde | Durum |
|---|---|---|
| 1 | Faktör yalıtımı (S0/S1 yalnız yükte farklı) | OK — tek flags_hash; S0 kontrolü >1 slot payı 0.000; S1 yüklü pay 1.00 (INTEGRITY.md:11-16) |
| 2 | Gizli değişkenlik | OK — S1'in duvar saatine bağlılığı açıklanmış (RESULTS_SUMMARY:76) |
| 3 | Seed alanları / CRN / pilot verisi | OK — yalnız `main`; iptal edilen 19 Air episodu analize girmiyor (`runs/main_aborted_m5_20261117/ABORTED.md`) |
| 4 | E1-v3 bileşik perturbasyon yorumu | ISSUE (m1) — özet E etkisini "bileşik perturbasyon" diye adlandırmıyor |
| 5 | Analiz ön kayda uygun | OK — θ, yöntem A, 6'lı aile, Holm, TB "yaklaşık duyarlılık" etiketiyle |
| 6 | İddialar | ISSUE (M1, M3, m2) — sınıflar doğru, fakat θ'nın kırılganlığı ve yükün c03'teki yönlü etkisi açıklanmalı |
| 7 | Bütünlük / izlenebilirlik | OK — kontrol ettiğim her sayı `results/` veya `runs/main/` ile eşleşti; 0 eksik, 0 infra |
| 8 | Yeniden üretilebilirlik | ISSUE (m7) — `Makefile`'da `reproduce` ve `check-numbers` hedefi yok; `results/` henüz izlenmiyor (untracked) |

## 2. Sınıflandırma denetimi (PROTOCOL §8 / prereg §6)
| kontrast | aralık | yayımlanan sınıf | kurala göre | Holm |
|---|---|---|---|---|
| θ | [−0.074, 0.046], yöntem A, df=2 | precise bound | doğru (0'ı içeriyor, tamamı ±0.10 içinde) | — (birincil) |
| S\|D0,E0 | [−0.050, 0.050], sıfır olay | precise bound | doğru (§6.2/4) | ret yok, doğru |
| E\|D0,S0 | [0.190, 0.365] | informative effect | doğru | ret, doğru |
| D\|S0,E0 | [−0.017, 0.1005] | inconclusive | doğru (üst sınır δ'yı 0.0005 aşıyor) | ret yok, doğru |
| S×D\|E0 | ±0.082, S-uyuşmazlık k=0/72 | precise bound | doğru (§6.1) | ret yok (p=NA), doğru |
| θ_distance | ±0.170, S-uyuşmazlık k=2/72 | inconclusive | doğru (§6.1 / §6.2/7) | ret yok, doğru |

Tüm sınıflar ve Holm kararları ön kayıtlı kurala uyuyor. "Etki yok" ifadesi hiçbir yerde kullanılmamış; hassas sınır yorumu doğru kapsamlandırılmış (RESULTS_SUMMARY:31).

## 3. Bulgular

### M1 — MAJOR (raporda açıklanmalı; sınıf değiştirilmemeli): θ'nın "precise bound" sınıfı tek bir göreve dayanıyor ve kırılgan
- Kanıt: `results/details.json` → `contrasts.theta.per_task` 24 görevin 23'ünde 0.0, yalnız `c03` = −0.2; `contrasts.theta.A.df = 2.0`,
  `se = 1/72`. Yöntem A'nın t aralığı fiilen tek görevin 3 çift-değerinden (−1, 0, 0) gelen varyansla kuruluyor.
- Aynı veri için ön kayıtla birlikte raporlanması zorunlu olan S-uyuşmazlık sınırı ±0.170 (k=2/72) → **inconclusive** olurdu;
  duyarlılık B de inconclusive (`numbers.json: sensitivity.theta.B.class`). C ve TB precise bound.
- Bıçak sırtı: c03'teki aynı üç yük-kaynaklı çevrilme 3 ayrı çifte düşseydi (ör. r0, r2, r4), çift değerleri (−1, −1, −1) olur,
  yöntem A sıfır genişlikli olur, §6.1 devreye girer ve sınıf (k=3) inconclusive olurdu. Yani daha *büyük* tutarlı bir yük etkisi
  daha *zayıf* sınıf verirdi. Ön kayıtlı simülasyon (`results/pilot/sim_intervals.md`) etkinin tek göreve yoğunlaştığı senaryoyu
  modellemiyor (prereg §6 "Simulation limits" bunu kısmen kabul ediyor); gözlenen genişlik 0.12, θ=0'daki simüle medyan genişliğin (0.19) altında.
- Karar: ön kayıtlı birincil sınıf **precise bound** olarak kalır (değiştirmek ön kayıttan sapma olurdu). Fakat rapor ve makale bunu
  "yalnız test edilen sistem için, tek bir görevde gözlenen S-uyuşmazlığına dayanan, kırılgan bir hassas sınır" diye sunmalı.
- Düzeltme yeri: `agentvar/reports/results_doc.py` §3 bloğu (~satır 156-161; çıktı `docs/RESULTS_SUMMARY.md:30-33`):
  `details.json`'dan sıfırdan farklı görev sayısı ve kimliği, `theta.df`, ve "S-uyuşmazlık sınırı altında sınıf inconclusive olurdu;
  B inconclusive" cümlesi eklenmeli (betimsel/duyarlılık etiketiyle). Makalenin Results + Limitations bölümüne de aynı açıklama.

### M2 — MAJOR (raporda eksik): donanım sapması ve iptal edilen blok RESULTS_SUMMARY'de yok
- `docs/RESULTS_SUMMARY.md:75` yalnız "tek makine/arka uç" diyor. Prereg §13 (`docs/PREREGISTRATION.md:201`) "one machine (Apple M5, Metal)";
  koşu MacBook Pro Mac17,2 üzerinde (`docs/DECISIONS.md:49`, `docs/ENVIRONMENT.md` §7). Aynı yonga, tüm blok tek makinede, tek flags_hash —
  bu sapma ana kontrastı geçersiz kılmaz, ancak raporda açıkça belirtilmeli.
- Ayrıca `runs/main_aborted_m5_20261117/` (19/1152 episod, Air, ısınma nedeniyle durduruldu, analize girmiyor) raporda sayısıyla anılmalı (sessiz eleme kuralı, CLAUDE.md §2.5).
- Düzeltme yeri: `agentvar/reports/results_doc.py:187` (Sınırlılıklar) ve §1 (Veri ve bütünlük) bloğu; makalede Methods altında "Deviations from preregistration" paragrafı.

### M3 — MODERATE: yükün D0'daki tek gözlenen etkisi yönlü ve tek göreve yoğunlaşmış; özet bunu göstermiyor
- D0·E1'de üç S-farkının hepsi `c03` r2/r3/r4'te ve hepsi S0 başarılı → S1 başarısız (INTEGRITY.md:21 vs 23: başarı 84 → 81).
  D1·E1'de de c03 r2-r4 yine yükle değişiyor. Bu, V metriğinin büyük ölçüde maskelediği yönlü bir başarı farkı.
- RESULTS_SUMMARY:46 (H1) yalnız E0 sonucunu (0/72) veriyor; :69 keşifsel bölüm 4/288'i E düzeyine bölmüyor. Okur yükün etkisiz olduğu
  sonucunu çıkarabilir; bu doğru değil (D0'da yük 288 CRN çiftinin 4'ünde metni, 3'ünde sonucu değiştirdi).
- Düzeltme: `agentvar/analysis/exploratory/s_identity.py` çıktısına E düzeyi ve görev kırılımı eklensin; `results_doc.py` §7'de
  "keşifsel" etiketiyle raporlansın. `results/examples/example4_load_only_D0E1.md` metni birebir aynı olan c01'i gösteriyor;
  keşifsel bir ek örnek olarak c03 r4 (D0·S0·E1 vs D0·S1·E1) eklenmesi önerilir (nedensellik dili olmadan: yük müdahalesinin toplam etkisi, ilk ayrışma değil).
- 288 CRN çiftinin üst sınırı (RESULTS_SUMMARY:69-70) bağımsızlık varsayıyor; çiftler görev içinde kümelenmiş (D0 farklarının 3/4'ü c03). Bu not eklenmeli.

### m1 — MINOR: E etkisi "bileşik perturbasyon" olarak ve tasarım gereği sıfır tabanla birlikte yorumlanmalı
- RESULTS_SUMMARY:48 (H3) ve :40. Prereg §3: hata ve sıra etkileri tek bileşik perturbasyon. Ayrıca V(D0,S0,E0)=0 tasarım gereğidir (prereg §6.0),
  bu yüzden E|D0,S0 = "tekrarlar arasında değişen ortam seed'lerinin deterministik tabana eklediği ayrışma"dır. "Informative effect"
  sınıfının izin verdiği iddia (dar kapsamlı yeni ampirik bilgi) bu çerçeveyle yazılmalı. Yer: `results_doc.py:170`.

### m2 — MINOR: H2 satırında hüküm yok
- RESULTS_SUMMARY:47 sayıları listeliyor ama H2'nin ("D en büyük tek kaynak") bu panelde desteklenmediğini söylemiyor. D inconclusive
  (üst sınır 0.1005); D ile E arasında ön kayıtlı bir karşılaştırma yok, bu yüzden "E D'den büyük" çıkarımsal bir iddia olarak yazılmamalı,
  yalnız betimsel. Yer: `results_doc.py:169`.

### m3 — MINOR: kontrast tablosunda nokta tahmini ile hücre V'leri tutarsız görünüyor
- RESULTS_SUMMARY:40 E nokta 0.278, oysa §2'deki hücre V farkı 0.228 (tüm-çift). Prereg §6.2/1 gereği nokta = ayrık-çift tahmini; doğru ama
  açıklanmamış. `results/tables/table2_contrasts.tex` "All-pairs" sütununu veriyor; `results_doc.py` §4 tablosuna da eklenmeli.

### m4 — MINOR: θ_distance notu yanıltıcı ifade içeriyor (dondurulmuş kod; raporda tekrarlanmamalı)
- `numbers.json: contrast.theta_distance.note` "S1 runs reproduce S0 runs" diyor, oysa k=2 ve tüm-çift tahmini −0.00125 (c03).
  Doğrusu: "ayrık-çift kontrastlarının hepsi 0, fakat 2 blok S-uyuşmaz". Ayrıca `degenerate: false` iken aralık sıfır genişlikli.
  Bunlar `confirmatory/` içinde, değiştirilemez; makale bu notu alıntılamamalı, doğru ifadeyi kullanmalı.

### m5 — MINOR: RQ3 logprob farkı E1 hücrelerinde "yakın eşitlik" ölçüsü değil
- RESULTS_SUMMARY:57-63: D0·E1'de medyan top-1 − top-2 farkı 11.35. Greedy altında E1'deki ayrışma farklı gözlemlerden (hata/sıralama)
  kaynaklanır; ilk farklı tokenda iki koşu farklı istem görmektedir. Bu sütunun "ayrışma tokeni"nde örnekleme yakın-eşitliğini yalnız
  aynı istem altında ifade ettiği bir not eklenmeli. Yer: `results_doc.py` §6 notu (~satır 180).

### m6 — MINOR (sunum)
- `results/tables/table2_contrasts.tex`: E için p = 0.0000 → "<0.0001" yazılmalı (`report_tables.py`).
- RESULTS_SUMMARY:65 notun ilk cümlesi İngilizce, belge Türkçe.
- S|D0,E0 satırında (RESULTS_SUMMARY:39/46) "sıfır olay gözlendi; etki yokluğu kanıtı değildir" cümlesi açıkça yazılmalı (`numbers.json` notunda var, özette yok). Üst sınır verildiği için kural 8 ihlali değil.

### m7 — MINOR: yeniden üretilebilirlik
- `Makefile`'da `reproduce` ve `check-numbers` hedefleri yok (yalnız `analysis`, `results-report`; Makefile:91,101). Faz 8/makale öncesi eklenmeli.
- `results/` ve `docs/RESULTS_SUMMARY.md` henüz git'te izlenmiyor; `results-v1` etiketinden önce commit'lenmeli.

## 4. Özel sorular
1. Sınıf düzeyleri §8 ile tutarlı mı? **Evet** (tablo §2); θ için kırılganlık açıklaması gerekli (M1).
2. Nedensellik dili: **OK.** "İlk ayrışmanın başarısızlığa neden olduğu iddia edilmez" (RESULTS_SUMMARY:65); örneklerde "nedensellik iddiası yok". Yük→c03 çevrilmesi raporlanırken randomize S'nin toplam etkisi olarak ifade edilmeli.
3. Keşifsel etiket: **OK** (RESULTS_SUMMARY:68,72; `s_identity.json: label`). M3 eklemeleri de aynı etiketi taşımalı.
4. Sıfır ayrışma + üst sınır: **OK** (S|D0,E0 ±0.050, S×D ±0.082, keşifsel üst sınırlar); m6'daki açık cümle önerilir.
5. Donanım sapması raporda: **EKSİK** (M2).
6. İzlenebilirlik: **OK** — RESULTS_SUMMARY'deki tüm sayılar `numbers.json`, `exploratory/s_identity.json`, `runs/main/INTEGRITY.md` veya `episodes.jsonl` ile eşleşti.

## 5. Hüküm
Ana kontrastı veya bir iddiayı geçersiz kılan bir sorun yok: veri bütün, dondurulmuş analiz değişmemiş, sınıflar ve Holm kararları
ön kayda uygun. M1 ve M2, makale/rapor metni yazılmadan önce rapor katmanında düzeltilmeli; M1 bir sınıf değişikliği değil, zorunlu bir şeffaflık açıklamasıdır.

(İlk hüküm: VERDICT OK — yukarıdaki §5.)

## 6. Yeniden kontrol (yalnız M1/M2, 2026-11-26)
Kontrol edilen: yeniden üretilmiş `docs/RESULTS_SUMMARY.md` ve `git diff agentvar/reports/results_doc.py` (yalnız rapor katmanı değişti; dondurulmuş dosyalarda değişiklik yok).
`results/numbers.json` sha256 hâlâ `cb36e1739d84…`.

- **M2: ÇÖZÜLDÜ.** RESULTS_SUMMARY:14 donanım sapmasını (Air yerine MacBook Pro Mac17,2, tek makine, sıfırdan koşu) ve analize girmeyen
  19 episodluk iptal bloğunu (`runs/main_aborted_m5_20261117/`) DECISIONS/ENVIRONMENT referanslarıyla belirtiyor; §8 (:77) sapmayı adıyla anıyor.
  Küçük not: "19" ve "Mac17,2" `results_doc.py` içinde sabit metin. Bunlar `runs/main_aborted_m5_20261117/progress.json` (`done: 19`) ve
  `docs/ENVIRONMENT.md` §7 ile izlenebilir; makalede sayı kuralı için 19'u `progress.json`'dan okumak tercih edilir.
- **M1: ÇÖZÜLDÜ (bir ifade düzeltmesi önerilir).** RESULTS_SUMMARY:35 yoğunlaşmayı açıklıyor (24 görevin 23'ünde 0, yalnız c03),
  sınıfın değişmediğini söylüyor ve S-uyuşmazlık sınırının (±0.170) δ'dan geniş olduğunu belirtiyor; B'nin inconclusive olduğu §5'te zaten yazıyor.
  - Ifade hatası (MINOR): metin bunları "yöntem A'nın görev düzeyi θ katkıları" diye adlandırıyor, oysa `details.json: contrasts.theta.per_task`
    **tüm-çift** görev değerleridir (c03 = −0.200; ortalaması −0.2/24 = −0.00833 = `theta.point_allpairs`). c03'ün yöntem A (ayrık-çift)
    değeri −1/3'tür. Düzeltme: `results_doc.py` içinde `theta_conc` metnindeki "yöntem A'nın görev düzeyi θ katkıları" → "görev düzeyi (tüm-çift) θ katkıları".
    Görev kümesi (yalnız c03) iki tahmincide de aynı olduğu için iddia değişmez.
  - Makale aşamasına açık bırakılan noktalar: yöntem A df = 2 (`theta.df`) ve bıçak sırtı gözlemi (aynı çevrilmeler 3 ayrı çifte düşseydi sınıf
    inconclusive olurdu) Limitations bölümünde yazılmalı.
- M3 ve m1–m7 makale fazı için açık kalıyor.

VERDICT: OK
