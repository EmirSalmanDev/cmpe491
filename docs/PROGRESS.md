# PROGRESS.md — Canlı durum (Claude günceller; yeni oturum buradan devam eder)

**Şu anki faz:** Faz 1 — DEVAM EDİYOR (branch `phase/1-core`)
**Sıradaki prompt:** `PLAN.md Faz 1'i yürüt.`
**Açık engeller:** yok
**Kullanıcıdan beklenen:** (isteğe bağlı) Durai vd. 2026 PDF'ini tarayıcıdan indirip `docs/source/`'a koymak (otomatik erişim 403).

## Faz durumu
| Faz | Durum | Etiket | Not |
|---|---|---|---|
| 0 Bootstrap | DONE | env-v1 | Qwen3-4B Q8_0, llama.cpp b12413 |
| 1 Çekirdek | IN PROGRESS | core-v1 | |
| 2 Serving + kalibrasyon | TODO | serving-v1 | |
| 3 Görevler | TODO | tasks-v1 | |
| 4 Pilot | TODO | tasks-v2? | |
| 5 Dondurma 🧑 | TODO | protocol-v3, analysis-v1 | |
| 6 Ana deney ⏳ | TODO | data-main-v1 | |
| 7 Analiz | TODO | results-v1 | |
| 8 Tanı + C2 (ops.) | TODO | — | |
| 9 Makale + v1.0 | TODO | v1.0 | |

## Aktif faz ayrıntısı
## Phase 1 — IN PROGRESS (started 2026-11-16)
- [ ] env çekirdeği (tools/clock/faults/oracle/registry) + 2 örnek görev + testler — env-task-author alt ajanı.
- [x] `agentvar/seeds.py` H(domain,stream,*parts) + testler (7).
- [x] `agentvar/serving/client.py` (gizli retry yok, InfraError, context_exceeded) + testler (4).
- [x] `agentvar/tracelog/{schema,writer}.py` + config_hash + testler (4).
- [x] `agentvar/agent/loop.py` + `prompts/system.txt` + testler (10, sahte istemci/ortam).
- [x] `agentvar/runner/{context,episode,sanity}.py`, `configs/sanity.yaml`, `make sanity`; `agentvar/reports/samples.py`.
- [ ] make sanity (sunucu) → birebir aynı mı.
- [ ] docs/samples/ 5 episod.
- [ ] Kapı + merge + tag core-v1.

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
