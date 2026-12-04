# S.b Editör V5.35

## 1. Akış politikası (arayüzden önce düzenlendi)
- Akıcı Oyun: otomatik 1× hız, varsayılan düz kesim. Takılmayı önleme seçeneği kapatılırsa, yeterli hareket ve ses verisiyle doğrulanan sakin bağlantılarda 150–160 ms fade mümkün. Yüksek hareket/ses, eksik analiz, bitişik kaynak, kısa klip ve korunan olay bağlantıları düz kesilir.
- 1,8 saniyeden kısa kliplere otomatik geçiş yok. Olay çevresinde ±350 ms ağır görsel efekt ve geçiş yok. Aynı geçiş art arda uygulanmaz; ağır efektler arasında en az 3,5 saniye dinlenme aranır.
- Ağır stil vurgusu ancak Agresif açık, Akıcı Oyun kapalı ve olayın dışında uygun görüntü/ses varsa uygulanır. KILL yazısı açıkça seçilmedikçe kapalıdır. Mevcut manuel efekt seçenekleri durur.
- Yeni OTO aralıklarının son doğrulaması, isteğe bağlı görevlerin kapatılmasından bağımsız çalışır. Kullanıcı tarafından korunmuş önceki kurgu ve güvenli geri dönüş kapsamı değiştirilmez.
- OCR ve ölüm şablonu algılama korunur. Kaynak videoların üzerine yazılmaz. Önceki video ekleme akışı korunur.

## 2. Çalışma alanı
- Tek koyu tema: #0d1117, #161b22, #30363d, #e6edf3, #8b949e, #2ea043, #58a6ff, #f85149, #f0883e, #3fb950.
- Büyük yeşil OTO, Video Aç / Ekle, Dışa Aktar, Ayarlar. Proje ve kuyruk işlemleri menüde.
- Ortada monitör ve ayarlanabilir timeline. Sol medya paneli varsayılan kapalı. Sağ panelde klip araçları, Kill/Video İnceleme, OTO görevleri sekmeleri; kategorilere ayrılmış görev onay kutuları.
- Üstte ilerleme, durum, iptal ve uygulama. Önceki kısa sayfa solması, durum animasyonu ve sanal görev ilerlemesi korunur. Hover/basma durumları temada.
- Yatay/dikey kurgu ve Shorts üretme korunur.

## 3. Doğrulama sınırları
Eski testlerden otomatik olarak güçlü renk, yoğun aksiyonda geçiş, zorunlu rozet ve hız rampası bekleyenler yeni talimat doğrultusunda güncellendi. Testler silinmedi; yeni sınır ve güvenlik testleri eklendi. Sonuçlar TEST_SONUCLARI.txt dosyasında. Windows/PySide6 grafik arayüzü, gerçek PUBG kaydı ve donma performansı bu Linux ortamında doğrulanamadı. Bu sürüm yeni GPU oynatma motoru değildir. Mevcut tek parça proxy önizleme hazırlık süresi gerektirir.
