# INTEGRITY — loadcheck

**Sonuç: OK**

- Birimler: beklenen 16, tamamlanan 16, eksik 0, yinelenen 0, beklenmeyen 0; infra_error satırı 0
- Seed uyuşmazlığı: 0
- Köken sabitleri tek değerli: True; kirli git: False
- Yük kuralı: {'s1_loaded_ge_0.8': True, 's1_second_half_ge_0.8': True, 's1_E_mean_diff_le_0.25': True}
- arka plan takvimi tükenen episod: 0

| S·E | odak çağrı | yüklü pay | ikinci yarı | >1 slot payı | ort. aktif |
|---|---|---|---|---|---|
| S1E0 | 70 | 1.000 | 1.000 | 1.000 | 3.96 |
| S1E1 | 70 | 1.000 | 1.000 | 1.000 | 3.93 |

| hücre | sonuçlar |
|---|---|
| D0S1E0 | {'success': 5, 'fail_verifier': 3} |
| D0S1E1 | {'success': 4, 'fail_verifier': 4} |

| S | ort. s | medyan s | p95 s | n |
|---|---|---|---|---|
| S1 | 38.7 | 39.0 | 56.2 | 16 |
