# S.b Editör V5.39 — Tek imleçli kill işaretleme (1. aşama)

## Kullanım
1. Video Aç / Ekle ile kaynağı aç. Kill sayacının göründüğü bir karede dur.
2. Yeşil OTOMATİK MONTAJ düğmesine bas. Her seferinde sayaç seçme penceresi açılır; sadece kişisel kill sayısını, tüm 0–100 değerlerinin sığacağı alanı seç. İptal edersen eski bölgeyle işlem başlatılmaz.
3. Tek sarı sanal imleç, OCR taramasının gerçek ilerlemesine ve doğrulanmış olay zamanlarına göre kaynak zaman çizelgesinde hareket eder. Her doğrulanmış +1 artışta bir sarı nokta bırakılır. İlk okuma referanstır; düşüş veya belirsiz sıçrama işaretlenmez. Sayaç görünmüyorsa raporu kontrol et.
4. Duraklat / Devam ile taramayı ve işaret sunumunu kontrol et. OCR'nin yürürlükteki grubu tamamlanabilir. İptal, yeni tamamlanmamış işaretleri geri alır; mevcut kurgu korunur.
5. Tarama bitince sarı noktaya tıklayarak kaynakta yaklaşık 2,5 sn önce ve 3,5 sn sonrasını izle. Kurguya dön düğmesi normal zaman çizelgesini geri getirir. Otomatik montaj menüsündeki Kaynak kill işaretlerini göster ile tekrar açılır. Projeyi kaydettiğinde işaretler de kaydedilir.

## Davranış değişikliği
Ana OTO düğmesi yalnızca birinci aşamayı yapar. Bu aşamada kesme, bölme, birleştirme, ölüm taraması, müzik, renk veya efekt uygulanmaz. Eski tam motor kaldırılmadı: Otomatik montaj > Tam OTO montaj (ayrı işlem) üzerinden ayrıca çalıştırılabilir; o seçenek kendi tam analizini yapar ve eski görev sistemini kullanır. Yeni işaretlerden onaylı otomatik kesim aşaması bu sürümün parçası değildir.

OCR çekirdeği, doğrulama ölçütleri, güvenlik, death_filter, flow_policy, effects, DirectorSession ve seçim motoru değiştirilmedi. İşaretler gerçek OCR olaylarından gelir; imleç OS faresini hareket ettirmez. OCR 8 FPS, her +1 için 3 tutarlı okuma şartı değişmedi. 32 karelik gruplar halinde gerçek tarama ilerlemesi iletilir. Görsel imleç animasyonu her kareyi insan gibi inceleyen bir model değildir. Monitör görüntüsü Qt seek performansına bağlıdır; sarı noktanın zaman değeri kaynak OCR olay zamanıdır. Kaçırılan kill'ler veya belirsiz artışlar olabilir; bunlar tahminle işaretlenmez. Windows GUI / gerçek PUBG kaydı bu ortamda doğrulanmadı.
