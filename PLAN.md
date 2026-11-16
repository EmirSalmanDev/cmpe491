# PLAN.md — Faz planı (context/harness odaklı)

## Nasıl kullanılır
- Her faz **tek prompt** ile, uzun ve otonom yürütülür. Kullanıcının yazacağı prompt her fazın sonunda `▶ Prompt` satırındadır.
  Genel prompt da yeterlidir: **`PLAN.md'deki sıradaki fazı yürüt.`**
- Claude, fazı `phase-execution` skill'ine göre yürütür; iş listesini TaskCreate ile açar, alt ajanlara dağıtır, **çıkış kapısı** sağlanmadan fazı bitmiş saymaz.
- 🧑 = insan kapısı (Claude burada durur ve kullanıcıdan net bir şey ister). ⏳ = uzun makine koşusu (saatler; Mac prizde, kapak açık).
- Faz durumu `docs/PROGRESS.md`'de tutulur. Bu dosyadaki kutucuklar **plan**dır; ilerleme PROGRESS'e yazılır.
- Model: Opus 5.5, medium effort. Alt ajanlar `model: inherit`.

## Zaman çizelgesi (yumuşak hedefler)
| Faz | İçerik | Hedef bitiş |
|---|---|---|
| 0 | Bootstrap, llama.cpp, model, iskelet | 20 Kas 2026 |
| 1 | Ortam çekirdeği, ajan döngüsü, logger, sağlama | 27 Kas |
| 2 | Serving yükü + kalibrasyon paketi | 4 Ara |
| 3 | 24+4 görev, doğrulayıcı/oracle testleri | 13 Ara |
| 4 | Pilot, zorluk kalibrasyonu, aralık yöntemi simülasyonu | 22 Ara |
| 5 | Analiz kodu + ön kayıt + **dondurma** 🧑 | 3 Oca 2027 |
| 6 | Ana deney ⏳ | 17 Oca (finaller tampon) |
| 7 | Doğrulayıcı analiz + sonuç sınıflandırması | 31 Oca |
| 8 | (Opsiyonel) Tanı + C2 keşifsel | 14 Şub |
| 9 | Makale (LaTeX, EN) + paket v1.0 + son denetim | 7 Mar |

---

## Faz 0 — Bootstrap ve ortam
**Hedef:** Repo, Python ortamı, sabit commit'te llama.cpp (Metal), seçili model, `agentvar` iskeleti, sunucu duman testi.
**Skill/ajan:** `phase-execution`, `llama-server-ops`; literatür için `lit-scout` (arka planda).

- [ ] Repo hijyeni: `git check-ignore -v CLAUDE.md`; `git add -f CLAUDE.md .claude/`; `.gitignore` (models/, .venv/, third_party/*/build, runs/**/*.jsonl büyükleri, paper/build); `docs/source/` içinde üç PDF var mı kontrol et (yoksa kullanıcıya not).
- [ ] Donanım envanteri → `docs/ENVIRONMENT.md`: `sysctl hw.memsize hw.ncpu machdep.cpu.brand_string`, `system_profiler SPHardwareDataType`, macOS sürümü, performans çekirdeği sayısı (`sysctl hw.perflevel0.physicalcpu`).
- [ ] `uv` + Python 3.12, `pyproject.toml` (deps: httpx, pydantic, pyyaml, numpy, scipy, pandas, matplotlib, rapidfuzz veya kendi Levenshtein, pytest, ruff, pre-commit). `make setup`.
- [ ] llama.cpp: `third_party/llama.cpp` altına klonla, **revizyonun referans commit'i `dd099a6bf30c50627f6ae18915fbb687539a704d`** dene; derlenmezse/eksikse en yakın stabil sürümü seç ve gerekçeyi DECISIONS'a yaz. `cmake -B build -DGGML_METAL=ON && cmake --build build -j`. `llama-server --version` ve `--help` çıktısını `docs/ENVIRONMENT.md`'ye ekle; bayrak adlarını oradan doğrula.
- [ ] Model seçimi (3–4B instruct, araç/JSON yeteneği iyi, düşünme modu kapatılabilir). Aday sırası: Qwen3-4B-Instruct-2507 (non-thinking), Llama-3.2-3B-Instruct, Phi-4-mini-instruct. Kuantizasyon: RAM ≥16 GB ise Q8_0, değilse Q4_K_M. Hugging Face'ten indir (`hf download` / `huggingface-cli`), `shasum -a 256` → ENVIRONMENT.md. 3 aday için 10 sabit JSON-eylem istemiyle hızlı ayrıştırma başarısı ölç; en iyiyi seç, DECISIONS'a yaz.
- [ ] `scripts/serve.sh` + `make server`: PROTOCOL §2 sabitleri (`--parallel 4 -t <perf cores> -c <4×8192> -ngl 99 --metrics --slots --port 8080`), PID/health check.
- [ ] Duman testi `scripts/smoke_server.py`: aynı istem ×3 greedy → aynı metin; `seed` parametresi D1'de çalışıyor (aynı seed aynı çıktı, farklı seed farklı); `cache_prompt=false` kabul ediliyor; `n_probs` top-k logprob döndürüyor; grammar/json_schema kısıtı çalışıyor; `/slots` ve `/apply-template` uç noktaları cevap veriyor. Sonuçları ENVIRONMENT.md'ye yaz.
- [ ] İstem render yolu kararı (`/apply-template` vs yerel jinja) ve JSON kısıt kararı → DECISIONS.
- [ ] `agentvar/` iskeleti + `Makefile` + `tests/` + pre-commit (ruff). GitHub remote'a push.
- [ ] (Arka plan) `lit-scout`: PROTOCOL §11'deki kaynakların erişilebilir tam metinlerini bul, her biri için 3 satırlık not → `docs/LITERATURE.md` (erişilemeyen: "erişilemedi").

**Çıkış kapısı:** `make setup && make test` yeşil; `make server` + `python scripts/smoke_server.py` yeşil; ENVIRONMENT.md'de commit, model SHA, bayraklar; tag `env-v1`.
▶ Prompt: `PLAN.md Faz 0'ı yürüt.`

---

## Faz 1 — Ortam çekirdeği, ajan döngüsü, logger, sağlama testi
**Hedef:** Uçtan uca tek episod; JSONL log; D0·S0·E0 sağlaması.
**Skill/ajan:** `task-authoring`, `env-task-author`, `llama-server-ops`.

- [ ] `agentvar/env/`: saf durum makinesi; alanlar `files` (list_dir, read_file, write_file, move_file, delete_file), `inventory` (list_orders, get_order, get_stock, update_order, refund), `calendar` (list_events, create_event, find_free_slot, delete_event). Sanal saat (`clock.py`), gerçek zaman yok. Araç şemaları sabit sırada (`tools.py`).
- [ ] `agentvar/env/faults.py`: **E1-v3** sarmalayıcı (PROTOCOL §2) — eligible deneme, durum değişiminden önce p=0.10, episod başına ≤2 hata, liste sırası permütasyonu (kimlik koruyarak). Seed stream `env`.
- [ ] `agentvar/seeds.py`: `H(domain, stream, task, rep, call)`; domain/stream doğrulaması; birim testleri (kararlılık, alan ayrıklığı).
- [ ] `agentvar/agent/loop.py`: PROTOCOL §3 (12 araç denemesi, ≤2 parse retry/adım, LLM çağrı bütçesi, 256 token, finish). `agentvar/agent/prompts/system.txt` sabit. `agentvar/serving/client.py`: tek HTTP istemci, `cache_prompt=false`, `n_probs` sabit, seed per-call, timeouts loglanır, **gizli retry yok** (retry yalnız `infra_error` politikası ile ve loglanarak).
- [ ] `agentvar/tracelog/`: `schema.py` (pydantic, PROTOCOL §6), `writer.py` (append-only JSONL, fsync, episod özeti), `config_hash`.
- [ ] 2 örnek görev (1 kolay, 1 orta) tam 5 parçayla (`task-authoring` şablonu).
- [ ] Testler: araç birim testleri; fault sarmalayıcı (≤2 hata, durum değişmez, permütasyon kimlik korur); oracle E0/E1 tüm sıralamalar; doğrulayıcı bozuk çözümleri reddeder.
- [ ] `make sanity`: D0·S0·E0, 2 görev × 3 koşu (`calib` domain) → eylem dizileri ve completion metinleri birebir aynı mı. Değilse `llama-server-ops` skill'indeki teşhis listesini uygula; kaynağı bulmadan faza devam etme.
- [ ] 5 episodun JSONL'ını `docs/samples/` altına insan-okur özet olarak çıkar (kullanıcı haftalık okuyacak).

**Çıkış kapısı:** `make test` yeşil; `make sanity` birebir aynı (veya bulunan kaynak belgelenmiş ve kullanıcıya bildirilmiş); tag `core-v1`.
▶ Prompt: `PLAN.md Faz 1'i yürüt.`

---

## Faz 2 — Serving yükü ve kalibrasyon paketi
**Hedef:** S1 yükünün gerçekten uygulandığını ve ölçüm sisteminin davranışını kanıtlamak.
**Skill/ajan:** `llama-server-ops`, `experiment-ops`, `experiment-runner`.

- [ ] `configs/bg_prompts.jsonl`: ≥200 sabit arka plan istemi (değişken uzunluk, ör. 50–1500 token; özetleme/yazma; ajan görevleriyle ilgisiz). Üretici betik + SHA.
- [ ] `agentvar/serving/load.py`: 3 arka plan istemcisi, nominal Poisson takvimi (`bg` seed stream), önceden üretilir ve dosyaya yazılır; gerçekleşen geliş/bekleme/token loglanır (`bg.jsonl`). Odak episod öncesi/sonrası kuyruk boşaltma.
- [ ] `agentvar/serving/telemetry.py`: odak LLM çağrısı boyunca `/slots` örnekleme (ör. 100 ms) → `active_slots_samples`; `/metrics` anlık görüntüleri.
- [ ] `agentvar/runner/episode.py`: tek (task, cell, rep, domain) episodunu S0/S1 düzeyinde çalıştırır.
- [ ] `make calib` ⏳ (domain `calib`): PROTOCOL §5 (a)–(e). Her biri için tablo; özellikle: S1'de odak çağrıların yüzde kaçında aktif slot ≥2; n_probs açık/kapalı eşleştirmesinde metin farkı oranı; `--parallel 1` vs `4` boşta fark; 10+ sabit-seed tekrar.
- [ ] Arka plan oranını seç: hedef "odak çağrıların ≥%80'inde ≥2 aktif slot" ve odak episod süresi makul (ör. ≤2× S0). Seçim → DECISIONS.
- [ ] `docs/CALIBRATION.md` (Türkçe) + figürler `docs/figs/calib_*.png`. "Üç aynı çıktı determinizm kanıtı değildir" notu.
- [ ] `methodology-reviewer` incelemesi: yük ile ayar farkı karışıyor mu? Gizli kaynak var mı?

**Çıkış kapısı:** CALIBRATION.md tamam; S1 yükü kanıtlı; reviewer "OK" (veya düzeltildi); tag `serving-v1`.
▶ Prompt: `PLAN.md Faz 2'yi yürüt.`

---

## Faz 3 — Görev seti (24 ana + 4 pilot)
**Hedef:** Farklı kurgulu, doğrulanmış, oracle'ı E1-v3 bütçesine sığan görevler.
**Skill/ajan:** `task-authoring`; `env-task-author` (paralel 3 örnek: files / inventory / calendar), ardından bağımsız `env-auditor`.

- [ ] Görev kataloğu `docs/TASKS.md`: 28 görev için bir satırlık kurgu, alan, zorluk, beklenen oracle uzunluğu, dallanma/hata kurtarma türü. Önce katalog, sonra kod (auditor kataloğu farklılık için onaylar).
- [ ] `agentvar/env/tasks/<domain>/<task_id>.py` × 28; pilot görevleri `tasks/pilot/` altında, ana kümeden ayrık.
- [ ] Her görev: oracle ≤10 başarılı çağrı; `broken_solutions` ≥3 (eksik, yinelenen, zararlı yan etki); doğrulayıcı yasak yan etkileri kontrol eder.
- [ ] `tests/test_tasks.py` (parametrik): oracle E0 %100; E1-v3'te tüm sıralamalar × tüm hata yerleşimleri %100 ve ≤12 deneme; her bozuk çözüm reddedilir; talimat İngilizce ve görev kimliği/sabit sıralar deterministik.
- [ ] `env-auditor` raporu `docs/reviews/tasks_audit.md`: şablon tekrarı, doğrulayıcı açıkları (oracle dışı geçerli çözümleri yanlışlıkla reddediyor mu? alternatif doğru yolları kabul ediyor mu?), anlam değiştiren perturbasyon. Bulgular düzeltilir.
- [ ] Modelle duman: her görevi D0·S0·E0 1 kez (`calib` domain) koştur — ayrıştırma ve uçtan uca akış çalışıyor mu (başarı oranı burada karar değil).

**Çıkış kapısı:** `make test` yeşil (28×tüm kombinasyonlar); audit bulguları kapandı; tag `tasks-v1`.
▶ Prompt: `PLAN.md Faz 3'ü yürüt.`

---

## Faz 4 — Pilot, zorluk kalibrasyonu, aralık yöntemi simülasyonu
**Hedef:** Ana deneyden önce ölçüm sistemini, gerçek yükü, başarı aralığını, süreyi ve belirsizlik riskini görünür kılmak.
**Skill/ajan:** `experiment-ops`, `experiment-runner`, `stats-recipes`, `stats-analyst`.

- [ ] `agentvar/runner/matrix.py`: blok yapısı (PROTOCOL §5), randomize sıra, **resume** (tamamlanan `(domain,task,cell,rep)` atlanır), `caffeinate`, heartbeat dosyası `runs/<block>/HEARTBEAT`, ilerleme `runs/<block>/progress.json`.
- [ ] ⏳ Pilot: 4 pilot görev × 8 hücre × 3 tekrar (domain `pilot`, 96 episod).
- [ ] ⏳ Zorluk kalibrasyonu: 24 ana görev × {D0S0E0, D1S0E1} × 2 tekrar (domain `pilot`, analize girmez). Görev bazlı başarı tablosu. Hepsi-başarılı/hepsi-başarısız görevleri **talimat/başlangıç durumu düzeyinde** ayarla (doğrulayıcıyı gevşetme); ayarlanan görevleri yeniden test et. Hedef: genel başarı ~%30–80, görevlerin çoğu tavan/tabanda değil. Değişiklik günlüğü → DECISIONS.
- [ ] Süre ölçümü: episod başına ortalama/p95 süre, S0 vs S1; ana deney süresi tahmini (r=4 ve r=6).
- [ ] `stats-analyst`: aralık yöntemleri A/B/C için bilinen-p sentetik senaryolar (pilot p dağılımından; theta = 0, ±0.05, ±0.10, ±0.20; seyrek olay senaryoları), ≥1000 sim → kapsama, genişlik, "hassas sınır" ve "bilgilendirici etki" sınıflandırma olasılıkları; r=4 vs r=6. → `docs/PILOT.md`.
- [ ] Öneri: birincil aralık yöntemi, r, delta gerekçesi, arka plan oranı teyidi. (Karar Faz 5'te dondurulur.)

**Çıkış kapısı:** PILOT.md tamam (başarı tablosu, yük kanıtı, süre, simülasyon); görev ayarları sonrası `make test` yeşil; tag `tasks-v2` (değiştiyse).
▶ Prompt: `PLAN.md Faz 4'ü yürüt.` (Makine birkaç saat koşacak; Mac prizde ve uyumayacak şekilde bırak.)

---

## Faz 5 — Doğrulayıcı analiz kodu, ön kayıt, DONDURMA 🧑
**Hedef:** Ana deneyden önce analiz planı ve kodunun kilitlenmesi.
**Skill/ajan:** `stats-recipes`, `stats-analyst`, `methodology-reviewer`.

- [ ] `agentvar/analysis/confirmatory/`: `load.py` (JSONL → episod tablosu, bütünlük kontrolleri), `metrics.py` (V, uzaklık, başarı, pass^k, maliyet), `contrasts.py` (≤6 kontrast), `intervals.py` (seçilen birincil yöntem + duyarlılık yöntemleri), `classify.py` (§8 sınıflandırma), `divergence.py` (betimsel ilk ayrışma, logprob farkı, eylem–sonuç kategorileri), `report_tables.py` (LaTeX tablo + `results/macros.tex` + `results/numbers.json`).
- [ ] Analiz kodu pilot verisi **ve** sahte/sentetik ana veri ile uçtan uca çalışır (`make analysis DATA=pilot`); bilinen-sonuçlu sentetik veri testleri.
- [ ] `docs/PREREGISTRATION.md` (İngilizce): RQ'ler, hipotezler, birincil sonuç, theta, kontrast ailesi, düzeltme, birincil aralık yöntemi, r, delta + gerekçe, sınıflandırma kuralları, dışlama/infra_error politikası, durma kuralı (tekrar artırma yok), keşifsel analiz politikası.
- [ ] PROTOCOL.md'deki `[PILOT]` alanlarını doldur.
- [ ] `methodology-reviewer` tam denetimi → `docs/reviews/prereg_review.md`; bulgular kapanır.
- [ ] `.claude/hooks/guard_frozen.py`'nin etkinleşmesi için `FROZEN` marker dosyası oluştur; tag `protocol-v3`, `analysis-v1`; push.
- [ ] 🧑 **İnsan kapısı:** Kullanıcıya PREREGISTRATION.md özetini (Türkçe, 10 satır) ver ve **danışman onayını** iste. Onay gelene kadar Faz 6 başlamaz. (Danışman değişiklik isterse: marker kaldırılır, değişiklik yapılır, `protocol-v3.1` etiketi, DECISIONS'a gerekçe.)

**Çıkış kapısı:** Etiketler basıldı; reviewer OK; kullanıcı "onaylandı" dedi.
▶ Prompt: `PLAN.md Faz 5'i yürüt.` → onaydan sonra: `Danışman onayladı, Faz 6'ya geç.`

---

## Faz 6 — Ana deney ⏳
**Hedef:** 24 × 8 × r episod, eksiksiz ve bütünlüğü kanıtlı.
**Skill/ajan:** `experiment-ops`, `experiment-runner`.

- [ ] Ön kontrol: `git describe` == `protocol-v3`; sunucu bayrak hash'i, model SHA, llama.cpp commit ENVIRONMENT.md ile aynı; `make sanity` yeşil; disk alanı; Mac güç ayarı.
- [ ] Blok 1 (r=1) koş, süreyi ölç, bütünlük kontrolü (`make check-integrity BLOCK=main`: her (task,cell,rep) tam bir episod özeti; outcome dağılımı; S1 yük kanıtı; seed eşlemesi CRN'ye uygun).
- [ ] Kalan bloklar ⏳. `experiment-runner` her 20–30 dk'da heartbeat/progress kontrol eder; çökme → resume; `infra_error` politikası.
- [ ] Oturum biterse: PROGRESS.md'ye kalan blok/episod yaz. Kullanıcı `devam` dediğinde resume.
- [ ] Bitince: ham log'ları gzip'le, `runs/MANIFEST.json` (dosya, SHA, satır sayısı); 90 MB üstü parçalar GitHub Release asset (`gh release create data-main-v1`).
- [ ] (Bütçe izin verirse, ops.) Sabit-seed tanı bloğu: 6 görev × 2 yük × 6 tekrar, D1/E0, domain `diag`.

**Çıkış kapısı:** Bütünlük kontrolü %100; MANIFEST; tag `data-main-v1`.
▶ Prompt: `PLAN.md Faz 6'yı yürüt.` (Gerekirse sonraki günlerde: `devam`.)

---

## Faz 7 — Doğrulayıcı analiz ve sonuç sınıflandırması
**Skill/ajan:** `stats-recipes`, `stats-analyst`, `methodology-reviewer`.

- [ ] `make analysis` (dondurulmuş kod, değişiklik yok) → `results/` (tablolar, `numbers.json`, `macros.tex`, figürler).
- [ ] Theta + aralık + **§8 sınıflandırması**; duyarlılık analizleri (görev bootstrap'ı "approximate sensitivity" etiketiyle).
- [ ] Betimsel RQ3: ilk ayrışma dağılımları, logprob farkı, eylem–sonuç kategorileri; 4–6 nitel örnek episod (`results/examples/`).
- [ ] Keşifsel analizler yalnız `analysis/exploratory/` altında, `results/exploratory/` çıktısı, raporda etiketli.
- [ ] `docs/RESULTS_SUMMARY.md` (Türkçe): H1–H3, H_main sonucu, sınıflandırma, sınırlılıklar. Kullanıcıya özet.
- [ ] `methodology-reviewer`: iddia düzeyleri sınıflandırmayla uyumlu mu? Nedensellik dili doğru mu?

**Çıkış kapısı:** `make analysis` temiz klon üzerinde tek komutla aynı `numbers.json`'u üretir (hash eşit); reviewer OK; tag `results-v1`.
▶ Prompt: `PLAN.md Faz 7'yi yürüt.`

---

## Faz 8 — (Opsiyonel) Tanı ve C2 keşifsel
**Koşul:** Faz 7 bitti ve takvimde ≥2 hafta var. Kullanıcı açıkça başlatır. Ana iddiaya **bağlanmaz**.
- [ ] Sabit-seed tanı analizi (Faz 6'da toplandıysa): ilk ayrışmaya kadar eşleşen geçmiş üzerinden mekanizma yorumu.
- [ ] C2: domain `c2`, ayrı havuz; açık hedef (sonlu havuz ortalaması mı, gelecek koşu ortalaması mı — seç ve yaz); eşit bütçeli Uniform / P1 (iki aşamalı Neyman, Laplace) / P2 (P1 + yörünge sinyali, eşik τ ayrı veriyle); bilinen-p kalibrasyonu; P1 yeni yöntem olarak sunulmaz (Shen vd. öncülü).
- [ ] Çıktı `docs/C2_EXPLORATORY.md`, makalede appendix.
▶ Prompt: `PLAN.md Faz 8'i yürüt.`

---

## Faz 9 — Makale (LaTeX, İngilizce), paket v1.0, son denetim
**Skill/ajan:** `paper-provenance`, `paper-writer`, `lit-scout`, `methodology-reviewer`.

- [ ] `paper/` iskeleti (`main.tex`, `sections/`, `refs.bib`, `generated/` ← `results/macros.tex` ve tablolar). Okul şablonu gelirse sınıf dosyası değiştirilir. `make paper` (latexmk).
- [ ] Bölümler: Abstract; Introduction; Related Work (PROTOCOL §11; "tek çağrı/toplam varyans" genellemesi yok); Method (ortam, ajan döngüsü, faktörler, sabitler, CRN, E1-v3, kalibrasyon, ön kayıt, **AI assistance**); Results (Tablo 1: 8 hücre × ölçütler; Tablo 2: kontrastlar + sınıflandırma; Şekil: kaynak başına etki, ilk ayrışma dağılımı); Discussion & Limitations (küçük kuantize model, 24 görev, r, tek makine/Metal, batch-invariant yok, gecikme düzeyi yok, Model B/dış benchmark/karşıolgusal yok, sabit panel çıkarımı); Conclusion; Appendix (görev kataloğu, kalibrasyon, C2 varsa).
- [ ] `make check-numbers`: makale metninde makro dışı sayısal sonuç literal'i yok (yıl, bölüm no, sabit protokol parametreleri beyaz listede).
- [ ] `refs.bib`: yalnız `docs/LITERATURE.md`'de "okundu/doğrulandı" işaretli kaynaklar.
- [ ] README (EN): proje, kurulum, `make reproduce` (log'lardan tüm tablolar), donanım notu, lisans. CITATION.cff. tag `v1.0`, GitHub release.
- [ ] Son denetim (ayrı, işi görmemiş ajan — `methodology-reviewer` taze bağlamla): temiz klonda `make reproduce` → makaledeki her makro `numbers.json` ile eşleşiyor; iddia ↔ sınıflandırma uyumu; Türkçe 1 sayfalık "jüriye özet" `docs/JURY_BRIEF.md`.
- [ ] 🧑 Kullanıcı makaleyi okur; danışman okuması.

**Çıkış kapısı:** `make paper` PDF üretir; `make check` yeşil; son denetim OK; tag `v1.0`.
▶ Prompt: `PLAN.md Faz 9'u yürüt.`

---

## Riskler ve B planları (Claude bunları kendisi uygular, DECISIONS'a yazar)
| Risk | Tepki |
|---|---|
| Sağlama testi geçmiyor | `llama-server-ops` teşhis listesi (cache_prompt, slot erase, thread, n_probs, grammar, Metal kernel yolu); kaynak bulunana kadar ana deney yok; bulunan kaynak ayrı bulgu |
| Model JSON yazamıyor | Grammar kısıtı → istemi sadeleştir + 1–2 örnek → bir sonraki aday model (Faz 0 listesi) → 7B Q4 |
| Başarı tavan/tabanda | Faz 4'te talimat/başlangıç durumu ayarı; doğrulayıcı gevşetilmez |
| S1 yükü uygulanamıyor | Arka plan oranı/uzunluğu artır; `--parallel` sabit kalır; yine olmazsa kullanıcıya dur ve bildir |
| Süre uzuyor | r=4'te kal; tanı bloğunu ve C2'yi kes; hücre azaltma yok |
| Sonuç "sonuçsuz" | Dürüstçe raporla; uzatma ancak **önceden** yazılmış bütçe kuralıyla, yeni domain ve yeni ön kayıtla |
| Yeni yayın C1'i karşılıyor | `lit-scout` aylık tarama; farkı daralt (S×E, Metal/kuantize yerel sistem, doğrulanmış sonuç bağlantısı) |
| Claude hatalı kod/sayı | Testler, bütünlük kontrolü, check-numbers, bağımsız reviewer |
