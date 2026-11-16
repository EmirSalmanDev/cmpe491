# PROGRESS.md — Canlı durum (Claude günceller; yeni oturum buradan devam eder)

**Şu anki faz:** Faz 0 — DEVAM EDİYOR (branch `phase/0-bootstrap`)
**Sıradaki prompt:** `PLAN.md Faz 0'ı yürüt.`
**Açık engeller:** yok
**Kullanıcıdan beklenen:** yok

## Faz durumu
| Faz | Durum | Etiket | Not |
|---|---|---|---|
| 0 Bootstrap | IN PROGRESS | env-v1 | |
| 1 Çekirdek | TODO | core-v1 | |
| 2 Serving + kalibrasyon | TODO | serving-v1 | |
| 3 Görevler | TODO | tasks-v1 | |
| 4 Pilot | TODO | tasks-v2? | |
| 5 Dondurma 🧑 | TODO | protocol-v3, analysis-v1 | |
| 6 Ana deney ⏳ | TODO | data-main-v1 | |
| 7 Analiz | TODO | results-v1 | |
| 8 Tanı + C2 (ops.) | TODO | — | |
| 9 Makale + v1.0 | TODO | v1.0 | |

## Aktif faz ayrıntısı
## Phase 0 — IN PROGRESS (started 2026-11-16)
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
- [ ] Kapı + PROGRESS + merge + tag env-v1.

## Uzun koşular
(blok, PID, başlama, ilerleme, son heartbeat)
