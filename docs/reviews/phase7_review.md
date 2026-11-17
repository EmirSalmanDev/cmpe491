# Faz 7 metodoloji incelemesi (DEMO veri, rapor katmanı)

İnceleyen: methodology-reviewer (bu işi yazmadı). Tarih: 2026-11-17. Branch `phase/7-demo` (HEAD fa650ca).
Kapsam: `runs/demo6` (alan `calib`, 3 görev × 8 hücre × r=4) üzerinde dondurulmuş analiz çıktıları
`results/demo6/{numbers,details}.json` ve yeni (dondurulmamış) rapor katmanı:
`agentvar/analysis/exploratory/s_identity.py`, `agentvar/reports/{figures,examples,results_doc}.py`, `Makefile` `results-report`,
`docs/RESULTS_SUMMARY_DEMO.md`. Ön kayıtlı ana deney henüz koşulmadı; bu inceleme bir bulguyu değil hattı denetler.

## Kontrol listesi

| # | Madde | Durum |
|---|---|---|
| 1 | Faktör izolasyonu | OK (bu fazda değişiklik yok; demo yük kabulü `load.accept.all=true`, S0 kontrolü 0) |
| 2 | Gizli değişkenlik | OK (rapor katmanı salt okuma; RNG yok) |
| 3 | Seed alanları | OK, not ile (aşağıda N4) |
| 4 | E1-v3 | OK (değişiklik yok) |
| 5 | Analiz | OK (dondurulmuş hat; 6 kontrast, Holm 5 ikincil üzerinde, TB "approximate sensitivity" etiketli) |
| 6 | İddialar | ISSUE (B1, B2 — ana veriden önce düzeltilmeli; demo metninde ihlal yok denecek kadar dar) |
| 7 | Bütünlük/izlenebilirlik | OK, eksik raporlama notlarıyla (M1) |
| 8 | Tekrar üretilebilirlik | ISSUE (R1 PDF determinizmi, R2 yeni modüllere test yok) |

## 1. İddia düzeyleri (§8 / PREREG §6)
- OK: Her kontrastın sınıf metni `CLAIM` sözlüğünden mekanik seçiliyor (`agentvar/reports/results_doc.py:13-17`); üç metin
  PROTOCOL §8 tablosuyla birebir uyumlu; "inconclusive" için "etki yok da katkı kesinleşti de denemez" açıkça yazılı.
  "İlk ayrışma başarısızlığa neden oldu" iddiası yok (`results_doc.py:120`, örnek dosyalarında "nedensellik iddiası yok").
  "First in literature" / "mevcut çalışmalar yalnız tek çağrıya bakar" ifadesi yok.
- **B1 (ana veriden önce düzeltilmeli):** §7 keşifsel yorum cümlesi **sabit kodlanmış**: "yük sayısal olarak hesaplamayı
  değiştiriyor, bu görevlerde modelin seçimini değiştirmiyor" (`results_doc.py:126-127`). Veriden bağımsız basılıyor; ana
  veride S1≠S0 metinleri çıkarsa yanlış olur. Ayrıca "değiştirmiyor" bir "etki yok" kalıbıdır (CLAUDE.md kural 8). Öneri:
  sayılara göre koşullu metin ve "X/Y eşte farklılık **gözlenmedi**" + üst sınır (örn. Clopper–Pearson) biçimi.
- **B2 (ana veriden önce düzeltilmeli):** `claims.S_restricted=true` olduğunda yalnız §1'e bir ek basılıyor
  (`results_doc.py:89`), ama §3/§4'te θ ve S kontrastları için `CLAIM[class]` yine "bilgilendirici etki"/"hassas sınır"
  diyebilir (`results_doc.py:100`). Frozen hat sınıfı değiştirmiyor (`report_tables.py:165`), PREREG §8 ise bu durumda
  S hakkında informative/precise-bound iddiasını yasaklıyor. Rapor katmanı θ, S_D0E0, SxD_E0, theta_distance satırlarında
  iddia metnini bastırmalı.
- Keşifsel bölüm başlıkta ve sonda "keşifsel (ön kayıtsız)" diye etiketli, ayrı bölümde (`results_doc.py:123-127`); OK.
- Örnek 1 başlığı "yalnız ortam perturbasyonu" (`examples.py:24`): D0·S0 altında tekrarlar yalnız env seed'inde farklı
  olduğundan randomize E1'in toplam etkisi olarak savunulabilir; iki koşuda da `faults 0` olduğu için ayrışma liste sırasından
  geliyor — bileşik yorum korunuyor. OK.

## 2. DEMO statüsü
- OK: Özet banner (`docs/RESULTS_SUMMARY_DEMO.md:1`), başlık "DEMO", §8 sonu uyarısı, dört örnek dosyasının ilk satırı,
  şekil banner'ı (`figures.py:37-38`), `results/demo6/README.md`, `configs/demo6.yaml:3`, `docs/DECISIONS.md:46`.
- OK: Alan `calib` (`numbers.json: meta.domain/seed_domain = calib`), `main`/`pilot` ile karışmıyor. `paper/` henüz yok,
  demo dosyasına referans bulunmadı.
- **N1 (öneri):** `results/demo6/macros.tex` ve `tables/*.tex` DEMO işareti taşımıyor ve makro adları ana çıktıyla aynı
  olacak; yanlış dizin `\input` edilirse demo sayıları makaleye sızar. Frozen dosyalar değiştirilemeyeceği için `make paper`/
  `check-numbers` aşamasında `meta.domain == main` ve `meta.data == runs/main` doğrulaması eklenmeli.
- **N4:** `calib` alanı kalibrasyon içindir; demo için kullanılması kural 4'ün lafzına tam uymuyor ama DECISIONS'ta kayıtlı ve
  ana/pilot veriyi kirletmiyor. Demo verisi hiçbir kalibrasyon kararına girmemeli.

## 3. İzlenebilirlik (yerinde kontrol)
`numbers.json` ile birebir: `theta.ci_high 0.78608 → 0.786`, `s_discordance k=0/N=6`; `contrast.E_D0S0.point 0.333`;
`divergence.D0S0E1.median_gap_pre_grammar 5.400 → 5.40`, `share_diff_path_both_success 0.444 → 0.44`;
`sensitivity.theta.B ±0.9993`. `s_identity.json`: 24/24, 122/122, `median_max_abs 0.03362 → 0.0336`, `max_abs 0.4452`. Hepsi OK.
Özet yeniden üretimde bayt-bayt aynı (aşağıda).
- **M1 (ana veriden önce):** PREREG'in "raporlanır" dediği bazı sayılar özette yok (numbers.json'da var):
  gerçekleşen yük paylarları/ortalama aktif slot θ'nın yanında (PREREG §8; özet yalnız boolean, `results_doc.py:89`),
  `theta.point_allpairs` (§6.2.1), hücre başına eksik birim / düşen çift sayıları (§9), hiç/hep başaran görev sayısı (§9),
  ilk farklı token konumu ve beş eylem–sonuç kategorisinin tamamı (§11; tabloda yalnız 2'si). Ayrıca S-uyuşmazlık sınır
  değeri (`s_discordance.bound`) açıkça yazılmalı. "%95" sabit yazılı (`results_doc.py:99,103`); `meta.level`'dan alınmalı.

## 4. Keşifsel analiz ve şekiller
- **B3 (ana veriden önce düzeltilmeli):** `s_identity.py:35-39` adımları `(task,D,S,E,rep)` anahtarıyla topluyor,
  `attempt`/`run_id` ayrımı yok. Ana blokta bir infra_error yeniden koşusu olursa başarısız denemenin adımları son denemeninkilerle
  karışır → yanlış "aynı değil" ve yanlış logprob kayması. Adımları `run_id` ile seçin (examples.py zaten öyle yapıyor).
- `_lp_diff` (`s_identity.py:22-29`) yalnız aynı sıradaki aynı token adaylarını karşılaştırıyor; sıra değişirse farkı kaçırır →
  "maks |Δ|" alt sınırdır. Etikette "eşleşen sıra adayları üzerinde" denmeli. "Grammar öncesi" etiketi doğru ve mevcut.
- `identical_outcomes` hesaplanıyor ama özette raporlanmıyor; eklenmeli.
- "Loaded" tanımı bu katmanda kullanılmıyor; yük kabulü frozen hattan (§6.2.9 tanımı) geliyor. OK.
- `fig_cells` aralık göstermiyor (betimsel; OK) fakat `n.get(...) or 0.0` (`figures.py:77`) eksik hücreyi sessizce 0 çizer →
  NaN/işaret ile çizilmeli.
- `fig_contrasts`: δ bandı, nokta + raporlanan aralık, sınıf etiketi, eksen sabit; θ_distance aynı δ ile (PREREG §6.2.6). OK.
- Bölüm 6 sütun adı "medyan logprob farkı (grammar öncesi)" belirsiz; "ilk farklı tokende top-1 − top-2 logprob aralığı"
  olarak adlandırılmalı (PREREG §11).

## 5. Tekrar üretilebilirlik
- Rapor katmanını scratch dizinine yeniden koştum: `s_identity.json`, özet `.md`, dört örnek, üç PNG **bayt-bayt aynı**;
  üç **PDF farklı** (matplotlib `CreationDate` meta verisi). **R1:** `savefig(..., metadata={"CreationDate": None})` (pdf) ekleyin.
- **R2:** Yeni dört modülün hiçbirine test yok (`tests/` içinde referans yok); CLAUDE.md §5 "her yeni modül testle gelir".
  En azından B1–B3 için küçük sentetik testler (S_restricted metni, attempt karışması, sabit metin yok) eklenmeli.
- `make test`: 792 passed. Frozen `numbers.json` hash eşitliği çağıran tarafça doğrulandı (tekrarlanmadı).

## 6. Ana veriden önce zorunlu değişiklikler
B1, B2, B3, M1, R1, R2 ve N1 (makale tarafında alan kontrolü). Hiçbiri demo üzerindeki mevcut metni geçersiz kılmıyor
(demo θ sınıfı zaten "inconclusive", S_restricted=false, infra_error 0), ama ana veriye olduğu gibi uygulanırsa B1/B2/B3
yanlış iddia üretebilir. Bu nedenle Faz 8 (ana analiz raporu) öncesi kapı koşuludur.

VERDICT: OK
