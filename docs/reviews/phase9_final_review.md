# Faz 9 son denetim — makale + v1.0 paketi (dal `phase/9-paper`, HEAD `7b4ab20`)

İnceleyen: methodology-reviewer (taze bağlam; işi yapan ajan değil). Tarih: 2026-11-28. Yalnız bu dosya yazıldı.
İncelenen: `paper/sections/*.tex`, `paper/main.tex`, `paper/preamble_macros.tex`, `paper/refs.bib`, `paper/related_notes.md`,
`results/macros.tex`, `results/paper/*`, `results/exploratory/s_identity.json`, `results/examples/example5_*`,
`scripts/check_numbers.py`, `scripts/number_whitelist.yaml`, `docs/JURY_BRIEF.md`, `README.md`, `CITATION.cff`,
`docs/LITERATURE.md`, `docs/PROTOCOL.md` §7–§8, `docs/PREREGISTRATION.md`, `docs/DECISIONS.md`, `docs/reviews/phase7_main_review.md`,
ve temiz klonda üretilen `paper/build/main.pdf` (`pdftotext -layout`).

## 0. Yaptığım doğrulamalar
- **Temiz klon:** `git clone . <scratch>/clone && git checkout phase/9-paper` → `make setup` (exit 0) → `make reproduce` (exit 0):
  `unpack` (runs/main/{episodes,bg}.jsonl SHA OK) → dondurulmuş analiz (θ=−0.0139, A-CI [−0.0736, 0.0459], precise bound) →
  rapor katmanı → `paper-macros` → `jury_brief` → `git diff --exit-code` boş → `make paper` (tectonic) → `paper/build/main.pdf` (182 KiB).
  Sonrasında `git status --porcelain` **boş** (izlenen ya da izlenmeyen değişiklik yok). Eksik izlenmeyen dosya yok
  (iptal bloğunun `progress.json`'ı izleniyor; `--aborted` yolu klonda çalışıyor).
- Aynı klonda `make check` → exit 0: ruff OK, `804 passed, 1 skipped`, `check-numbers: OK`.
- PDF: tanımsız referans/atıf yok (`??` yok, log'da undefined uyarısı yok); yalnız underfull hbox uyarıları.
- `git diff protocol-v3 HEAD` ve `git diff analysis-v1 HEAD` — `docs/PROTOCOL.md docs/PREREGISTRATION.md agentvar/analysis/confirmatory/ configs/main.yaml`: **boş**.
- Bölümlerde kalan tüm sayısal literal'leri `check_numbers.clean_line` ile döktüm (≈90 satır) ve tek tek bağlamıyla okudum.
- Rakamla yazılmamış sayılar ("ten tasks", "4 performance and 6 efficiency", "at least one thousand replicates") kaynağa izlendi:
  `docs/PILOT.md:42` (10 görev), `docs/ENVIRONMENT.md:98-102` (Mac17,2, 10 çekirdek 4+6, 16 GB), `results/pilot/sim_intervals.md:3` (n_sim=1000).
- Keşifsel cümleler `results/exploratory/s_identity.json` ile karşılaştırıldı: D0 değişen çiftler (c03 r2/r3/r4 S0 başarılı→S1 başarısız; c06 r1 yalnız metin),
  D1 yön sayıları (1 başarı→başarısız, 2 başarısız→başarı) metinle doğru eşleşiyor. `results.tex:224` örnek betimi
  `results/examples/example5_load_outcome_change_D0E1.md` ile uyuşuyor (ek `find_free_slot`, 09:45 yerine 14:00).

## 1. Kontrol listesi
| # | Madde | Durum |
|---|---|---|
| 1 | Faktör yalıtımı (S0/S1 yalnız yükte farklı) | OK — `method.tex:79-87` aynı bayrak/hash, n_probs her hücrede; S0 kontrol payı makrodan (`\loadAcceptSZeroShareAnyGtOne`=0.000) |
| 2 | Gizli değişkenlik | OK — duvar saatine bağlı S1 zamanlaması açıkça yazılmış (`method.tex:110-112`, `discussion.tex:56-58`); cache_prompt=false ve sunucu önbellekleri kapalı |
| 3 | Seed alanları / CRN / pilot verisi | OK — yalnız `main` (`\metaSeedDomain`); kalibrasyon/pilot yalnız tasarım kararı (`method.tex:146-147`, `appendix.tex:57-58`) |
| 4 | E1-v3 | OK — ≤2 hata, durum değişmeden önce, oracle her sıralama/yerleşimde ≤10 deneme (`method.tex:42-45,116-121`); bileşik perturbasyon olarak yorumlanıyor (`results.tex:143-147`, `discussion.tex:68-69`) |
| 5 | Analiz ön kayda uygun | OK — θ, yöntem A, 6'lı aile, Holm (5 ikincil), TB "approximate sensitivity" etiketli, sabit panel çerçevesi; sınıflar `numbers.json` ile birebir |
| 6 | İddialar | ISSUE (M1, M2, m1, m2) — "no effect"/"first"/"novel"/"proves" yok; ilk ayrışma için nedensellik iddiası yok (`method.tex:195-196`, `results.tex:178-179,226`); keşifsel kısımlar etiketli; sapmalar (donanım, iptal blok, Faz 8 koşulmadı) yazılı. Kalan sorunlar ifade düzeyinde |
| 7 | Bütünlük / izlenebilirlik | OK — her sonuç sayısı makro; `results/macros.tex` = `write_macros(numbers.json)` (check-numbers); iptal edilen 19 episod sayısıyla raporlanmış. Küçük not m8, m3 |
| 8 | Yeniden üretilebilirlik | OK — temiz klonda `make reproduce` ve `make check` yeşil, diff boş. README lisans eksik (m7) |

## 2. Makro / sayı denetimi (madde 2)
- `paper/sections/*.tex`'teki tüm üretilmiş-önekli makrolar `results/macros.tex` veya `results/paper/macros_extra.tex`'te tanımlı (check-numbers 2. kontrol + LaTeX derlemesi hatasız).
- `paper/preamble_macros.tex` yalnız notasyon içeriyor (sayı yok); `main.tex`'te sonuç sayısı yok.
- Beyaz liste (`scripts/number_whitelist.yaml`): tüm girişler gerçekten tasarım sabiti ya da tanımlayıcı. Küçük tamsayıların (0,1,2,3,4,5,8,12,24)
  her geçişini bağlamıyla okudum: hepsi faktör düzeyi, bütçe, formül katsayısı, çift indeksi `(0,1),(2,3),(4,5)`, `--parallel 4`, `top 5` n_probs,
  `HTTP 5xx`, `SHA-256`, `Qwen3-4B`, `$V=0$`/`$p=1$` (tasarım gereği / kural tanımı) gibi kullanımlar. **Bir sonucun beyaz listeli literal ile
  sızdırıldığı bir yer bulmadım.** Sonuç olarak aynı değeri taşıyan büyüklükler (ör. `\panelNInformative`=12, `\exploDZeroNTextChanged`=4,
  `\provHolmNSecondary`=5, `\concThetaNTasks`=24) metinde her zaman makroyla yazılmış.
- Uyarı (yapısal, MINOR değil bilgi): beyaz liste değer bazlı olduğu için ileride "3 outcome changes" gibi bir el yazımı check-numbers'tan geçer.
  Şu an böyle bir kullanım yok.

## 3. Phase 7 bulgularının makalede karşılanması
| Bulgu | Durum | Yer |
|---|---|---|
| M1 (θ kırılgan) | KARŞILANDI | abstract.tex:10-11; introduction.tex:45-48; results.tex:70-98 (tek görev, df=2, S-uyuşmazlık ±0.170, B inconclusive, bıçak sırtı, simülasyon sınırı); discussion.tex:65-67; conclusion.tex:5-7. "All-pairs" ifade düzeltmesi de yapılmış (results.tex:73). Ancak bkz. M2 |
| M2 (donanım, iptal blok) | KARŞILANDI | method.tex:282-296; results.tex:12-15; discussion.tex:50-52 |
| M3 (yönlü yük etkisi, E kırılımı, kümelenme notu, c03 örneği) | KARŞILANDI | results.tex:208-245; discussion.tex:12-31 |
| m1 (bileşik E, deterministik taban) | KARŞILANDI | results.tex:143-147 |
| m2 (H2 hükmü, D↔E çıkarımı yok) | KARŞILANDI | results.tex:153-156 |
| m3 (all-pairs vs ayrık çift) | KARŞILANDI | results.tex:102-106; table_contrasts "All-pairs" sütunu |
| m4 ("S1 runs reproduce S0 runs" notu alıntılanmamalı) | KARŞILANDI | results.tex:165-169 doğru ifade; not tablolara girmiyor |
| m5 (E1'de logprob farkı yakın-eşitlik değil) | KARŞILANDI | results.tex:195-198 |
| m6 (p<0.0001; sıfır olay ≠ etki yok) | KARŞILANDI | table_contrasts.tex E satırı; results.tex:134-137 |
| m7 (reproduce/check-numbers, results izleniyor) | KARŞILANDI | Makefile `reproduce`, `check-numbers`; temiz klonda doğrulandı |

## 4. Bulgular

### BLOCKER
Yok.

### M1 — MAJOR: Related Work, raporlanmayan bir ölçütü "raporluyoruz" diyor
- `paper/sections/related.tex:42-43`: "τ-bench … introduced the pass$^k$ consistency metric **that we report as a supporting measure**".
  pass^k makalede, tablolarda, `results/numbers.json`, `details.json` veya `paper/numbers_extra.json`'da hiçbir yerde yok
  (grep boş). `docs/PROTOCOL.md:107` pass^k'yı (ayrıca tok/s ve hata türlerini) destekleyici ölçüt olarak listeliyor; ön kayıt listelemiyor.
- Düzeltme: ya cümleden "that we report as a supporting measure" kaldırılsın ve `method.tex` §3.10'a "PROTOCOL §7'deki destekleyici pass^k,
  tok/s ve hata türü dağılımı raporlanmadı" notu eklensin; ya da pass^k `agentvar/reports/paper_macros.py` üzerinden keşifsel/betimsel makro
  olarak üretilip Tablo 1'e eklensin. İlk seçenek daha az iş.

### M2 — MAJOR: θ için en güçlü cümle kırılganlık çerçevesinin önüne geçiyor
- `paper/sections/results.tex:64-67`: kalın yazı + "**we can rule out**, for this model, machine and task panel, interactions larger than δ
  in either direction". Hemen ardından gelen paragraf (70-98) bu sınırın tek göreve dayandığını, ön kayıtla birlikte zorunlu raporlanan
  S-uyuşmazlık sınırının (±0.170) ve B'nin δ'dan geniş olduğunu söylüyor. "Rule out" kategorik bir dışlama iddiası; PROTOCOL §8'in izin verdiği
  "yalnız test edilen sistem için pratik önemsizlik sınırı"nın ötesine geçiyor ve phase7 M1'in "kırılgan hassas sınır" talebiyle çelişiyor.
- Düzeltme: "the preregistered method-A interval excludes interactions larger than δ in either direction for this model, machine and task panel;
  as discussed below, this bound is fragile." Kalın vurgu kaldırılabilir ya da "fragile" kelimesi kalın cümleye alınabilir.
  Sınıf değişmez (doğru olarak precise bound kalır).

### m1 — MINOR: "point the other way" fazla genel
- `paper/sections/introduction.tex:46-48`: "we report the conservative bounds and sensitivity analyses that point the other way".
  C ve TB precise bound veriyor (aynı yönde); yalnız B ve S-uyuşmazlık sınırı inconclusive. Düzeltme: "…the conservative bounds (method B and the
  S-discordance bound) that point the other way, while the bootstrap sensitivity analyses agree with the primary result".

### m2 — MINOR: yalnız özeti okunan Iannillo vd. için özetin ötesine geçen iki ifade
- `paper/sections/related.tex:55`: "fault-heavy conditions sharply degrade task completion"; `paper/related_notes.md:122` ve
  `docs/LITERATURE.md:390` özeti "**permanent**-heavy faults" olarak veriyor. Düzeltme: "permanent-heavy fault conditions".
- `paper/sections/introduction.tex:15-16`: "real tool environments return transient errors **and lists in varying order** … [iannillo]".
  Notlarda liste sırası yok. Düzeltme: atıfı "transient errors" yanına taşı; liste sırası iddiasını atıfsız gerekçe olarak bırak.

### m3 — MINOR: iptal edilen bloğun "kept" ifadesi
- `paper/sections/method.tex:295-296`: "They are kept, unanalysed, in a separate run directory". `runs/main_aborted_m5_20261117/ABORTED.md:6`
  "Raw JSONL is not in git"; depoda yalnız `progress.json`, `schedule.json` vb. var. Düzeltme: "…their progress and schedule records are in the
  repository; the raw logs are kept by the author outside the repository (SHA-256 recorded in `docs/DECISIONS.md`)".

### m4 — MINOR: çapraz referans
- `paper/sections/results.tex:15`: `Section~\ref{sec:method}` → `Section~\ref{sec:deviations}`.

### m5 — MINOR: `docs/LITERATURE.md` iç tutarsızlık (refs.bib'i etkilemiyor)
- `docs/LITERATURE.md:23` durum sayımı "abstract only | 6" diyor; Iannillo (`:390`) ve Bjarnason (`:36`) de abstract only → 8.
- `docs/LITERATURE.md:392` T6 satırı Bjarnason için hâlâ "abs sayfası açılmadı → not accessed; atıf öncesi doğrulanmalı" diyor; `:36` bunu
  güncellemiş. Satır `abstract only (2026-11-28)` olarak düzeltilmeli. Atıf (`related.tex:39-41`) özet içinde kalıyor; içerik sorunu yok.

### m6 — MINOR: `refs.bib`'de okunmamış ve atıf yapılmayan giriş
- `paper/refs.bib:265` `qwen3technicalreport` hiçbir `\cite`'ta yok (PDF'e girmiyor). `paper/related_notes.md:202-207` bunu "model kartının istediği
  atıf" olarak gerekçelendiriyor ama atıf yapılmıyor. Düzeltme: ya `method.tex:74`'te model kartının yanına `\citep{…,qwen3technicalreport}` ekle
  (yalnız künye, içerik iddiası yok), ya da girişi kaldır.

### m7 — MINOR: README / CITATION
- `README.md:64-65`: lisans seçilmemiş; PLAN Faz 9 README'de lisans istiyor ve `v1.0` release öncesi yazar kararı gerekli. `CITATION.cff`'a
  `license` ve `date-released` tag ile birlikte eklenmeli.
- `README.md:35`: "macOS or Linux" — `make reproduce` yalnız macOS'ta doğrulandı (bu denetim). "tested on macOS" eklenmeli ya da Linux'ta denenmeli.
- `README.md:60`: "the author reviewed and edited **all of it**" (kod dahil) makaledeki "all text" (`method.tex:324-325`) ifadesinden güçlü;
  ikisi aynı ve yazarın onayladığı ifadeye indirilmeli.

### m8 — MINOR: makrosuz olgusal iddia
- `paper/sections/results.tex:222-223`: "and all occurred in task \task{\concThetaTasksNonzero{}}". Görev kimliği θ makrosundan geliyor; "üç sonuç
  değişikliğinin hepsi bu görevde" olgusu doğru (`results/exploratory/s_identity.json` → `D0.changed_pairs`) ama hiçbir makroyla bağlı değil;
  veri değişse metin sessizce yanlış kalır. Düzeltme: `paper_macros.py`'ye `exploDZeroOutcomeChangedTasks` ekleyip onu kullan.

### m9 — MINOR: yöntem seçimi kuralının betimi
- `paper/sections/method.tex:225-226`: "it was the only candidate whose coverage was at least 0.93 in every scenario without being trivially wide".
  `results/pilot/sim_intervals.md:120,129-130`: r=6'da A ve B ikisi de uygun; kural "uygunlar içinde |θ|=0.10'da en yüksek P(informative)". Düzeltme:
  "among the candidates with coverage ≥0.93 in every scenario (A and the conservative B), it had the highest probability of an informative result at |θ|=δ".

### m10 — MINOR: AI-assistance bölümü — yazarın onaylaması gereken / eksik cümleler (madde 6)
Belgelerle desteklenen: Claude'un kod, görev, protokol, ön kayıt ve metin yazımı (CLAUDE.md §1); ayrı reviewer örnekleri (`docs/reviews/`).
Yazarın teyit etmesi gerekenler:
- `method.tex:202-203` "The thesis advisor approved the preregistration before the main block started" — tek kaynak `docs/DECISIONS.md:43`
  ("kullanıcı bildirimi: Danışman onayladı"). Yazar tarih/biçimi teyit etmeli.
- `method.tex:324` "A teammate ran the main block on the MacBook Pro following a written hand-off procedure" — `BASLA.md:40` ve
  `docs/HANDOFF_PHASE6.md` ana bloğun takım arkadaşının makinesinde **bir Claude Code oturumu tarafından** yürütüldüğünü gösteriyor. Açıklama eksik:
  "…the main block was set up and run by a Claude Code session on the teammate's machine, supervised by the teammate" eklenmeli; ayrıca
  Claude'un kalibrasyon/pilot koşularını da yürüttüğü yazılmalı.
- `method.tex:324-325` "The author reviewed and edited all text and is responsible for its content" — yazar beyanı; doğruysa kalabilir.

### Not (bulgu değil)
- `docs/JURY_BRIEF.md` makaleyle tutarlı: θ, sınıf, kırılganlık (23/24 sıfır, c03, ±0.170), E/S/D sınıfları, keşifsel 2035/2035, 4/288 ve 3/288
  (hepsi E1), sınırlılıklar, donanım sapması ve iptal edilen 19 episod, Faz 8 koşulmadı. Tümü `numbers.json`/`numbers_extra.json`'dan üretiliyor ve
  `make reproduce` diff'inde. M2 düzeltmesi makaleye yapılırsa jüri özetinde karşılık gelen "±0.1 içinde" cümlesi zaten "kırılgan" ile birlikte; değişiklik gerekmez.
- `v1.0` etiketi henüz yok (beklenen; insan kapısı sonrası).
- Abstract E etkisini ayrık-çift tahmini 0.278 ile veriyor (hücre farkı 0.228); Results'ta açıklanıyor, kabul edilebilir.

## 5. Hüküm
Ana kontrastı veya bir iddiayı geçersiz kılan sorun yok: temiz klonda `make reproduce` diff'siz geçiyor ve PDF üretiliyor, `make check` yeşil,
dondurulmuş dosyalar `protocol-v3`/`analysis-v1`'den beri değişmemiş, her sonuç sayısı üretilmiş makrodan geliyor, sınıflar ve Holm kararları
ön kayda uygun, θ kırılgan bir hassas sınır olarak sunuluyor, sapmalar ve keşifsel etiketler mevcut. M1 (pass^k cümlesi) ve M2 ("rule out")
`v1.0` etiketinden önce düzeltilmeli; ikisi de tek cümlelik metin düzeltmesi. m10'daki cümleler yazar tarafından teyit edilmeli.

VERDICT: OK

## Düzeltmeler (orkestratör, 2026-11-28)
- M1: related.tex — pass^k "raporluyoruz" yan cümlesi kaldırıldı.
- M2: results.tex — kalın cümle "preregistered method-A interval … lies within ±δ; this bound is fragile" olarak daraltıldı.
- m1 intro ifadesi (B + S-uyuşmazlık desteklemiyor, bootstrap'lar destekliyor); m2 Iannillo "permanent-heavy", girişte liste sırası atfı kaldırıldı;
  m3 iptal bloğu ham log git dışında; m4 `\ref{sec:deviations}`; m5 LITERATURE sayımları; m6 qwen3technicalreport model kaynağı olarak atıflandı;
  m7 README (macOS doğrulandı, "the text"); m8 `\exploDZeroOutcomeChangedTasks`; m9 yöntem seçim kuralı doğru anlatıldı;
  m10 Claude Code oturumlarının koşuları başlatıp izlediği eklendi.
- Açık (kullanıcıya): lisans seçimi; danışman onayı ve "author reviewed and edited all text" cümlelerinin teyidi.
