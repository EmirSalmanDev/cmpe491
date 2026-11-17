> DEMO — geçici Faz 6 demosu (runs/demo6, 3 görev × 8 hücre × r=4, alan calib). Çalışmanın bulgusu DEĞİLDİR.

# Örnek 4: Yalnız yük farkı — D0·S1·E1 ile CRN eşi D0·S0·E1 (aynı görev, aynı tekrar)

Görev `c04`, tekrar 0. Tamamlama metinleri birebir aynı mı: **True**.

## S1 (yük)

# calib-b0-c04-D0S1E1-r0-a0

- task `c04` (medium), cell D0S1E1, rep 0, domain `calib`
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

## S0 (yük yok)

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
