# INTEGRITY — difficulty

**Sonuç: OK**

- Birimler: beklenen 96, tamamlanan 96, eksik 0, yinelenen 0, beklenmeyen 0; infra_error satırı 0
- Seed uyuşmazlığı: 0
- Köken sabitleri tek değerli: True; kirli git: False
- Yük kuralı: {'s0_no_concurrency': True}
- arka plan takvimi tükenen episod: 0

| S·E | odak çağrı | yüklü pay | ikinci yarı | >1 slot payı | ort. aktif |
|---|---|---|---|---|---|
| S0E0 | 304 | 0.000 | 0.000 | 0.000 | 1.00 |
| S0E1 | 319 | 0.000 | 0.000 | 0.000 | 1.00 |

| hücre | sonuçlar |
|---|---|
| D0S0E0 | {'fail_verifier': 10, 'success': 38} |
| D1S0E1 | {'fail_verifier': 18, 'success': 28, 'fail_budget': 2} |

| S | ort. s | medyan s | p95 s | n |
|---|---|---|---|---|
| S0 | 19.2 | 16.1 | 39.6 | 96 |
