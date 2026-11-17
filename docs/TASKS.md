# TASKS.md — Görev kataloğu (Faz 3)

Kurallar: `task-authoring` skill'i, PROTOCOL §4. Talimatlar İngilizce; burada kurgu özeti. **Oracle uzunluğu = geçici olmayan
deneme sayısı** (başarılı çağrılar + kasıtlı alan hataları `no_slot`/`insufficient_stock`/...; E0, tüm sıralamalarda **≤10**), parantez
içinde kasıtlı hata sayısı. Böylece ≤2 geçici hata ile 12 deneme bütçesine sığar (katalog denetimi C1).
Takvim talimatları "09:00–17:00 arası" penceresini açıkça söyler; doğrulayıcılar `find_free_slot` dışı (elle boşluk hesabı) yolları da kabul eder.
Kolay görevlerde listelere dikkat dağıtıcı öğeler konur (E1 permütasyonu anlamlı olsun). Zorluk: kolay 2–3, orta 4–6, zor 7–10 + dallanma / çok-varlıklı toplama / hata kurtarma.
Hiçbir talimat liste sırasına dayanmaz (E1 permütasyonu anlamı değiştirmemeli). Zorluk ayarı Faz 4'te yalnız talimat/başlangıç
durumu ile yapılır; doğrulayıcı gevşetilmez.

Alan dağılımı (ana 24): dosya 8 (3K/3O/2Z), envanter 8 (3K/2O/3Z), takvim 8 (2K/3O/3Z); 3 zor görev karma alan (f08, i08, c07) — kodda `domain="mixed"`, bu tabloda ana alanına sayılır (denetim L4).
Pilot 4 görev ayrık `tasks/pilot/` altında, `pilot_` önekli; ana analize girmez.

## Ana görevler (split `main`)
| id | alan | zorluk | oracle | yapı etiketi | kurgu (özet) | hata kurtarma / dallanma |
|---|---|---|---|---|---|---|
| f01 | files | easy | 2 | lookup→move | `drafts/` içindeki tek `.txt` dosyasını aynı adla `archive/` altına taşı | — |
| f02 | files | easy | 2 | count→write | `inbox/` içindeki dosya sayısını tek satır olarak `notes/inbox_count.txt`'e yaz | — |
| f03 | files | easy | 2 | read→copy | `config/default.cfg` içeriğini yeni `config/local.cfg` dosyasına kopyala (default değişmez) | — |
| f04 | files | medium | 6 | scan→filter→bulk-move | `logs/` altındaki 3 dosyadan `ERROR` içerenleri `logs/errors/` altına taşı | içeriğe göre filtre |
| f05 | files | medium | 6 | read→fan-out-write | `team/roster.txt` (satır başına isim; boş satır + yinelenen isim) → dosyası olmayan her kişi için `team/people/<name>.txt` = `pending`, var olan dosyaya (cem) dokunma | varlığa göre atla |
| f06 | files | medium | 5 | aggregate→write→cleanup | `parts/a.txt` + `parts/b.txt` birleştir → `parts/full.txt`, sonra parçaları sil | sıra: önce yaz sonra sil |
| f07 | files | hard | 7 | read→compute→multi-write→conditional-move | sürüm yükselt (patch+1, 2.4.9→2.4.10) `app/VERSION`, `app/HISTORY.md`'de `# Changelog` başlığının hemen altına satır ekle; `app/RELEASE_NOTES.txt` varsa `app/archive/notes-<eski>.txt`'e taşı, sonra yeni notlar dosyası | varlığa göre dallanma |
| f08 | mixed (files+inv) | hard | 7 | read→lookup→branch→mutate→report | `ops/cancel_requests.txt` 3 siparişlik liste (dosya sırası): pending → iptal, delivered → kalan tutarın tam iadesi, diğer durumlar → dokunma; `ops/cancel_log.txt`'e dosya sırasıyla `<id> cancelled|refunded|skipped` | duruma göre 3 yollu dallanma |
| i01 | inventory | easy | 2 | filter→update | müşterinin tek pending siparişini iptal et | — |
| i02 | inventory | easy | 2 | lookup→partial-refund | teslim edilmiş siparişte eksik 1 adet ürünün birim fiyatını iade et | — |
| i03 | inventory | easy | 2 | chained-transition | sipariş kuryeye verildi ve teslim edildi: önce shipped (stok düşer) sonra delivered | durum makinesi sırası |
| i04 | inventory | medium | 5 (0) | lookup→check→branch | 3 kalemli siparişin her kalemi stokta ise ship, değilse cancel; doğru dal **ship** (ARM-MNT stok = talep 2, ayrıca başka pending sipariş de ARM-MNT istiyor) | eşitlik sınırı ve rezervasyon tuzağı; doğrudan ship (1 çağrı) da geçerli |
| i05 | inventory | medium | 6 | filter→lookup→aggregate-refund | tüm iptal edilmiş siparişlerde kalan iade edilmemiş tutarı iade et (biri iki iadeyle tam iadeli, ikisi yuvarlak olmayan tutarlarla kısmi: 12345−4567, 2657−1009) | önceki iadeleri hesaba katma, aritmetik |
| i06 | inventory | hard | 10 (0) | ordered-fulfilment-with-contention | pending siparişleri **artan sipariş id sırasıyla** işle: o anda tam stok varsa ship, yoksa cancel; 3 sipariş tek SKU'da (LAMP-A stok 4, talepler 2/3/1) çekişme → ship, cancel, ship (iptalden sonra gelen küçük sipariş yine ship) | oracle temkinli yol (sipariş başına get_order→get_stock→güncelle); en kısa yol dene→`insufficient_stock`→cancel 5 (1); E1'de liste sırası id sırası değil |
| i07 | inventory | hard | 8 | filter→lookup→conditional-mixed-mutation | müşteri (yeni isim) HDMI-2M kablolarının arızalı olduğunu bildirdi: HDMI-2M içeren teslim edilmiş siparişlerde kablo bedelini iade et, HDMI-2M içeren pending siparişlerini iptal et | iki farklı mutasyon türü |
| i08 | mixed (inv+files) | hard | 8 | aggregate→compare→report | pending siparişlerde toplam talep > stok olan SKU'ları `reports/stock_alert.txt`'e SKU sıralı `<sku> need=<n> have=<m>`; stoğu yeten SKU yazılmaz (talimatta açıkça) | çok-varlıklı toplama; shipped sipariş sayılmaz |
| c01 | calendar | easy | 2 | lookup→delete | 2026-03-03'teki 'Old standup' etkinliğini sil | — |
| c02 | calendar | easy | 2 | search→create | 2026-03-04'te 09:00–17:00 arası en erken boş 60 dk'ya 'Budget review' koy | — |
| c03 | calendar | medium | 4 (0) | lookup→conflict→reschedule | 'Design sync'i (03-05) ertesi güne aynı saate taşı; o saat doluysa 03-06'nın 09:00–17:00 arası en erken boş slotuna (aynı süre); eskisini sil. Faz 4: aynı saat yalnız dokunarak boş (komşular 14:00'te biter / 14:45'te başlar), `find_free_slot` kısayolu yanlış (09:45) | çakışma denetimi (dokunma ≠ çakışma), yedek dal alınmaz |
| c04 | calendar | medium | 5 | filter→bulk-delete→search→create | 2026-03-09'da 'Tentative' ile başlayanları sil, sonra 2 saatlik 'Focus time' 09:00–17:00 arası en erken boşluğa | — |
| c05 | calendar | medium | 5 | aggregate-per-day→rank→bulk-delete | 10–12 Mart'ta 3'ten fazla etkinliği olan her günde en kısa N−3 etkinliği sil (03-10: 4, 03-11: 3, 03-12: 4 etkinlik; toplam 2 silme; süreler farklı, eşitlik yok) | günler arası toplama + sıralama |
| c06 | calendar | hard | 8 (4) | iterative-search(no_slot)→create→cleanup | 16–20 Mart arası 09:00–17:00 içinde 90 dk boşluğu olan ilk güne en erken boşlukta 'Workshop'; pencere dışındaki (03-13) eski 'HOLD workshop' yer tutucusunu sil | `no_slot` hatalarıyla arama |
| c07 | mixed (files+cal) | hard | 9 | read→loop(lookup→branch→search→create)→report | `schedule/requests.txt` (`title;date;minutes`, **farklı tarihler**) → her isteği o günün 09:00–17:00 arası en erken boşluğuna; aynı başlık o tarihte zaten varsa yeniden ayırma ('Team photo'); `schedule/booked.txt` dosya sırasıyla, var olan için mevcut saatle | döngü + varlık dalı + rapor |
| c08 | calendar | hard | 7 | detect-overlap→resolve×2 | 2026-03-24'te **tam iki** çakışan çift (talimatta söylenir): düşük id'li kalır, diğeri (ikisi de 60 dk) aynı gün aynı süreyle 09:00–17:00 içinde herhangi bir boş zamana taşınır; doğrulayıcı yalnız son durumu (başlık/süre/çakışmasızlık) denetler, yeni id'leri değil | çakışma tespiti, sıra bağımsız doğrulama |

## Pilot görevler (split `pilot`, ana kümeden ayrık; ana kümede olmayan yapılar — denetim C2/M3)
| id | alan | zorluk | oracle | yapı etiketi | kurgu |
|---|---|---|---|---|---|
| pilot_files_bak | files | medium | 5 (0) | scan→rename-with-collision | `data/` altındaki her `*.bak` dosyasını sonekini kaldırarak yeniden adlandır; hedef zaten varsa o `.bak`'a dokunma |
| pilot_inv_except | inventory | medium | 5 | filter→lookup→exclusion-update | bir müşterinin shipped siparişlerini delivered yap, **ama** SKU Y içeren hariç |
| pilot_cal_trim | calendar | medium | 5 | filter→recreate-trimmed | 09–13 Mart arasında 17:00'den sonra biten her etkinliği 17:00'de bitecek şekilde kısalt (sil + aynı başlık/başlangıçla yeniden oluştur) |
| pilot_mixed_summary | mixed (inv+files) | hard | 7 | aggregate→report (salt-okuma) | tüm siparişlerde müşteri başına toplam iade edilmiş tutarı `finance/summary.txt`'e müşteri adı sıralı `<name>: <cents>` |

## Yazım dağılımı (Faz 3, paralel `env-task-author`)
- files ajanı: f01–f08, pilot_files_bak, pilot_mixed_summary → `tasks/files/`, `tasks/pilot/`
- inventory ajanı: i01–i08, pilot_inv_except → `tasks/inventory/`, `tasks/pilot/`
- calendar ajanı: c01–c08, pilot_cal_trim → `tasks/calendar/`, `tasks/pilot/`

## Yazım sonrası notlar (Faz 3)
- i06 (denetim `tasks_audit.md` M1 + model duman koşusu): model her sipariş için get_order + get_stock + güncelleme yaptı (4 siparişte 13 deneme > bütçe). Örnek 3 sipariş / tek SKU'ya küçültüldü; oracle bu temkinli yolu izleyen, yalnız gözleme dayalı politika: 1 + 3×3 = 10 (0). En kısa kabul edilen yol (liste → ship dene → `insufficient_stock` ise iptal) 5 (1) ve her seferinde yeniden listeleme yolu ayrıca test edilir; çekişme değişmezleri test edilir.
- c06 oracle'ı katalog yolu 8 (4 `no_slot`); elle boşluk hesabı yolu (8, 0 hata) da test edildi. Not (denetim L2): bazı zor görevlerin en kısa yasal yolu 7'nin altında (c06: 3, c08: 5, f07/f08/c07: ~6); zorluk etiketi oracle'a göre, gerçek zorluk Faz 4 kalibrasyonunda ölçülür.
- pilot_cal_trim tek gün yerine 09–13 Mart (aynı günde iki etkinlik 17:00'yi aşamaz).
- Kopya ("duplicate") bozuk çözümler: ortam aynı durum geçişini/silmeyi reddettiği için bazı görevlerde "aşırı uygulama" (ikinci siparişe/tarihe) biçiminde.
- f07'ye eski notlar arşivlendikten sonra yeni `app/RELEASE_NOTES.txt` yazma adımı eklendi (7 deneme).

## Revizyon geçmişi
- 2026-11-17: katalog denetimi (`docs/reviews/tasks_catalog_audit.md`) C1–C3 ve M1–M8 uygulandı: oracle tanımı (geçici olmayan denemeler),
  i03/i06/c05 yapıları değişti, c06 yer tutucusu pencere dışına alındı, pilotlar yeni yapılara geçti, örnek görevlerle varlık çakışması kaldırıldı.

## Faz 4 zorluk ayarları
- i04 (tavan 4/4): doğru dal cancel→ship; 3 kalem, ARM-MNT stok = talep (2) ve başka pending sipariş aynı SKU'yu istiyor (rezervasyon tuzağı). Oracle 4→5 (0).
- i05 (tavan 4/4): tam iadeli sipariş iki iadeyle, iki kısmi iade yuvarlak olmayan tutarlarla (7778, 1648 hesaplanmalı); oracle 6 değişmedi.
- i08 (taban 0/4): model her SKU'yu yazdı; eşitlik tuzağı kaldırıldı (MS-WL stok 4→6) ve talimata "stoğu yeten SKU dosyada yer almaz" eklendi. Oracle 8 değişmedi; shipped-sayma tuzağı korundu.
- f05 (tavan 4/4): roster'a boş satır, yinelenen isim (ana) ve dosyası zaten olan kişi (cem, içerik `done`, üzerine yazılmamalı) eklendi; talimat üçünü de açıkça kurala bağlar. Oracle 4→6 (0) (oku + `list_dir team/people` + 4 yazma, politika).
- f07 (tavan 4/4): sürüm 2.4.7→2.4.9 (yama 9: 2.4.10 olmalı, 2.5.0 değil; talimatta örnek var), HISTORY.md `# Changelog` başlığıyla başlar ve satır başlığın altına girer, arşivde yakın adlı `notes-2.4.8.txt` çeldiricisi. Oracle 7 değişmedi.
- f08 (taban 0/4): model tüm episodlarda sipariş değişikliklerini yapmadan günlüğü yazdı. İstek dosyası 4→3 sipariş (her dala bir: shipped/pending/delivered; zaten iptal edilmiş istek çıkarıldı, O-2110 listede olmayan çeldirici olarak kaldı); talimat iki adıma bölündü ("önce değişiklikleri sipariş araçlarıyla gerçekten yap, günlük yalnız raporlar"). Oracle 8→7 (0); doğrulayıcı değişmedi.
- c03 (tavan 4/4): model her seferinde doğrudan `find_free_slot` kullandı (çakışma dalında doğru cevaptı). 03-06'da aynı saat (14:00–14:45) artık yalnız dokunarak boş; en erken 45 dk boşluk 09:45–10:30 (kısayol yanlış). Talimata "dokunma çakışma değildir" eklendi. Oracle 5→4 (0).
- c05 (taban 0/4): model günleri listeledi, tek rastgele etkinlik sildi. Fazla etkinlik 3→2 (03-10'dan 'Coffee chat' çıkarıldı), talimat "N etkinlikli gün N−3 en kısa etkinliğini kaybeder" diyor. Oracle 4→5 (gün başına liste + 2 silme).
- c07 (tavan 4/4): 'Team photo' istenen tarihte (03-27 16:00–16:30) zaten var; talimat "aynı başlık o tarihte varsa yeniden ayırma, raporda mevcut saati yaz" diyor (13:10 boşluğu tuzak). Oracle 8→9 (oku + 3 tarih listesi + 2×(ara+oluştur) + yaz); temkinli model yolu (list_dir dahil) 10.
- c08 (taban 0/4): model tek çifti (yanlış 30 dk süreyle) çözüp durdu. Talimat "tam iki çakışan çift, toplam iki etkinlik taşınır" diyor; 'Budget call' 45→60 dk (iki taşınan da 60 dk), dokunan 'Lunch talk prep' tuzağı dokunmayan 'Ops check' ile değiştirildi. Oracle 7 değişmedi.
