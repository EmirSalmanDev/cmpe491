# INTEGRITY — demo6

**Sonuç: OK**

- Birimler: beklenen 96, tamamlanan 96, eksik 0, yinelenen 0, beklenmeyen 0; infra_error satırı 0
- Seed uyuşmazlığı: 0
- Köken sabitleri tek değerli: True; kirli git: False
- Yük kuralı: {'s1_loaded_ge_0.8': True, 's1_second_half_ge_0.8': True, 's1_E_mean_diff_le_0.25': True, 's0_no_concurrency': True}
- arka plan takvimi tükenen episod: 0

| S·E | odak çağrı | yüklü pay | ikinci yarı | >1 slot payı | ort. aktif |
|---|---|---|---|---|---|
| S0E0 | 118 | 0.000 | 0.000 | 0.000 | 1.00 |
| S0E1 | 147 | 0.000 | 0.000 | 0.000 | 1.00 |
| S1E0 | 118 | 1.000 | 1.000 | 1.000 | 3.95 |
| S1E1 | 147 | 1.000 | 1.000 | 1.000 | 3.95 |

| hücre | sonuçlar |
|---|---|
| D0S0E0 | {'success': 12} |
| D0S0E1 | {'success': 10, 'fail_verifier': 2} |
| D0S1E0 | {'success': 12} |
| D0S1E1 | {'fail_verifier': 2, 'success': 10} |
| D1S0E0 | {'success': 12} |
| D1S0E1 | {'success': 8, 'fail_budget': 1, 'fail_verifier': 3} |
| D1S1E0 | {'success': 12} |
| D1S1E1 | {'fail_budget': 1, 'success': 8, 'fail_verifier': 3} |

| S | ort. s | medyan s | p95 s | n |
|---|---|---|---|---|
| S0 | 15.1 | 12.4 | 25.6 | 48 |
| S1 | 19.5 | 15.4 | 33.9 | 48 |
