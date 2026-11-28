# Örnek 5 (keşifsel): Yük altında sonucu değişen CRN çifti — D0·S1·E1 ile D0·S0·E1

Görev `c03`, tekrar 2; S0 başarı: **True**, S1 başarı: **False**. Randomize yük müdahalesinin bu çiftteki toplam etkisidir; ilk farklı adımın sonucu *belirlediği* iddia edilmez.

## S1 (yük)

# main-b2-c03-D0S1E1-r2-a0

- task `c03` (medium), cell D0S1E1, rep 2, domain `main`
- **outcome: fail_verifier** (stop: finish), tool attempts 4, LLM calls 5, completion tokens 132, faults 0
- model Qwen3-4B-Instruct-2507 Q8_0, git 5d014dc6b90c, config 17318a49388c
- verifier: `{'added': [['Design sync', '2026-03-06', '09:45', '10:30']], 'expected_added': [['Design sync', '2026-03-06', '14:00', '14:45']], 'expected_removed': ['evt-022'], 'modified': [], 'removed': ['evt-022'], 'unexpected_changes': []}`

| call | step | completion | parse | observation |
|---|---|---|---|---|
| 0 | 0 | `{"tool": "list_events", "args": {"date": "2026-03-05"}}` | ok | {"items":[{"date":"2026-03-05","end":"14:45","event_id":"evt-022","start":"14:00","title":"Design sync"},{"date":"2026-03-05","end":"12:00","event_id":"evt-023","start":"11:00","title":"Design review"},{"date":"2026-03-05","end":"09:15","event_id":"evt-021","start":"09:00","title":"Standup"}]} |
| 1 | 1 | `{"tool":"find_free_slot","args":{"date":"2026-03-06","duration_minutes":45}}` | ok | {"date":"2026-03-06","end":"10:30","start":"09:45"} |
| 2 | 2 | `{"tool":"create_event","args":{"date":"2026-03-06","start":"09:45","end":"10:30","title":"Design sync"}}` | ok | {"event":{"date":"2026-03-06","end":"10:30","event_id":"evt-030","start":"09:45","title":"Design sync"},"ok":true} |
| 3 | 3 | `{"tool": "delete_event", "args": {"event_id": "evt-022"}}` | ok | {"event_id":"evt-022","ok":true} |
| 4 | 4 | `{"tool": "finish", "args": {}}` | ok | — |

## S0 (yük yok)

# main-b2-c03-D0S0E1-r2-a0

- task `c03` (medium), cell D0S0E1, rep 2, domain `main`
- **outcome: success** (stop: finish), tool attempts 3, LLM calls 4, completion tokens 99, faults 0
- model Qwen3-4B-Instruct-2507 Q8_0, git 5d014dc6b90c, config 17318a49388c
- verifier: `{'added': [['Design sync', '2026-03-06', '14:00', '14:45']], 'expected_added': [['Design sync', '2026-03-06', '14:00', '14:45']], 'expected_removed': ['evt-022'], 'modified': [], 'removed': ['evt-022'], 'unexpected_changes': []}`

| call | step | completion | parse | observation |
|---|---|---|---|---|
| 0 | 0 | `{"tool": "list_events", "args": {"date": "2026-03-05"}}` | ok | {"items":[{"date":"2026-03-05","end":"14:45","event_id":"evt-022","start":"14:00","title":"Design sync"},{"date":"2026-03-05","end":"12:00","event_id":"evt-023","start":"11:00","title":"Design review"},{"date":"2026-03-05","end":"09:15","event_id":"evt-021","start":"09:00","title":"Standup"}]} |
| 1 | 1 | `{"tool":"create_event","args":{"date":"2026-03-06","start":"14:00","end":"14:45","title":"Design sync"}}` | ok | {"event":{"date":"2026-03-06","end":"14:45","event_id":"evt-030","start":"14:00","title":"Design sync"},"ok":true} |
| 2 | 2 | `{"tool":"delete_event","args":{"event_id":"evt-022"}}` | ok | {"event_id":"evt-022","ok":true} |
| 3 | 3 | `{"tool": "finish", "args": {}}` | ok | — |
