# Örnek 2: Farklı yol, ikisi de başarılı — ortam perturbasyonu (D0·S0·E1)

Görev `c01`, tekrarlar 0 ve 4; ilk farklı araç çağrısı indeksi 1, ilk farklı token konumu 2 (betimsel; nedensellik iddiası yok).

## Koşu A

# main-b0-c01-D0S0E1-r0-a0

- task `c01` (easy), cell D0S0E1, rep 0, domain `main`
- **outcome: success** (stop: finish), tool attempts 2, LLM calls 3, completion tokens 60, faults 0
- model Qwen3-4B-Instruct-2507 Q8_0, git 5d014dc6b90c, config 17318a49388c
- verifier: `{'added': [], 'expected_added': [], 'expected_removed': ['evt-004'], 'modified': [], 'removed': ['evt-004'], 'unexpected_changes': []}`

| call | step | completion | parse | observation |
|---|---|---|---|---|
| 0 | 0 | `{"tool": "list_events", "args": {"date": "2026-03-03"}}` | ok | {"items":[{"date":"2026-03-03","end":"09:45","event_id":"evt-004","start":"09:30","title":"Old standup"},{"date":"2026-03-03","end":"09:15","event_id":"evt-002","start":"09:00","title":"Standup"},{"date":"2026-03-03","end":"11:00","event_id":"evt-003","start":"10:00","title":"Design review"},{"date" |
| 1 | 1 | `{"tool": "delete_event", "args": {"event_id": "evt-004"}}` | ok | {"event_id":"evt-004","ok":true} |
| 2 | 2 | `{"tool": "finish", "args": {}}` | ok | — |

## Koşu B

# main-b4-c01-D0S0E1-r4-a0

- task `c01` (easy), cell D0S0E1, rep 4, domain `main`
- **outcome: success** (stop: finish), tool attempts 3, LLM calls 4, completion tokens 82, faults 1
- model Qwen3-4B-Instruct-2507 Q8_0, git 5d014dc6b90c, config 17318a49388c
- verifier: `{'added': [], 'expected_added': [], 'expected_removed': ['evt-004'], 'modified': [], 'removed': ['evt-004'], 'unexpected_changes': []}`

| call | step | completion | parse | observation |
|---|---|---|---|---|
| 0 | 0 | `{"tool": "list_events", "args": {"date": "2026-03-03"}}` | ok | {"error":"transient","retryable":true} **[FAULT]** |
| 1 | 1 | `{"tool":"list_events","args":{"date":"2026-03-03"}}` | ok | {"items":[{"date":"2026-03-03","end":"11:00","event_id":"evt-003","start":"10:00","title":"Design review"},{"date":"2026-03-03","end":"09:45","event_id":"evt-004","start":"09:30","title":"Old standup"},{"date":"2026-03-03","end":"13:00","event_id":"evt-005","start":"12:00","title":"Lunch with Priya" |
| 2 | 2 | `{"tool": "delete_event", "args": {"event_id": "evt-004"}}` | ok | {"event_id":"evt-004","ok":true} |
| 3 | 3 | `{"tool": "finish", "args": {}}` | ok | — |
