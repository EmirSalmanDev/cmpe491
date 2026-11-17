# INTEGRITY — matrix_try

**Sonuç: FAIL**

- Birimler: beklenen 2, tamamlanan 2, eksik 0, yinelenen 0, beklenmeyen 0; infra_error satırı 0
- Seed uyuşmazlığı: 0
- Köken sabitleri tek değerli: True; kirli git: True
- Yük kuralı: {'s1_loaded_ge_0.8': True, 's1_second_half_ge_0.8': True, 's0_no_concurrency': True}
- arka plan takvimi tükenen episod: 0

| S·E | odak çağrı | yüklü pay | ikinci yarı | >1 slot payı | ort. aktif |
|---|---|---|---|---|---|
| S0E0 | 4 | 0.000 | 0.000 | 0.000 | 1.00 |
| S1E1 | 13 | 1.000 | 1.000 | 1.000 | 3.99 |

| hücre | sonuçlar |
|---|---|
| D0S0E0 | {'success': 1} |
| D1S1E1 | {'fail_budget': 1} |

| S | ort. s | medyan s | p95 s | n |
|---|---|---|---|---|
| S0 | 6.5 | 6.5 | 6.5 | 1 |
| S1 | 32.5 | 32.5 | 32.5 | 1 |
