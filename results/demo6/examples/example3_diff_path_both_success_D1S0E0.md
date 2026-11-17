> DEMO — geçici Faz 6 demosu (runs/demo6, 3 görev × 8 hücre × r=4, alan calib). Çalışmanın bulgusu DEĞİLDİR.

# Örnek 3: Farklı yol, ikisi de başarılı — yalnız örnekleme (D1·S0·E0)

Görev `f01`, tekrarlar 0 ve 1; ilk farklı araç çağrısı indeksi 1, ilk farklı token konumu 10 (betimsel; nedensellik iddiası yok).

## Koşu A

# calib-b0-f01-D1S0E0-r0-a0

- task `f01` (easy), cell D1S0E0, rep 0, domain `calib`
- **outcome: success** (stop: finish), tool attempts 6, LLM calls 7, completion tokens 129, faults 0
- model Qwen3-4B-Instruct-2507 Q8_0, git 2451595328d4, config 6539cfe3ab1b
- verifier: `{'goal': True, 'unexpected_changes': [], 'wrong_paths': []}`

| call | step | completion | parse | observation |
|---|---|---|---|---|
| 0 | 0 | `{"tool": "list_dir", "args": {"path": "drafts/"}}` | ok | {"error":"invalid_value","message":"invalid path 'drafts/': use relative 'dir/name' form without '.', '..' or '//'"} |
| 1 | 1 | `{"tool":"list_dir","args":{"path":"dir/drafts"}}` | ok | {"error":"not_found","message":"directory 'dir/drafts' does not exist","path":"dir/drafts"} |
| 2 | 2 | `{"tool":"list_dir","args":{"path":"drafts"}}` | ok | {"items":[{"name":"budget.csv","path":"drafts/budget.csv","size":25,"type":"file"},{"name":"cover_letter.txt","path":"drafts/cover_letter.txt","size":60,"type":"file"},{"name":"logo.svg","path":"drafts/logo.svg","size":12,"type":"file"},{"name":"outline.md","path":"drafts/outline.md","size":30,"type |
| 3 | 3 | `{"tool": "list_dir", "args": {"path": "drafts"}}` | ok | {"items":[{"name":"budget.csv","path":"drafts/budget.csv","size":25,"type":"file"},{"name":"cover_letter.txt","path":"drafts/cover_letter.txt","size":60,"type":"file"},{"name":"logo.svg","path":"drafts/logo.svg","size":12,"type":"file"},{"name":"outline.md","path":"drafts/outline.md","size":30,"type |
| 4 | 4 | `{"tool": "list_dir", "args": {"path": "drafts"}}` | ok | {"items":[{"name":"budget.csv","path":"drafts/budget.csv","size":25,"type":"file"},{"name":"cover_letter.txt","path":"drafts/cover_letter.txt","size":60,"type":"file"},{"name":"logo.svg","path":"drafts/logo.svg","size":12,"type":"file"},{"name":"outline.md","path":"drafts/outline.md","size":30,"type |
| 5 | 5 | `{"tool": "move_file", "args": {"dst": "archive/cover_letter.txt", "src": "drafts/cover_letter.txt"}}` | ok | {"dst":"archive/cover_letter.txt","ok":true,"src":"drafts/cover_letter.txt"} |
| 6 | 6 | `{"tool": "finish", "args": {}}` | ok | — |

## Koşu B

# calib-b1-f01-D1S0E0-r1-a0

- task `f01` (easy), cell D1S0E0, rep 1, domain `calib`
- **outcome: success** (stop: finish), tool attempts 3, LLM calls 4, completion tokens 71, faults 0
- model Qwen3-4B-Instruct-2507 Q8_0, git 2451595328d4, config 6539cfe3ab1b
- verifier: `{'goal': True, 'unexpected_changes': [], 'wrong_paths': []}`

| call | step | completion | parse | observation |
|---|---|---|---|---|
| 0 | 0 | `{"tool": "list_dir", "args": {"path": "drafts/"}}` | ok | {"error":"invalid_value","message":"invalid path 'drafts/': use relative 'dir/name' form without '.', '..' or '//'"} |
| 1 | 1 | `{"tool":"list_dir","args":{"path":"drafts"}}` | ok | {"items":[{"name":"budget.csv","path":"drafts/budget.csv","size":25,"type":"file"},{"name":"cover_letter.txt","path":"drafts/cover_letter.txt","size":60,"type":"file"},{"name":"logo.svg","path":"drafts/logo.svg","size":12,"type":"file"},{"name":"outline.md","path":"drafts/outline.md","size":30,"type |
| 2 | 2 | `{"tool":"move_file","args":{"dst":"archive/cover_letter.txt","src":"drafts/cover_letter.txt"}}` | ok | {"dst":"archive/cover_letter.txt","ok":true,"src":"drafts/cover_letter.txt"} |
| 3 | 3 | `{"tool": "finish", "args": {}}` | ok | — |
