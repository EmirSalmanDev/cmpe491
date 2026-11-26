# INTEGRITY — loadcheck_handoff

**Sonuç: OK**

- Birimler: beklenen 16, tamamlanan 16, eksik 0, yinelenen 0, beklenmeyen 0; infra_error satırı 0
- Seed uyuşmazlığı: 0
- Köken sabitleri tek değerli: True; kirli git: False
- Yük kuralı: {'s1_loaded_ge_0.8': True, 's1_second_half_ge_0.8': True, 's1_E_mean_diff_le_0.25': True}
- arka plan takvimi tükenen episod: 0

| S·E | odak çağrı | yüklü pay | ikinci yarı | >1 slot payı | ort. aktif |
|---|---|---|---|---|---|
| S1E0 | 77 | 1.000 | 1.000 | 1.000 | 3.97 |
| S1E1 | 77 | 1.000 | 1.000 | 1.000 | 3.98 |

| hücre | sonuçlar |
|---|---|
| D0S1E0 | {'success': 5, 'fail_budget': 1, 'fail_verifier': 2} |
| D0S1E1 | {'success': 4, 'fail_verifier': 3, 'fail_budget': 1} |

| S | ort. s | medyan s | p95 s | n |
|---|---|---|---|---|
| S1 | 25.5 | 24.7 | 36.8 | 16 |
