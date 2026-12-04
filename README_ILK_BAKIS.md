# V5.42 — Sarı imleçle ±1 saniye kesim (yeni V5.40 dalı)

Ana OTO düğmesi yeniden sıralı işaretleme → bölme → çıkarma → birleştirme akışını başlatır. Sarı noktaların 1 saniye öncesi ve sonrası korunur, diğer aralıklar bütün bölmeler tamamlandıktan sonra çıkarılır. Örtüşen pencereler birleştirilir; kaynak sınırlarında daralabilir. Sıfır işaret varsa mevcut kurgu korunur. Kaynak dosya değiştirilmez, iptal halinde taslak uygulanmaz; geri alma tek işlemdir. Menüde yalnızca işaretleme ve ayrı tam OTO seçenekleri korunur. OCR, kesim çekirdeği ve diğer özellikler değiştirilmedi. İşaretlenmeyen gerçek kill'ler çıkabilir, ölüm filtresi bu ayrı modda uygulanmaz. Windows GUI ve gerçek PUBG kaydı test edilmedi.

---

# V5.41 — Kill tespiti kontrol aşaması (V5.40 tabanlı)

Yeşil OTOMATİK MONTAJ düğmesi artık yalnızca sayaç bölgesi seçimi ve doğrulanmış +1 kill noktalarının sarı imleçle gösterilmesini başlatır. Klipleri bölmez, silmez, birleştirmez veya efekt uygulamaz. Sarı işaretler kaynak zamanındadır. Noktaya tıklayarak ilgili bölümü izle; sağdaki Kill İnceleme panelinden doğrulanmış ve belirsiz gözlemleri kontrol et. Otomatik montaj → Montaj raporu menüsünde OCR okunabilirliği, belirsiz sıçramalar ve düşüşler bulunur. Kurguya dön ile normal zaman çizelgesine dön.

V5.40 kesim motoru kodu ve testleri korunur; ana düğmeden ve kill işaretleme menüsünden otomatik kesim başlatılmaz. Eski Tam OTO ayrı menüde korunur; kill tespitini incelerken onu çalıştırma. OCR motoru ve doğrulama ölçütleri değiştirilmemiştir. Bu sürümün amacı kaçırılan kill’lerin teşhisidir, doğruluk artışı garanti edilmez. Gerçek PUBG kaydı ve Windows arayüzü doğrulanmamıştır.

---

# V5.40 — Tek imleç ile kill işaretleme ve ±1 saniye montaj

Ana OTO düğmesi: sayaç alanını seç, doğrulanmış +1 değişimleri sarı noktalarla göster, her noktanın 1 saniye öncesi ve sonrasını sırayla böl, bütün bölmeler bittikten sonra koruma pencereleri dışında kalan aralıkları çıkar. Aynı imleç tüm adımları kaynak zamanında gösterir. Sonunda kalan klipler normal zaman çizelgesinde boşluksuz sıralanır. Kullanıcının ifadesindeki terslik önceki kill montajı amacı doğrultusunda yorumlandı: sarı noktası olan pencereler tutulur, dışındakiler çıkarılır.

Örtüşen veya birbirine değen pencereler tek bir sürekli aralık olur; aynı görüntü iki kez oynatılmaz. Video başlangıcı/sonu ve birleştirilmiş kaynak dosyalarının sınırlarında pencereler daralabilir. Sıfır doğrulanmış işaret halinde mevcut montaj değişmez. İptal veya kaynak/kurgu değişikliğinde iş bitmeden taslak uygulanmaz. Tamamlanınca tek EditModel işlemiyle uygulanır; Geri Al önceki klipleri getirir. Mevcut dışa aktarma ayarları değiştirilmez. Bu ayrı mod tüm mevcut kaynak zamanını esas alır ve aktif kurgu kliplerini yeniden oluşturur. Eski tam OTO motoru ayrı menüde kalır; 'Yalnızca kill işaretleme' eski V5.39 davranışını sağlar.

Rapor ve sağ inceleme paneli çıkarılan aralıkları nedenleriyle gösterir. OCR'nin kaçırdığı bir kill bu aralıklarda olabilir; kullanıcı izleyip geri ekleyebilir. Bu mod ölüm şablonu, anlamsal olay seçimi veya yeni renk/efekt görevlerini çalıştırmaz. OCR, ölüm filtresi ve tam OTO seçim/akış motoru değiştirilmedi. Windows PySide6 arayüzü ve gerçek PUBG kaydı test edilmedi.

---

# S.b Editör V5.39 — Tek imleçli kill işaretleme

**Güncel kullanım:** Yeşil OTO düğmesi önce sayaç alanını seçtirir, sonra yalnızca doğrulanan +1 olayları kaynak zaman çizelgesinde sarı noktalarla gösterir. Kesim/efekt yapılmaz. Eski tam montaj ayrı menüde korunur. Ayrıntılar `V5_39_DEGISIKLIKLER.md`. Aşağıdaki eski OTO davranışları bu ayrı tam montaj işlemi içindir.

# S.b Editör V5.38 — Canlı görev imleçleri

**Güncel kullanım:** OTO sonrası ana zaman çizelgesi, gerçek görev öncesi/sonrası taslaklarını gösterir. Hızlı / Normal / İncele hızını sağ OTO görevlerinden seç. İmlece tıklamak OTO’yu duraklatır; görev değişikliği mevcut analizle baştan hesaplanır. “Bu işlem aralığını izle” ile kaynağı izle, Devam ile sürdür. Montajı Uygula onayına kadar asıl proje klipleri değişmez. `V5_38_DEGISIKLIKLER.md` belgesindeki sınırları oku.

# S.b Editör V5.37 — Sıkı Seçim ve Shorts Olay Puanı

**Güncel kurallar:** `V5_37_DEGISIKLIKLER.md`. V5.36 güvenlik öncelikleri geçerlidir. 3–7 sn hedefi bir zorunlu kesim sınırı değildir: belirsiz görüntüler, yakın kill zincirleri ve güçlü ateş bağlamı daha uzun kalabilir. Aday olayları kullan varsayılan kapalıdır. Gerçek PUBG ve Windows GUI testi yapılmamıştır.

# S.b Editör V5.36 — Kanıta Dayalı OTO Montaj

**Güncel kurallar (önceki sürüm notlarının üstündedir):** `V5_36_DEGISIKLIKLER.md`. Yeni OTO motoru, doğrulanmış kill yoksa ve kullanıcı aday seçimine açıkça izin vermediyse mevcut görüntü aralıklarını kesmez; kalibre edilmiş ölüm eşleşmeleri bu korumanın istisnasıdır. Kill varsa yatay kurgu yalnızca yeterli ses + hareket verisiyle kanıtlanan uzun düşük-aktivite aralıklarını ve eşleşen ölüm görüntülerini kaldırır. Yetersiz sinyal, tek başına hareket/ses, belirsiz OCR artışı veya süre hedefi tek başına görüntü silme gerekçesi değildir. Önceki akış/renk/kalite kuralları korunmuştur. Aday olayları kullan varsayılan kapalıdır. Varsayılan kill penceresi 2,5 sn önce / 3,5 sn sonra. Shorts ayrı süre bütçesi uygular; tam pencere sığmazsa süre hedefi aşılabilir. Ölüm filtresi kalibrasyonu yoksa uyarı verilir. Gerçek oyun ve Windows GUI testi yapılmamıştır.

Aşağıdaki bilgiler önceki sürümlerin kullanım belgeleridir; eski OTO seçim kuralları yerine yukarıdaki V5.36 kuralları geçerlidir.

---

# S.b Editör V5.35 — Akıcı kurgu ve sade çalışma alanı

**V5.35:** OTO önce akış güvenliğini denetler. Akıcı Oyun 1× hız ve düz kesim kullanır; takılmayı önleme kapalıysa yalnızca doğrulanmış sakin bağlantılarda 150–160 ms fade mümkündür. 1,8 sn altı kliplerde otomatik geçiş yoktur. Kill çevresi ±350 ms korunur. Agresif olmayan stillerde ağır efekt zorlanmaz. Medya paneli varsayılan kapalı; OTO ve inceleme sağ panelde. Ayrıntılar `V5_35_DEGISIKLIKLER.md`.

Güncel kullanım, sınırlamalar ve testler: **V5_34_DEGISIKLIKLER.md**. Aşağıdaki eski V5.33 notları geçmişe aittir.

# S.b Editör V5.33 — Kaynak video inceleme ve mimari

**Yeni kullanım ve sınırlar:** `V5_33_DEGISIKLIKLER.md`. Sağdaki Kill inceleme panelinde tüm dışarıda kalan kaynak videolar listelenir. 720p efektli önizleme varsayılandır; 360p hızlı seçilebilir.

- Kill rozeti otomatik montajda varsayılan kapalıdır. Eski projede Otomatik montaj → KILL yazılarını kaldır (aktif sekme) ile kaldırılabilir; önceden dışa aktarılmış MP4 yeniden üretilmelidir. İsteğe bağlı rozet, sihirbazdan açılabilir.
- OTO sonucu sağdaki Kill inceleme sekmesinde gözlenen sayı değişimleri ve fotoğrafları gösterilir. Satır seçince neden, kaynak zamanı ve montajda olup olmadığı görünür. Kaynakta izle mevcut monitörü kullanır. Montaja ekle ancak OTO uygulandıktan sonra kullanılabilir; eklenen aralık kaynak sınırında kalır, mevcut aralıkları çoğaltmaz. Belirsiz gözlemler manuel onay gerektirir. Montaj değişiklikleri geri alınabilir. Tamamen okunamayan kill olayları tespit edilmiş gibi gösterilmez. Görünür satır fotoğrafları sırayla arka planda hazırlanır. OCR notları en çok 2000 satırdır.
- Yeni ayarlarda sayaç sıfırdan başlamak zorunda değildir; önceki kaydedilmiş kullanıcı tercihi korunur. İlk okunan sayı referanstır, tek başına kill değildir. Kısa ve doğrulanmamış artışlar da rapora girer. Yatay süre sınırı 0 olduğunda doğrulanmış kill'ler korunur. Shorts ayrı bütçesinden elenen olaylar raporda gösterilir.
- Güvenli OTO yedeği varsayılan: kill bulunmazsa güvenilir ölüm şablonları, sessiz/hareketsiz uçlar ve renk/ses görevleri değerlendirilir. Sahte kill üretilmez. Kaynakta düzenleme gerekmiyorsa video kesilmeyebilir.
- Yeni kalite varsayılanı CRF 16, OTO'da otomatik kodlayıcı yerine CPU H.264 medium (isteğe bağlı NVENC seçilebilir), Lanczos ölçeklendirme, 256 kbps AAC; kaynak FPS profil sınırları korunur. Yüksek çözünürlüklü 16:9 kaynak otomatik olarak 1080p'ye düşürülmez. Daha büyük çıktı ve daha uzun kodlama mümkündür. Kaybolmuş görüntü detayları geri getirilemez; 360p/720p proxy nihai MP4 değildir. Akıcı Oyun modunda gereksiz stil renk efekti zorlanmaz.
- Gerçek Windows GUI/GPU ve kullanıcının oyun kaydı burada doğrulanmamıştır. Fotoğraf paneli ve fare etkileşimleri kaynak kod olarak eklendi. Testler sentetik/çekirdek ve FFmpeg üzerindedir.


## V5.32.1 — çoklu ve maskeli ölüm/izleme/killcam şablonları
- Orijinal videoda sabit ölüm/izleme/killcam yazısının en az bir saniye göründüğü ana git. Otomatik Montaj → Ölüm / izleme / killcam şablonu ekle. Türü seç, yazıyı çevrele ve kenarlarda az boşluk bırak. Her oyun profiline toplam 9 şablon kaydedilebilir. Aynı türden farklı görünümler de eklenebilir. Eski tek şablon otomatik okunur.
- Seçilen andan başlayarak 4 FPS ile en fazla 4 kare örneklenir. İlk kareyle yeterince benzer olanlar küçük konum farkları giderilerek hizalanır. Kararlı, yüksek kontrastlı yönlü kenarlar üzerinden maskeli medyan şablon oluşturulur. Uygun başka kare yoksa tek kare kullanılabilir. Sonuçta kaç kare kullanıldığı üst bildirimde gösterilir.
- Tarama 4 FPS. 112×56 boyutuna ölçeklenmiş alanda ±3 piksel konum toleransı; en az 3 ardışık örnek, maskeli benzerlik ≥0,88 ve yön/kontrast uyum oranı ≥%76 gerekir. Bu skor eski 0,93 eşiğiyle doğrudan karşılaştırılamaz. HUD ölçeği, dil, büyük konum değişimleri ve çok karmaşık arka planlarda yeniden kalibrasyon gerekebilir.
- Bütün kayıtlı bölgeler tek FFmpeg video çözümleme geçişinde taranır; çok şablonun karşılaştırma maliyeti yine artar. Tür ve zaman aralıkları raporlanır. Örtüşen aralıklar birleştirilir. OTO görevlerinden ölüm filtresi kapatılabilir. Otomatik Montaj menüsünde tek şablonu kaldırma ve tümünü devre dışı bırakma bulunur.
- Doğrulanmış kill çevresinde ±350 ms güvenlik payı korunur. Hiçbir klip kalmayacaksa mevcut taslak korunur. Şablon yoksa ya da tarama başarısızsa görüntü tahminle silinmez. Orijinal video dosyası korunur.
- V5.32 OCR doğrulaması değişmedi: bir veya iki eksik örnek, iki yanındaki aynı OCR sonucu ve güçlü görüntü benzerliği varsa tamamlanır. Tesseract katı modda gereklidir.
- Yeni testler değişken yapay arka plan, gürültü, ±3 piksel kayma, farklı yazıların reddi, eski kayıt uyumu ve FFmpeg ile iki farklı bölgede çoklu şablon taramasını kapsar. Gerçek PUBG kaydı, Windows GUI ve GPU doğrulaması yapılmadı; bu bir eğitilmiş ölüm sınıflandırıcısı değildir. Oynatma motoru değişmedi.

## Başlangıç
1. Windows'ta ZIP'i yeni bir klasöre çıkar. İlk kurulum için `KUR.bat`, sonra `BASLAT.bat`. Python 3.10+, FFmpeg, PySide6 ve doğrulanmış kill için Tesseract gereklidir. Bunlar ZIP'e gömülü değildir.
2. Videoyu aç/sürükle. Kendi kill sayacını gösteren kareye gel; OTO Montaj için alanı ilk kez seç. Sayaç konumu oyun profiliyle saklanır. V5.29 doğrulaması (üç tutarlı okuma, +1 artış, sıfırlama ve yanlış sıçrama kontrolü) korunur.
3. **OTOMATİK MONTAJ**: Önce analiz, sonra 6 görev grubu ve 42 işlem/denetim. Kırmızı aralıklar çıkarılacak görüntüleri, OTO şeridi geçici taslağı, renkli imleçler görevleri gösterir. Kesim grupları kaynak monitörüne konumlanır. Gerçek Windows dekoder hızına göre bazı kareler atlanabilir; imleçler gerçek işletim sistemi faresini hareket ettirmez.
4. Görev imlecine ya da üstteki **OTO görevleri** düğmesine tıkla. Grubu veya tek tek görevleri kapat/aç, ayrıntıda işlem sonucunu gör. Değişiklikler eldeki analizden yeniden hesaplanır; tarama tekrar edilmez. Duraklat/Devam sadece analiz sonrası görev uygulama animasyonunu kontrol eder; tarama için genel İptal kullanılabilir. Taslak düğmesi mevcut monitörde kesilmemiş kaynak aralıklarını sırayla oynatır; ayrıca Kalan/Silinen bölüm seçilebilir. Taslak gerçek efekt renderı değildir.
5. **Montajı Uygula**: Tek onayla ana zaman çizelgesine aktar. Orijinal video dosyası silinmez. Görevler tamamlandıkça yerel uygulama veri klasörüne `oto_gorevleri.json` yazılır (son çalışmanın taslak ve karar raporu, otomatik çökme sonrası devam dosyası değildir); projeyi Ctrl+S ile ayrıca kaydet. Uygulama öncesi iptal kaynak kurguyu korur.
6. **Shorts üret**: Yatay kurgu tamamlandıktan sonra bağımsız bir 9:16 olay seçimi yapılır. Yatay ve dikey sekmelerde düzenlemeler ayrıdır. Shorts oluşturma düğmesi bağımsız kesim ve dikey profil seçimini zorunlu etkinleştirir; diğer görev tercihlerini kullanır. Shorts raporu `oto_gorevleri_short.json` dosyasına yazılır. Ayrı bir video oynatıcı penceresi açılmaz. MP4 Dışa Aktar seçili sekmeyi kullanır; her iki MP4'ü almak için iki sekmede ayrı dışa aktar.

### Önemli sınırlar
- 42 görev, 42 tamamen yeni bağımsız yapay zekâ özelliği değildir. 6 rol altında uygulanan kurallı düzenleme ve güvenlik kontrolleridir. Girdi sinyalleri hareket, renk, ışık, ses, müzik vuruşları ve OCR olaylarıdır. Video anlamı ve konuşma semantik olarak tanınmaz. Kalibre edilmiş ölüm/izleme şablonuna benzeyen sabit HUD aralıkları çıkarılabilir; tanınmayan ekranlar veya kill koruma aralığına denk gelen ölüm görüntüleri kalabilir.
- Varsayılan Akıcı Oyun: 1×, aksiyon sırasında düz kesim; sakin sahnelere kısa fade/dissolve. Kısa vurgu için Akıcı Oyun kapatılabilir. Koyu veya soluk sahnelerde ölçülü renk düzeltmesi. Kullanıcı kendi efekt ve geçişini sonradan değiştirebilir.
- Kullanıcıya ait yerel müzik klasörü yoksa oyun sesi korunur. Hazır telifli şarkı indirilmez. Ses normalizasyonu, SFX ve ducking gerçek MP4 çıktısında uygulanır.
- Canlı taslak kaynak aralıklarının oynatımıdır. Renk önizlemesi yaklaşık, gerçek geçişler ve ses tasarımı isteğe bağlı efektli proxy veya MP4'te görünür. GPU, Windows grafik arayüzü ve gerçek oyun kayıtları bu ortamda doğrulanmadı. Dosya kaynak kod paketidir, EXE değildir.
- Bir görevi kapatmak o işlemi atlar; yapısal güvenlik kontrolleri daima çalışır. Kurguyu tamamen kapatmak mevcut klip sırasını korur. Analiz bittikten sonra klipleri veya dışa aktarma/ses ayarlarını elle değiştirirsen OTO, eski taslağın yanlışlıkla uygulanmasını engeller.

Ayrıntılı görev listesi `OTO_GOREVLERI.md`; eski özelliklerin kurulum ve kullanım bilgisi aşağıdadır.

---


## Windows kurulumu
ZIP'i ayrı klasöre tamamen çıkar. Python 3.10 ve FFmpeg/FFprobe 7.x (libx264, xfade, zscale, tonemap, libass, FFV1 içeren build) gerekir. `KUR.bat` PySide6, Pillow ve NumPy kurar. `BASLAT.bat` ile aç. Alternatif: `py -3.10 run_studio.py`. Tesseract OCR 5 + eng dil verisi varsayılan doğrulanmış kill modu için gereklidir; yalnızca aday olay modunda isteğe bağlıdır. Bu ZIP Windows EXE veya harici FFmpeg/Tesseract/model dosyalarını içermez.

## 1. Oto montaj
- Videoyu aç veya sürükle, sağ üstteki Otomatik Montaj'a bas. Varsayılan doğrulanmış kill modunda kayıtlı sayaç alanı gerekir; ilk seçimde videoda sayaç görünür olmalıdır. Oyun profili ve stil dişli düğmesinden ayarlanır; tercihler kalıcıdır. PUBG, Fortnite, Valorant, CS2, COD, Free Fire ve Genel profilleri için kullanıcıya ait ayrı ses şablonu klasörleri ve ayrı OCR kalibrasyonları vardır. Bu profiller hazır oyun HUD koordinatları ya da eğitilmiş oyun tanıma modelleri **değildir**. OCR istiyorsan Otomatik montaj > Sayaç alanını değiştir ile bir kez ayarla.
- İsteğe bağlı ses eşleştirme: `%USERPROFILE%\SBEditor\sound_templates\PUBG` gibi oyun adına uygun klasöre, kullanım hakkın olan 0,2–2 saniyelik özgün olay örneği WAV/MP3/FLAC/OGG koy. `Genel` klasörü tüm profillere eklenir. En fazla 12 örnek, 8 kHz ses spektrumu benzerliği üzerinden taranır. Aday olaylar doğrulanmış kill diye etiketlenmez. OCR işlem hatasında eksik sonuç uygulanmaz. Gerçek oyun ses şablonları dağıtılmamaktadır.
- Görüntü hareketi, ışık, renk, ses, ses şablonları ve varsa sayaç artışı kullanılır. Shorts olay pencereleri 0–100 puanla sıralanır (semantik headshot/clutch tanıma değil). OCR sayacı üç tutarlı okumayla doğrular; kısa ve uzun HUD kayıpları referansı sıfırlamaz. Güvenilir olay bulunamazsa güvenli yedek mod çalışır; kapalıysa montaj korunur.
- Sihirbaz: Hızlı Kill / Sinematik / Ritimli; kill çevresi, sessizlik, yatay süre üst sınırı (0 = olaylara göre), Shorts süre hedefi (15–180 sn), SFX, kademeli hız değişimi. Süre hedefi garanti değil; motor zayıf anlarla doldurmak yerine kısa kalabilir. Shorts hedefinden 2 sn güvenlik payı ayrılır.
- Yerel müzik klasörünü sihirbazdan bir kez seç. Yalnızca kendi kullanım hakkın olan parçaları koy. Mevcut A2 boşsa stilin BPM hedefine en yakın aday, örneklenen başlangıç enerjisi/vuruşlarıyla seçilir. Beat tahmini normalleştirilmiş eşik kullanır. Parça biterse tekrarlanmaz. Akıcı oyun kapalıyken Ritimli stil uygun kesim uçlarını ritme yaklaştırır. İnternetten müzik indirilmez.
- Sonuç önce yeşil öneri şeridi ve kırmızı kaldırılacak bölgelerde gösterilir. Montajı Uygula ile kabul edilir. OTO onayına kadar müzik ve montaj değiştirilmez. Onay sonrası A2, SFX, normalizasyon ve ducking seçenekleri uygulanır. Kaynak dosya korunur.

## 2. Ses ve görüntü
- İsteğe bağlı KILL rozeti ve kısa özgün kill/impact/whoosh SFX, doğrulanmış sayaç artışları ve uygun geçişlerle zamanlanır; yüksek güvenli ses adayı impact alabilir ancak kill rozeti almaz. `sfx/` içinde örnek WAV'lar var. Kendi WAV'larını `%USERPROFILE%\SBEditor\sfx\` klasöründe `kill.wav`, `impact.wav`, `whoosh.wav` olarak 16 kHz mono PCM 16 bit biçiminde kullanabilirsin. SFX MP4 ve efektli proxy'de duyulur; canlı kaynak oynatıcıda duyulmaz. Çok yakın olaylarda efekt aralığı sınırlanır. Bir klipte yalnız bir ana olay rozeti bulunabilir.
- Müzik ducking oyun sesine ve olay zamanına göre uygulanır. -14 LUFS varsayılan, -16/-18 seçilebilir; tek geçişli loudnorm yaklaşık hedefler. Gürültü azaltma/kompresör isteğe bağlıdır, ayrı mikrofon kanalı izolasyonu değildir. V1 video, A1 oyun sesi, A2 tek müzik dosyası. Klip taşıma, ses aralığı ayırma, müzik sürükleme ve kırpma korunur.
- Akıcı oyun kapatılırsa Sinematik stil uygun kill anında kademeli 0.90/0.72/0.82/0.95× hız; gerçek kesintisiz hız eğrisi değil. Dışa aktarım ayarlarında isteğe bağlı hareket interpolasyonu (yavaş). Renk katmanı ve olay vurgusu birlikte işlenebilir. Mevcut 20 geçiş ve flash/punch/RGB/titreme/vinyet korunur. Akıcı oyun varsayılan: yoğun sahnelerde normal hız ve düz kesim, sakin bağlantılarda en çok 200 ms fade. Geçişi sağ tıkla değiştir veya kaldır.
- Zoom 2× örnekleme sonrası merkezden, klip süresine bağlı çalışır. LUT: MP4 ayarlarında `.cube` seç. Dikey kadraj seçenekleri: bulanık arka plan (HUD korunur), merkez kırpma, klip başına hareket ağırlıklı kadraj. Sonuncusu oyuncu/nesne takibi değildir ve HUD'u kesebilir; güvenli varsayılan bulanık arka plandır.
- YouTube ve Shorts iki bağımsız sayfadır. Shorts üret aynı analizden ayrı kurgu oluşturur. Alt+teker zoom, Ctrl+teker kanal yüksekliği, normal teker yatay gezinme. Canlı önizleme yaklaşık; Otomatik montaj menüsündeki Efektli düşük çözünürlük önizlemesi gerçek FFmpeg grafiğiyle 640×360 veya 360×640 proxy üretir. OTO onayından sonra varsayılan olarak arka planda hazırlanır; ayarlardan kapatılabilir. Hazır olunca Oynat veya Montaj Önizlemesi ile kullanılır. Proxy intro/outro içermez, düşük çözünürlük/FPS nedeniyle nihai çıktı ile piksel piksel aynı değildir.

## 3. Dışa aktarma ve altyazı
- MP4 Dışa Aktar: kaynak, YouTube 1080p/1440p/4K, Shorts/TikTok/Reels 1080×1920. Profillerde kaynak nominal FPS korunur (platform ve proxy profillerinde en çok 60). Kesirli 30000/1001 korunur. CRF 18/preset medium, CPU H.264; NVENC auto GPU yoksa CPU'ya geri döner. CRF 14–28 değiştirilebilir. Tek kayıplı video kodlaması; 8'den fazla klipte (grup ayarına göre daha az olabilir) FFV1/PCM kayıpsız ara gruplar oluşturulur. Bu, yüksek çözünürlük ve uzun kayıt için büyük geçici disk alanı ve zaman gerektirebilir. Çıktıya BT.709 SDR etiketi eklenir. PQ/HLG etiketli HDR için zscale/tonemap; etiketsiz HDR otomatik belirlenemez.
- Açılış/kapanış isteğe bağlı animasyon ve video üstü metin, SRT/ASS altyazı, LUT, SFX, müzik ve normalizasyon tek final grafiğe bağlı. Altyazı zamanları **montajın** zaman eksenine ait olmalıdır; intro otomatik eklenmeden önceki montaj başlangıcı 0 kabul edilir. Yatay ve dikey farklı kurgu olduğundan altyazı ayrı hazırlanmalı. Font gömülü değildir, sistemdeki Türkçe destekli font kullanılır.
- İsteğe bağlı Whisper: `py -3.10 -m pip install -r requirements-whisper.txt`. Kendin edindiğin yerel faster-whisper model klasörünü kullan. Önce seçili kurgu için intro/outro kapalı MP4 veya proxy üret, sonra `py -3.10 ALTYAZI_OLUSTUR.py "montaj.mp4" "montaj.srt" --model "C:\modeller\whisper-small"`. Sonra MP4 ayarlarından SRT'yi seç. Varsayılan dil Türkçe; konuşma tespiti (VAD) kullanır. Bu ayrı komut satırı aşamasıdır, bir tık OTO içine entegre değildir; model ağırlıkları ve Whisper kurulumu ZIP'e dahil değildir. Kelime vurgulu dinamik altyazı henüz yoktur.
- Otomatik montaj > Thumbnail ve yayın taslağı üret: analizde en yüksek hareket/ses puanlı klipten kare alıp JPG ve başlık/açıklama/etiket TXT taslağı üretir. Yükleme yapmaz. Yayından önce telif, sayı ve içerik doğruluğunu kontrol et.

## 4. EXE ve test
Windows PowerShell'de `powershell -ExecutionPolicy Bypass -File .\BUILD_WINDOWS_EXE.ps1 -InstallPyInstaller -IncludeFFmpeg` (FFmpeg/FFprobe C:\ffmpeg\bin konumunda olmalı). Çıktı `dist\SBEditor\SBEditor.exe` ve beraberindeki dosyalardır. Bu betik Windows'ta çalıştırılmadı. Dağıtımdan önce kullanılan FFmpeg derlemesinin lisans koşullarını kontrol et. Tesseract ve Whisper ayrı kurulur. Bu proje Windows EXE içermez.

Test sonuçları TEST_SONUCLARI.txt dosyasındadır; `py -3.10 -m pip install pytest` ve `py -3.10 -m pytest -q` ile tekrar et. Gerçek FFmpeg sentetik video/ses dosyalarında HDR→SDR, BT.709, kesirli FPS, geçişler, yatay/dikey, müzik, SFX, LUT, SRT, proxy, hız ve kaynak güvenliği test edildi. Windows arayüzü, NVENC, gerçek oyun kayıtları, Whisper tanıma kalitesi, uzun kayıt performansı ve otomatik müzik seçiminin gerçek içerikte isabeti doğrulanmadı. Her oyun için hazır HUD/killfeed/killcam, gerçek olay sınıflandırıcı, canlı tam efekt motoru, sürekli hız eğrisi, gerçek nesne takibi, otomatik kelime altyazısı, bağımsız mikrofon ve çoklu A2/A3 henüz yok. Bu bir kurallı yerel editör, insan düzeyi yapay zekâ değildir.

## V5.28: akıcılık
- OTO sihirbazında Akıcı oyun varsayılan olarak açık. Birbirine yakın olay pencereleri daha sık birleşir; otomatik hız rampası ve yoğun vurgu efektleri kapalıdır. Sakin bağlantılarda kısa fade korunabilir.
- Önceki projede Otomatik montaj > Mevcut montajı akıcı yap: kesim aralıklarını değiştirmeden hız 1×, ağır efektleri kaldırma ve geçişleri hafifletme. Ctrl+Z geri alır. Elle eklenen hareket efektleri de kaldırılır.
- Canlı monitör artık eski kareyi dondurarak geçiş taklidi yapmaz. Bitişik kaynak klipler arasında tekrar konumlanmaz; ayrı kaynak zamanları arasında dekoderin seek gecikmesi hâlâ olabilir. Canlı oynatma kesimleri gösterir; gerçek geçişler dışa aktarmada ve isteğe bağlı efektli proxy'de görülür. Proxy kaynak FPS'ini 60'a kadar korur.
- Windows oynatma akıcılığı ve gerçek oyun kaydı burada doğrulanmadı. Sentetik kare hareketi testi gerçek MP4 üzerindedir.

## V5.29: doğrulanmış kill ve inceleme
- Varsayılan: yalnızca OCR ile doğrulanan +1 artışlar. Ses ve hareket tek başına yeni klip oluşturmaz. Ölüm tespiti yapan eğitilmiş model yoktur; kill penceresine denk gelen ölüm görüntüsü hâlâ dahil olabilir.
- Başlangıçta 0 görülmesi beklenir. Kayıt maç ortasında başlıyorsa dişli > Sayaç 0 ile başlamalı seçeneğini kapat. Birden fazla maç için ayrı sıfırlama seçeneği vardır (3 sn sabit 0).
- Her HUD sayısı üç tutarlı okumayla kabul edilir. Geçici düşük değer ve HUD yokluğu referansı silmez. +2 veya daha büyük sıçrama 12 tutarlı okuma sonrasında yalnız yeni referans olur, kill olarak kabul edilmez; raporda belirsiz gösterilir. Bu nedenle OCR kaçırılan olayları garantiyle kurtaramaz.
- OCR 8 fps, 64 karelik toplu okuma; yalnız okunamayan görüntüler kontrast/alternatif PSM ile ikinci kez denenir. Tam aynı kareler yeniden okutulmaz. Aday mod kapalıyken ses şablonu eşleştirmesi atlanır; kill bulunmazsa bağlam analizi de yapılmaz. İkinci OCR denemesi bazı kayıtlarda süreyi artırabilir.
- Sol panel > Tarama / montaj raporu: OCR okunabilirlik oranı, kabul/düşüş/sıçrama zamanları, kaç olayın montajda kaldığı, klip planı. Olayı seçip Kaynakta göster ile kontrol et; rapor montajı uygulamadan önce de erişilir. Sarı noktalar kaynak olaylarını gösterir.
- Kesin modda kill öncesi/sonrası kullanıcı ayarına göre korunur; yalnız çakışan aralıklar birleşir. Shorts bütçesi veya seçilmiş yatay süre sınırı olayları dışarıda bırakabilir, raporda gösterilir. Yatayda süre sınırı 0 bırakılırsa bütün doğrulanmış olayların korunması hedeflenir.
- Kesin mod kusursuz kill/ölüm sınıflandırıcısı değildir. HUD seçimi yanlışsa, kalıcı yanlış OCR varsa veya sayaç görünmeden değişirse hata/eksik oluşabilir. Kullanıcıya ait gerçek video ve Windows arayüzü test edilmedi.

## V5.31 — hassas kurgu ve akıcı oynatma
- 41 görev: 8 ek hassas karar/denetim. Kesim sınırı yalnız güvenli kill penceresi içinde ve belirgin hareket/ses düşüşü varsa ayarlanır. Değişken ışık, kısa klip, geçiş çevresi, güçlü ses, SFX yoğunluğu, olay kapsamı ve tempo ayrı denetlenir.
- Uygula sonrası 640×360 (yatay) veya 360×640 (Shorts) efektli proxy otomatik hazırlanır; kaynak FPS en çok 60. Hızlı H.264 kodlama yalnız proxy içindir. Tam kalite MP4 motoru değiştirilmedi. Hazır olana kadar canlı kaynak önizlemesi kullanılabilir; o oynatımda ayrı kaynak konumları arasında gecikme olabilir. Proxy hazır olunca yeniden Oynat veya Montaj Önizlemesi'ne bas; oynatım ortasında otomatik kesinti yapılmaz. İptal düğmesi proxy üretimini durdurur. Kurgu değişirse eski proxy geçersiz olur. Büyük montajlarda disk/CPU yükü ve hazırlık süresi vardır; diğer dışa aktarma ve sekme işlemleri proxy bitene veya iptal edilene kadar bekler.
- Proxy zaman konumu geçiş örtüşmeleri ve kare hızıyla eşlenir. Oynatım çıktısının süresi, örtüşmeler nedeniyle ham klip toplamından kısa olabilir.
- Görüntü analizi NumPy ile vektörleştirildi; görev animasyonu 35 ms ve kesim grubu 85 ms. OCR algoritması ve doğrulama eşikleri değiştirilmedi. Tam video taramasının hızı kaynak, CPU ve diskle değişir.
- Gerçek Windows GUI, kullanıcı kaydı ve uzun video performansı doğrulanmadı.
