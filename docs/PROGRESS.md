# PROGRESS.md — Canlı durum (Claude günceller; yeni oturum buradan devam eder)

**Şu anki faz:** Faz 1 DONE → sıradaki Faz 2
**Sıradaki prompt:** `PLAN.md Faz 2'yi yürüt.`
**Açık engeller:** yok
**Kullanıcıdan beklenen:** (isteğe bağlı) Durai vd. 2026 PDF'ini tarayıcıdan indirip `docs/source/`'a koymak (otomatik erişim 403).

## Faz durumu
| Faz | Durum | Etiket | Not |
|---|---|---|---|
| 0 Bootstrap | DONE | env-v1 | Qwen3-4B Q8_0, llama.cpp b12413 |
| 1 Çekirdek | DONE | core-v1 | sanity birebir aynı |
| 2 Serving + kalibrasyon | TODO | serving-v1 | |
| 3 Görevler | TODO | tasks-v1 | |
| 4 Pilot | TODO | tasks-v2? | |
| 5 Dondurma 🧑 | TODO | protocol-v3, analysis-v1 | |
| 6 Ana deney ⏳ | TODO | data-main-v1 | |
| 7 Analiz | TODO | results-v1 | |
| 8 Tanı + C2 (ops.) | TODO | — | |
| 9 Makale + v1.0 | TODO | v1.0 | |

## Aktif faz ayrıntısı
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

## Uzun koşular
(blok, PID, başlama, ilerleme, son heartbeat)
