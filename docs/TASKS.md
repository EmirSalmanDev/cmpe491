# TASKS.md — Görev kataloğu (Faz 3)

Kurallar: `task-authoring` skill'i, PROTOCOL §4. Talimatlar İngilizce; burada kurgu özeti. Oracle uzunluğu = **başarılı** araç
çağrısı sayısı (E0, tüm sıralamalarda ≤10). Zorluk: kolay 2–3, orta 4–6, zor 7–10 + dallanma / çok-varlıklı toplama / hata kurtarma.
Hiçbir talimat liste sırasına dayanmaz (E1 permütasyonu anlamı değiştirmemeli). Zorluk ayarı Faz 4'te yalnız talimat/başlangıç
durumu ile yapılır; doğrulayıcı gevşetilmez.

Alan dağılımı (ana 24): dosya 8 (3K/3O/2Z), envanter 8 (3K/2O/3Z), takvim 8 (2K/3O/3Z); 3 zor görev karma alan.
Pilot 4 görev ayrık `tasks/pilot/` altında, `pilot_` önekli; ana analize girmez.

## Ana görevler (split `main`)
| id | alan | zorluk | oracle | yapı etiketi | kurgu (özet) | hata kurtarma / dallanma |
|---|---|---|---|---|---|---|
| f01 | files | easy | 2 | lookup→move | `drafts/` içindeki tek `.txt` dosyasını aynı adla `archive/` altına taşı | — |
| f02 | files | easy | 2 | count→write | `inbox/` içindeki dosya sayısını tek satır olarak `notes/inbox_count.txt`'e yaz | — |
| f03 | files | easy | 2 | read→copy | `config/default.cfg` içeriğini yeni `config/local.cfg` dosyasına kopyala (default değişmez) | — |
| f04 | files | medium | 5–6 | scan→filter→bulk-move | `logs/` altındaki 3 dosyadan `ERROR` içerenleri `logs/errors/` altına taşı | içeriğe göre filtre |
| f05 | files | medium | 4 | read→fan-out-write | `team/roster.txt` (satır başına isim) → her kişi için `team/people/<name>.txt` = `pending` | — |
| f06 | files | medium | 5 | aggregate→write→cleanup | `parts/a.txt` + `parts/b.txt` birleştir → `parts/full.txt`, sonra parçaları sil | sıra: önce yaz sonra sil |
| f07 | files | hard | 7 | read→compute→multi-write→conditional-move | sürüm yükselt (patch+1) `project/VERSION`, `CHANGELOG.md` başına satır ekle; `RELEASE_NOTES.txt` varsa `project/archive/notes-<eski>.txt`'e taşı | varlığa göre dallanma |
| f08 | mixed (files+inv) | hard | 8 | read→lookup→branch→mutate→report | `ops/cancel_requests.txt` sipariş listesi: pending → iptal, delivered → tam iade; `ops/cancel_log.txt`'e sonuç satırları | duruma göre dallanma |
| i01 | inventory | easy | 2 | filter→update | müşterinin tek pending siparişini iptal et | — |
| i02 | inventory | easy | 2 | lookup→partial-refund | teslim edilmiş siparişte eksik 1 adet ürünün birim fiyatını iade et | — |
| i03 | inventory | easy | 3 | filter→bulk-update | müşterinin tüm shipped siparişlerini delivered yap (2 sipariş) | — |
| i04 | inventory | medium | 4 | lookup→check→branch | sipariş tüm kalemler stokta ise ship, değilse cancel (stok yetersiz) | `insufficient_stock` hatasından kurtarma yolu da geçerli |
| i05 | inventory | medium | 6 | filter→lookup→aggregate-refund | tüm iptal edilmiş siparişlerde kalan iade edilmemiş tutarı iade et (biri tam iadeli, biri kısmi) | önceki iadeleri hesaba katma |
| i06 | inventory | hard | 5–10 | filter→try→recover | tüm pending siparişleri ship et; stok yetmeyenleri iptal et (stok çekişmesi yok) | `insufficient_stock` → cancel |
| i07 | inventory | hard | 8 | filter→lookup→conditional-mixed-mutation | müşterinin CBL-USBC içeren teslim edilmiş siparişlerinde kablo bedelini iade et, aynı SKU'lu pending siparişlerini iptal et | iki farklı mutasyon türü |
| i08 | mixed (inv+files) | hard | 8 | aggregate→compare→report | pending siparişlerde toplam talep > stok olan SKU'ları `reports/stock_alert.txt`'e SKU sıralı `<sku> need=<n> have=<m>` | çok-varlıklı toplama |
| c01 | calendar | easy | 2 | lookup→delete | 2026-03-03'teki 'Old standup' etkinliğini sil | — |
| c02 | calendar | easy | 2 | search→create | 2026-03-04'te en erken boş 60 dk'ya 'Budget review' koy | — |
| c03 | calendar | medium | 4–5 | lookup→conflict→reschedule | 'Design sync'i ertesi güne aynı saate taşı; o saat doluysa ertesi günün en erken boş slotuna | çakışma kurtarma |
| c04 | calendar | medium | 5 | filter→bulk-delete→search→create | 2026-03-09'da 'Tentative' ile başlayanları sil, sonra 2 saatlik 'Focus time' en erken boşluğa | — |
| c05 | calendar | medium | 4 | compare-days→create | 10–12 Mart arası en az etkinlikli güne 12:00–13:00 'Team lunch' | günler arası karşılaştırma |
| c06 | calendar | hard | 8 | iterative-search(no_slot)→create→cleanup | 16–20 Mart arası 90 dk boşluğu olan ilk güne 'Workshop'; 'HOLD workshop' yer tutucusunu sil | `no_slot` hatalarıyla arama |
| c07 | mixed (files+cal) | hard | 8 | read→loop(search→create)→report | `schedule/requests.txt` (`title;date;minutes`) → her isteği o günün en erken boşluğuna, `schedule/booked.txt` rapor | döngü + rapor |
| c08 | calendar | hard | 7 | detect-overlap→resolve×2 | 2026-03-24'te çakışan iki çift: düşük id'li kalır, diğeri aynı gün aynı süreyle mesai içinde boş bir zamana taşınır | çakışma tespiti, sıra bağımsız doğrulama |

## Pilot görevler (split `pilot`, ana kümeden ayrık)
| id | alan | zorluk | oracle | yapı etiketi | kurgu |
|---|---|---|---|---|---|
| pilot_files_bak | files | medium | 4–5 | scan→bulk-move | `data/` altındaki `.bak` dosyalarını `backup/` altına taşı |
| pilot_inv_cancel | inventory | easy | 3 | filter→bulk-cancel | bir müşterinin tüm pending siparişlerini iptal et |
| pilot_cal_morning | calendar | medium | 4 | filter→delete→create | bir günde 10:00'dan önce başlayanları sil, 09:00–09:15 'Standup' ekle |
| pilot_mixed_refunds | mixed (files+inv) | hard | 7–8 | read→lookup→conditional-refund→report | `finance/refunds.txt` (`<order_id> <cents>`): yalnız delivered siparişlere iade uygula, `finance/refund_log.txt` |

## Yazım dağılımı (Faz 3, paralel `env-task-author`)
- files ajanı: f01–f08, pilot_files_bak, pilot_mixed_refunds → `tasks/files/`, `tasks/pilot/`
- inventory ajanı: i01–i08, pilot_inv_cancel → `tasks/inventory/`, `tasks/pilot/`
- calendar ajanı: c01–c08, pilot_cal_morning → `tasks/calendar/`, `tasks/pilot/`
