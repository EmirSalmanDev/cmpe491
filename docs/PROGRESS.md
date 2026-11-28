# PROGRESS.md — Canlı durum (Claude günceller; yeni oturum buradan devam eder)

**Şu anki faz:** Faz 9 IN PROGRESS (dal `phase/9-paper`); Faz 8 atlandı (kullanıcı kararı, 2026-11-28)
**Sıradaki:** 🧑 Faz 9 insan kapısı — kullanıcı + danışman `paper/build/main.pdf`'i okur; lisans seçilir; ardından tag `v1.0` + GitHub release.
**Açık engeller:** yok
**Kullanıcıdan beklenen:** makaleyi okumak; lisans seçmek; Method'daki iki cümleyi teyit etmek (danışman onayı; "author reviewed and edited all text"). (İsteğe bağlı) Durai vd. 2026 PDF'i, okul LaTeX şablonu.

## Faz durumu
| Faz | Durum | Etiket | Not |
|---|---|---|---|
| 0 Bootstrap | DONE | env-v1 | Qwen3-4B Q8_0, llama.cpp b12413 |
| 1 Çekirdek | DONE | core-v1 | sanity birebir aynı |
| 2 Serving + kalibrasyon | DONE | serving-v1 | S1 kapalı döngü, reviewer OK |
| 3 Görevler | DONE | tasks-v1 | 24+4 görev, audit PASS |
| 4 Pilot | DONE | tasks-v2 | öneri r=6/A, δ=0.10 |
| 5 Dondurma 🧑 | DONE (danışman onayı 2026-11-17) | protocol-v3, analysis-v1 | |
| 6 Ana deney ⏳ | DONE (2026-11-26, tag data-main-v1) | data-main-v1 | MacBook Pro M5, 1152/1152, INTEGRITY OK |
| 7 Analiz | DONE (2026-11-26, tag results-v1) | results-v1 | θ precise bound; reviewer OK |
| 8 Tanı + C2 (ops.) | SKIPPED | — | kullanıcı yeni koşu yapamıyor (2026-11-28) |
| 9 Makale + v1.0 | IN PROGRESS | v1.0 | |

## Aktif faz ayrıntısı
## Phase 9 — IN PROGRESS (started 2026-11-28)
- [x] Rapor katmanı açık maddeleri (phase7 review M3, m1, m2, m3, m5, m6): `s_identity` E/görev kırılımı + kümelenme notu, örnek 5 (c03 yük altında sonuç değişimi), RESULTS_SUMMARY H2 hükmü, bileşik perturbasyon, tüm-çift sütunu, logprob notu, sıfır-olay cümlesi.
- [x] `agentvar/reports/paper_macros.py` → `results/paper/{macros_extra.tex,numbers_extra.json,table_contrasts.tex}` (p<0.0001, aralık kaynağı; m6). m4: makale dondurulmuş θ_distance notunu alıntılamaz.
- [x] `scripts/unpack_block.py` (gz → jsonl, MANIFEST sha doğrulama), `scripts/check_numbers.py` + `number_whitelist.yaml`, Makefile `unpack/paper-macros/check-numbers/paper/reproduce` (m7); `check` artık check-numbers içerir. Derleyici: tectonic (brew).
- [x] `paper/` (main.tex + 8 bölüm, 22 sayfa), `refs.bib` 22 kayıt (lit-scout, 2026-11-28 yeniden doğrulandı; Durai yok)
- [x] README (EN), CITATION.cff, `docs/JURY_BRIEF.md` (`agentvar/reports/jury_brief.py` ile üretilir)
- [x] `make check` → 805 passed + check-numbers OK; `make reproduce` → "reproduce: OK (results identical to committed; paper built)" (~6 sn, deney koşmaz)
- [x] Son denetim `docs/reviews/phase9_final_review.md`: temiz klonda reproduce OK, **VERDICT: OK**; M1–M2, m1–m10 düzeltildi
- [ ] 🧑 Kullanıcı + danışman okuması → sonra tag `v1.0` + GitHub release
## Phase 5 — GATE 🧑 (2026-11-17; tags protocol-v3, analysis-v1)
- [x] `agentvar/analysis/confirmatory/`: load, metrics, contrasts, intervals, classify, divergence, load_evidence, report_tables, run (`make analysis DATA=... OUT=...`); sentetik bilinen-sonuç testleri + pilot uçtan uca (`results/pilot_analysis/`).
- [x] `docs/PREREGISTRATION.md` (EN), PROTOCOL `[PILOT]` alanları dolduruldu (r=6, A, δ=0.10), `configs/main.yaml` (+ beklenen flags hash).
- [x] methodology-reviewer: ilk VERDICT BLOCK (H1 etkisiz yükte dejenere aralık; M1–M4) → düzeltildi (S-uyuşmazlık sınırı, git-SHA kod özdeşliği, simülasyon sınırları, nokta tahmini, yük kabul bayrakları) → **VERDICT: OK** (`docs/reviews/prereg_review.md`).
- [x] `make check` → 792 passed. FROZEN işareti, etiketler, push.
- [x] 🧑 Danışman onayı alındı (2026-11-17).

## Phase 4 — DONE (2026-11-17, tag tasks-v2)
- [x] `runner/matrix.py` (blok=tekrar, `H(domain,"order",r)` sırası, resume, HEARTBEAT, progress.json, infra_error ≤3 deneme), `runner/integrity.py` (`make check-integrity`), `make run CONFIG=...`.
- [x] ⏳ pilot 96/96, difficulty 96/96, loadcheck 16/16, difficulty2 40/40 — hepsinde INTEGRITY OK (seed, köken, temiz git, yük kuralı).
- [x] Kapalı döngü yük kuralı zor ana görevlerde (loadcheck) de sağlandı: yüklü %100, ikinci yarı %100.
- [x] Pilot: 3/4 pilot görev tabanda (model hataları) → V bilgisi zayıf; pilot_inv_except E0'da başarılı, E1'de başarısız.
- [x] Zorluk: ilk %69, 15/24 uçta → 10 görev ayarlandı (talimat/başlangıç durumu) → ayar sonrası %59, 10/24 uçta değil; ikinci tur yapılmadı (DECISIONS). env-auditor yeniden denetim PASS.
- [x] Süre: S0 ~21 s, S1 ~34 s etkin; ana deney r=4 ≈5.8 sa, r=6 ≈8.8 sa, r=8 ≈11.7 sa.
- [x] stats-analyst: `analysis/confirmatory/{metrics,intervals}.py`, `analysis/sim/calibrate.py` (+ `--rs`), pilot türevli panel simülasyonu → `results/pilot/sim_intervals*.{json,md}`.
- [x] `docs/PILOT.md` (otomatik, `make pilot-report`): öneri r=6, A birincil, C + görev bootstrap duyarlılık, δ=0.10; güç uyarısı.
- Kapı: `make check` → 756 passed.
- **Faz 5'e açık sorular (danışmana):** (1) r=6 mı r=8 mi; (2) 6 taban + 8 tavan görevle panel kabul mü yoksa ek ayar mı; (3) δ=0.10 gerekçesi; (4) düşük güç → "sonuçsuz" olasılığı önceden yazılmalı.

## Phase 3 — DONE (2026-11-17, tag tasks-v1)
- [x] Katalog `docs/TASKS.md` (24 ana + 4 pilot) → katalog denetimi (`docs/reviews/tasks_catalog_audit.md`: 3 kritik, 9 orta) → revize (oracle = geçici olmayan denemeler ≤10; i03/i06/c05/c06/pilotlar değişti).
- [x] 3 paralel env-task-author: `tasks/{files,inventory,calendar,pilot}/` + `tests/test_tasks_{files,inventory,calendar}.py`; `tests/test_task_catalog.py` (sayılar 8/8/8, katalog-oracle eşleşmesi, İngilizce talimat, deterministik durum). Paylaşılan E0 testi kasıtlı alan hatalarına izin verecek şekilde düzeltildi.
- [x] Bağımsız denetim (`docs/reviews/tasks_audit.md`): 2 orta (i06 gizli sabit + bütçe; pilot_mixed_summary sıralama belirsizliği) + düşükler → düzeltildi.
- [x] Model dumanı D0·S0·E0 ×1 (calib, `runs/calib/tasks_smoke*`): 28 görevde 18 success / 9 fail_verifier / 1 fail_budget (i06; düzeltme sonrası success); 175 çağrıda 0 parse hatası, hepsi eos, maks istem 2011 token. Başarı oranı burada karar değil.
- [x] Döngü düzeltmesi: 12 deneme dolduktan sonra `finish` hakkı (i06 doğru son durumda fail_budget alıyordu).
- [x] Denetçi yeniden kontrol: `AUDIT: PASS` (docs/reviews/tasks_audit.md). Kapı: `make check` → 706 passed.
- Faz 4 notları: bazı zor görevlerin en kısa yolu kısa (c06: 3) → zorluk kalibrasyonunda bak; c08 ve pilot_mixed_summary model hataları gerçek.

## Phase 2 — DONE (2026-11-17, tag serving-v1)
- [x] `configs/bg_prompts.jsonl` 240 istem (`scripts/gen_bg_prompts.py`, sha `18150396…`).
- [x] `serving/load.py` (3 istemci; **protokol modu kapalı döngü**, Poisson yalnız kalibrasyon kaydı), `serving/telemetry.py` (/slots 100 ms, S0+S1 eşit), `runner/episode.py` S1 (EpisodeRunner), log schema v2.
- [x] `make calib` + `make calib-report` → `results/calib/summary.json`, `docs/CALIBRATION.md` (otomatik), `docs/figs/calib_*.png`.
  - (c) ×10 tekrar 4/4 tek metin; boşta logprob kayması 0/81. (d) n_probs 0/5 aynı. (b) önceki istek geçmişi etkisiz. (a) parallel 1 vs 4 boşta aynı.
  - (e) Kapalı döngü kabul kuralı (önceden commit'lendi) **KABUL**: yüklü çağrı %100 (ikinci yarı %100), E1−E0 aktif slot farkı −0.01, süre ≤1.09× S0, bg hata 0.
  - Mekanizma (keşifsel): S1 logprob'ları tüm odak çağrılarda kaydırıyor (kapalı döngü 57/57, medyan maks|Δ|≈0.04), D0 metin 30/30 episodda aynı.
- [x] methodology-reviewer: VERDICT OK (M1/M2 + L1–L9 kapandı; yeniden kontrol OK) → `docs/reviews/phase2_review.md`. N1 (episod düzeyi temiz ağaç) ve N4 (istek tavanı bayrağı) de kapatıldı.
- Kapı kanıtı: `make check` → 228 passed; `make calib-report` → `wrote docs/CALIBRATION.md`; CALIBRATION (e2) "Sonuç (KABUL)".
- **Sonraki fazlara notlar:**
  - Faz 4 pilot: kapalı döngü kabul kuralını ana görevlerle (uzun/zor, ikinci yarı) yeniden uygula; `matrix.py` config domain'i ile runner domain'ini eşleştir (N1).
  - Süre karşılaştırmaları yalnız aynı blok içinde yapılmalı (N2: ayrı koşular arası boşta prefill hızı değişken).
  - Faz 5: RQ3 "ilk iki aday logprob marjı" grammar öncesi dağılım → ya grammar-geçerli tokenlarla sınırla ya "pre-grammar margin" diye etiketle (N3).
  - Erken sinyal: kolay görevlerde greedy argmax yük altında hiç değişmedi; S etkisi küçük/sıfır çıkabilir (bu da §8'e göre raporlanır). Rate/ayar ayrışma üzerinden **ayarlanmaz**.

## Phase 1 — DONE (2026-11-16, tag core-v1)
- [x] env çekirdeği (env-task-author): 14 araç (`tools.py`, saf, para=sent, hata kodları), `clock.py` (deneme başına +1), `faults.py` E1-v3 (`EpisodeEnv`), `oracle.py`, görev kaydı; 2 örnek görev (`ex_files_easy` 3 çağrı, `ex_inv_medium` 4 çağrı, policy oracle).
- [x] `agentvar/seeds.py` H(domain,stream,*parts); `serving/client.py` (gizli retry yok); `tracelog/{schema,writer}.py` (schema_version 1, fsync); `agent/loop.py` + `prompts/system.txt`; `runner/{context,episode,sanity}.py`; `reports/samples.py`.
- [x] Testler: `make check` → lint temiz, **221 passed** (oracle E0/E1 tüm sıralamalar × 0/1/2 hata yerleşimi, bozuk çözümler reddedilir, fault durum değiştirmez).
- [x] `make sanity` (D0·S0·E0, 2 görev × rep 0/1/2, domain calib) → `SANITY IDENTICAL` (`runs/sanity/run01/report.json`): completion metinleri, istem hash'leri, eylem dizileri birebir aynı; 6/6 success.
- [x] Örnek koşu (`configs/samples.yaml`: D0S0E1, D1S0E0, D1S0E1 × 2 görev) → 7 episod `docs/samples/`. `ex_inv_medium` E1'de 2/2 fail_verifier (model geçici hatadan sonra yanlış siparişe bakıp erken finish) — ortam doğru çalıştı.
- Faz 2 için notlar:
  - `n_probs` + json_schema: dönen top_logprobs **grammar öncesi** dağılım gibi görünüyor (adaylarda ``` gibi grammar dışı tokenlar). Faz 2 kalibrasyonunda `post_sampling_probs` ve n_probs açık/kapalı etkisi birlikte bakılmalı; RQ3 logprob farkı yorumunda önemli.
  - Episod süresi S0'da ~7–11 sn (4–6 LLM çağrısı, ~950 istem tokeni).
  - S1 (`runner/episode.py`) henüz NotImplemented; Faz 2'de load.py + telemetry.py ile eklenecek.

## Phase 0 — DONE (2026-11-16, tag env-v1)
- [x] Repo hijyeni: `.gitignore`, CLAUDE.md/.claude zorla eklendi (global gitignore `**/CLAUDE.md`); docs/source'ta 3 PDF var.
- [x] Donanım envanteri → ENVIRONMENT.md (M5, 4P+6E, 24 GB, macOS 27.0.1, MacBook Air fansız).
- [x] uv + Py3.12 + pyproject; `make setup` + `make check` yeşil (6 test).
- [x] llama.cpp `dd099a6` (b12413) submodule, Metal derlendi; `--help` → docs/llama-server-help.txt.
- [x] 3 aday indirildi (SHA'lar HF ile eşleşti), probe: Qwen 9/10·10/10, Phi 9/10·10/10, Llama 8/10 + gerçek tarih enjeksiyonu → **Qwen3-4B-Instruct-2507 Q8_0** seçildi.
- [x] `scripts/serve.sh` + `make server` çalışıyor (flags_hash `956a2dc5…`, iki başlatmada aynı).
- [x] Duman testi 12/12 PASS (3 modelde de) → ENVIRONMENT.md §6. Slot erase 501 (`--slot-save-path` ister) → kullanılmıyor.
- [x] Render `/apply-template`; kısıt `json_schema` (tool enum + args object) → DECISIONS.
- [x] `agentvar/` iskeleti, Makefile, tests, pre-commit, push.
- [x] lit-scout → docs/LITERATURE.md (14 kaynak: 7 tam metin, 6 özet, 1 erişilemedi — Durai vd. 403; elle indirilmeli).
- [x] Kapı kanıtı:
  - `make setup && make test` → `6 passed`; `make lint` temiz.
  - `make server` → `llama-server up on :8080 ... flags_hash 956a2dc5…`; `scripts/smoke_server.py` → `ALL PASS: True`.
  - ENVIRONMENT.md: llama.cpp `dd099a6`, model SHA `260b5b5b…`, tam bayrak listesi.
- Faz 1 için notlar: `agentvar/serving/params.py` (sabit istek gövdesi) ve `raw.py` hazır; client.py bunların üstüne kurulmalı.
  Slot erase yok (501). Qwen kısıtsızken ara sıra bozuk JSON üretiyor → json_schema kısıtı kullanılıyor.
  MacBook Air fansız: uzun koşularda termal kısma takip edilmeli (Faz 2).

## Phase 7 — DEMO ile hazırlandı (2026-11-17; ana veri gelince yeniden koşulacak)
- [x] Dondurulmuş analiz `make analysis DATA=runs/demo6 OUT=results/demo6`; yeniden koşuda `numbers.json` hash'i aynı (deterministik).
- [x] Rapor katmanı (dondurulmamış): `analysis/exploratory/s_identity.py`, `reports/{figures,examples,results_doc}.py`, `make results-report DATA= OUT= SUMMARY= [DEMO=]`; testler `tests/test_reports_phase7.py`.
- [x] `docs/RESULTS_SUMMARY_DEMO.md`, `results/demo6/{figs,examples,exploratory}/` — hepsi DEMO etiketli.
- [x] methodology-reviewer `docs/reviews/phase7_review.md`: VERDICT OK; B1 (keşifsel cümle veriden + üst sınır), B2 (S kısıtı tüm S kontrastlarını bastırır), B3 (adımlar denemeye göre), R2 (testler), PDF determinizmi, eksik raporlama kalemleri düzeltildi.
- [ ] Ana veri gelince: `make analysis` (DATA=runs/main OUT=results) → `make results-report DATA=runs/main OUT=results SUMMARY=docs/RESULTS_SUMMARY.md` → reviewer → tag results-v1.
- Faz 9 notu (inceleme N1): `results/demo6/macros.tex` DEMO işareti taşımıyor → makale/check-numbers yalnız `meta.domain == main` olan `results/` kullanmalı.

## Phase 6 — HANDOFF (2026-11-17)
- [x] Ön kontrol (M5): etiket, temiz ağaç, model SHA, llama.cpp commit, flags hash, sanity IDENTICAL.
- [x] M5'te başlatıldı 20:28, kullanıcı ısınma nedeniyle 20:36'da durdurdu (19/1152). Kısmi blok → `runs/main_aborted_m5_20261117/` (ABORTED.md; analize girmez).
- [x] `docs/HANDOFF_PHASE6.md` (yeni makinede ajan talimatı), `scripts/archive_block.py` (gzip + MANIFEST).
- [x] **Geçici demo (kullanıcı kararı):** M5'te `configs/demo6.yaml` (f01, f02, c04 × 8 hücre × r=4, alan calib) 20:47–21:24 (37 dk), 96/96, INTEGRITY OK, termal uyarı yok. Dondurulmuş analiz uçtan uca: `results/demo6/` (README: bulgu değildir). Gözlem: aynı seed'lerle S1 = S0, D0 ve D1'de 48/48 metin ve eylem birebir.
- [ ] Ön kayıtlı ana deney (1152, alan main): uygun bir Apple Silicon Mac'te `docs/HANDOFF_PHASE6.md` ile. Windows'ta yalnız `docs/DEMO_WINDOWS.md` (göstermelik).

## Uzun koşular
(blok, PID, başlama, ilerleme, son heartbeat)
- main: 2026-11-25 başlıyor, makine MacBook Pro (Apple M5, Mac17,2, 16 GB); koşu sırasında bu dosya güncellenmez (git dondurma penceresi)
- main: TAMAM. Başlatma 2026-11-25 21:52:53 (`start_main.sh`, git `5d014dc`), ilk episod 21:53:29, son episod 2026-11-26 04:06:31 (`runs/main/runner.out`, `progress.json`); toplam ≈6 sa 14 dk. Tek başlatma, yeniden başlatma/kesinti yok.
- Faz 6 kanıt (`runs/main/INTEGRITY.md`): **Sonuç: OK**; beklenen 1152, tamamlanan 1152, eksik 0, yinelenen 0; infra_error satırı 0, infra_error_final 0; seed uyuşmazlığı 0; köken sabitleri tek değerli True, kirli git False; yük kuralı {s1_loaded_ge_0.8: True, s1_second_half_ge_0.8: True, s1_E_mean_diff_le_0.25: True, s0_no_concurrency: True}; arka plan takvimi tükenen episod 0.
- Ara kontrol (192 episod, 22:56): seed uyuşmazlığı 0, kirli git False, yük kuralı hepsi True. Gece boyunca `pmset -g therm` uyarısı yok; §2(b) kararlarından hiçbiri gerekmedi.
- Arşiv: `make archive BLOCK=main` → `runs/main/episodes.jsonl.gz` (13087008 bayt, sha256 `4b9df0b0…`), `bg.jsonl.gz`; `runs/MANIFEST.json`; release asset gerekmedi (> 90 MB parça yok).
- Faz 7 kanıt: `make analysis DATA=runs/main OUT=results` → `numbers.json` sha256 `cb36e1739d845d34cc7358ccab30f7f682fd704ae8bab115714dface42dbabfc`; depo dışı yeniden koşu aynı hash (determinizm OK). `make results-report` → `docs/RESULTS_SUMMARY.md`; `make check` 798 passed, 1 skipped.
- methodology-reviewer (`docs/reviews/phase7_main_review.md`): VERDICT OK; M1 (θ tek göreve yoğunlaşması açıklaması) ve M2 (donanım sapması) rapor katmanında (`agentvar/reports/results_doc.py`) düzeltildi, yeniden kontrol VERDICT OK. M3, m1–m7 makale fazına açık.
