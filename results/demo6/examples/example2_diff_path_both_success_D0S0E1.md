> DEMO — geçici Faz 6 demosu (runs/demo6, 3 görev × 8 hücre × r=4, alan calib). Çalışmanın bulgusu DEĞİLDİR.

# Örnek 2: Farklı yol, ikisi de başarılı — ortam perturbasyonu (D0·S0·E1)

Görev `c04`, tekrarlar 0 ve 1; ilk farklı araç çağrısı indeksi 1, ilk farklı token konumu 19 (betimsel; nedensellik iddiası yok).

## Koşu A

# calib-b0-c04-D0S0E1-r0-a0

- task `c04` (medium), cell D0S0E1, rep 0, domain `calib`
- **outcome: success** (stop: finish), tool attempts 5, LLM calls 6, completion tokens 167, faults 0
- model Qwen3-4B-Instruct-2507 Q8_0, git 2451595328d4, config 6539cfe3ab1b
- verifier: `{'added': [['Focus time', '2026-03-09', '09:30', '11:30']], 'expected_added': [['Focus time', '2026-03-09', '09:30', '11:30']], 'expected_removed': ['evt-032', 'evt-033'], 'modified': [], 'removed': ['evt-032', 'evt-033'], 'unexpected_changes': []}`

| call | step | completion | parse | observation |
|---|---|---|---|---|
| 0 | 0 | `{"tool": "list_events", "args": {"date": "2026-03-09"}}` | ok | {"items":[{"date":"2026-03-09","end":"13:30","event_id":"evt-035","start":"13:00","title":"1:1 with Sam"},{"date":"2026-03-09","end":"10:30","event_id":"evt-032","start":"09:30","title":"Tentative: vendor demo"},{"date":"2026-03-09","end":"11:30","event_id":"evt-033","start":"10:30","title":"Tentati |
| 1 | 1 | `{"tool": "delete_event", "args": {"event_id": "evt-032"}}` | ok | {"event_id":"evt-032","ok":true} |
| 2 | 2 | `{"tool":"delete_event","args":{"event_id":"evt-033"}}` | ok | {"event_id":"evt-033","ok":true} |
| 3 | 3 | `{"tool": "find_free_slot", "args": {"date": "2026-03-09", "duration_minutes": 120}}` | ok | {"date":"2026-03-09","end":"11:30","start":"09:30"} |
| 4 | 4 | `{"tool": "create_event", "args": {"date": "2026-03-09", "start": "09:30", "end": "11:30", "title": "Focus time"}}` | ok | {"event":{"date":"2026-03-09","end":"11:30","event_id":"evt-039","start":"09:30","title":"Focus time"},"ok":true} |
| 5 | 5 | `{"tool": "finish", "args": {}}` | ok | — |

## Koşu B

# calib-b1-c04-D0S0E1-r1-a0

- task `c04` (medium), cell D0S0E1, rep 1, domain `calib`
- **outcome: success** (stop: finish), tool attempts 6, LLM calls 7, completion tokens 203, faults 1
- model Qwen3-4B-Instruct-2507 Q8_0, git 2451595328d4, config 6539cfe3ab1b
- verifier: `{'added': [['Focus time', '2026-03-09', '09:30', '11:30']], 'expected_added': [['Focus time', '2026-03-09', '09:30', '11:30']], 'expected_removed': ['evt-032', 'evt-033'], 'modified': [], 'removed': ['evt-032', 'evt-033'], 'unexpected_changes': []}`

| call | step | completion | parse | observation |
|---|---|---|---|---|
| 0 | 0 | `{"tool": "list_events", "args": {"date": "2026-03-09"}}` | ok | {"items":[{"date":"2026-03-09","end":"13:00","event_id":"evt-034","start":"12:00","title":"Lunch"},{"date":"2026-03-09","end":"09:30","event_id":"evt-031","start":"09:00","title":"Standup"},{"date":"2026-03-09","end":"13:30","event_id":"evt-035","start":"13:00","title":"1:1 with Sam"},{"date":"2026- |
| 1 | 1 | `{"tool": "delete_event", "args": {"event_id": "evt-033"}}` | ok | {"event_id":"evt-033","ok":true} |
| 2 | 2 | `{"tool":"delete_event","args":{"event_id":"evt-032"}}` | ok | {"event_id":"evt-032","ok":true} |
| 3 | 3 | `{"tool": "find_free_slot", "args": {"date": "2026-03-09", "duration_minutes": 120}}` | ok | {"error":"transient","retryable":true} **[FAULT]** |
| 4 | 4 | `{"tool": "find_free_slot", "args": {"date": "2026-03-09", "duration_minutes": 120}}` | ok | {"date":"2026-03-09","end":"11:30","start":"09:30"} |
| 5 | 5 | `{"tool": "create_event", "args": {"date": "2026-03-09", "start": "09:30", "end": "11:30", "title": "Focus time"}}` | ok | {"event":{"date":"2026-03-09","end":"11:30","event_id":"evt-039","start":"09:30","title":"Focus time"},"ok":true} |
| 6 | 6 | `{"tool": "finish", "args": {}}` | ok | — |
