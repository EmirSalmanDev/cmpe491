# INTEGRITY — main

**Sonuç: OK**

- Birimler: beklenen 1152, tamamlanan 1152, eksik 0, yinelenen 0, beklenmeyen 0; infra_error satırı 0
- Seed uyuşmazlığı: 0
- Köken sabitleri tek değerli: True; kirli git: False
- Yük kuralı: {'s1_loaded_ge_0.8': True, 's1_second_half_ge_0.8': True, 's1_E_mean_diff_le_0.25': True, 's0_no_concurrency': True}
- arka plan takvimi tükenen episod: 0

| S·E | odak çağrı | yüklü pay | ikinci yarı | >1 slot payı | ort. aktif |
|---|---|---|---|---|---|
| S0E0 | 1965 | 0.000 | 0.000 | 0.000 | 1.00 |
| S0E1 | 2110 | 0.000 | 0.000 | 0.000 | 1.00 |
| S1E0 | 1970 | 1.000 | 1.000 | 1.000 | 3.97 |
| S1E1 | 2112 | 1.000 | 1.000 | 1.000 | 3.96 |

| hücre | sonuçlar |
|---|---|
| D0S0E0 | {'fail_verifier': 36, 'success': 102, 'fail_budget': 6} |
| D0S0E1 | {'fail_verifier': 50, 'success': 84, 'fail_budget': 10} |
| D0S1E0 | {'fail_budget': 6, 'fail_verifier': 36, 'success': 102} |
| D0S1E1 | {'fail_budget': 10, 'success': 81, 'fail_verifier': 53} |
| D1S0E0 | {'success': 97, 'fail_budget': 7, 'fail_verifier': 40} |
| D1S0E1 | {'success': 82, 'fail_budget': 11, 'fail_verifier': 51} |
| D1S1E0 | {'success': 97, 'fail_verifier': 40, 'fail_budget': 7} |
| D1S1E1 | {'success': 83, 'fail_verifier': 50, 'fail_budget': 11} |

| S | ort. s | medyan s | p95 s | n |
|---|---|---|---|---|
| S0 | 13.7 | 12.1 | 27.1 | 576 |
| S1 | 17.3 | 15.4 | 34.9 | 576 |
