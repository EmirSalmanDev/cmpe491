# INTEGRITY — difficulty2

**Sonuç: OK**

- Birimler: beklenen 40, tamamlanan 40, eksik 0, yinelenen 0, beklenmeyen 0; infra_error satırı 0
- Seed uyuşmazlığı: 0
- Köken sabitleri tek değerli: True; kirli git: False
- Yük kuralı: {'s0_no_concurrency': True}
- arka plan takvimi tükenen episod: 0

| S·E | odak çağrı | yüklü pay | ikinci yarı | >1 slot payı | ort. aktif |
|---|---|---|---|---|---|
| S0E0 | 166 | 0.000 | 0.000 | 0.000 | 1.00 |
| S0E1 | 189 | 0.000 | 0.000 | 0.000 | 1.00 |

| hücre | sonuçlar |
|---|---|
| D0S0E0 | {'fail_verifier': 10, 'success': 8, 'fail_budget': 2} |
| D1S0E1 | {'success': 7, 'fail_verifier': 10, 'fail_budget': 3} |

| S | ort. s | medyan s | p95 s | n |
|---|---|---|---|---|
| S0 | 32.6 | 29.9 | 54.2 | 40 |
