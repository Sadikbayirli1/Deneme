# S.b Editör V5.33 — Kaynak inceleme ve mimari

## Kullanım
1. OTO montajı çalıştır, taslağı uygula. Sağdaki Kill inceleme sekmesi varsayılan olarak **Tüm dışarıda kalan videolar** görünümünü açar. Bu liste, kaynak süresinden kullanılan kliplerin aralıklarının çıkarılmasıyla hesaplanır. OCR hiçbir şey görmese bile dışarıda kalan görüntüler listelenir. Uzun aralıklar en fazla 20 saniyelik inceleme parçalarına ayrılır.
2. Bir satırı seç: kaynak zamanı, süre, fotoğraf ve kayıtlı çıkarma gerekçesi. **Bölümü izle** veya çift tık mevcut monitörde kaynak bölümünü oynatır ve bitişte durur. **Montajı izle** ile normal kurguna dön. Bu işlem kaynak videoyu değiştirmez. Kaydedilmemiş/önceki manuel kesimlerin nedeni bilinmiyorsa açıkça belirtilir.
3. Ctrl/Shift ile çoklu satır seç, **Montaja ekle** ile seçilen kaynak parçalarını geri getir (OTO onayı sonrasında). Mevcut görüntüler tekrarlanmaz; 100 ms'den kısa ek parçalar model sınırı nedeniyle ayrı klip yapılamaz. Ctrl+Z tek düzenleme işlemini geri alır. **İncelemede reddet** satırları oturumluk reddedilenler filtresine taşır; öğrenilmiş kill modeli değildir ve mevcut kurgudan klip silmez. Reddetmeyi geri alabilirsin.
4. Otomatik Montaj menüsü: 360p hızlı veya 720p kaliteli efektli önizleme. Ayar sihirbazında kalıcı seçim. OTO uygulanınca seçilen kurgu aralıkları arka planda kodlanır. Hazırsa tek dosya izlenir, kaynak incelemesi/aktif oynatma otomatik kesilmez. Çıktıdaki intro/outro hariç tutulur; nihai dışa aktarımın tam eşdeğeri değildir. Proxy hazırlama süresi ve iptal edilebilirlik korunur.
5. Yoğunluk: Güvenli (düz kesim), Dengeli (önceki davranış), Agresif (Akıcı Oyun kapalıyken daha sık uygun vurgu ve farklı kısa geçiş). Hiçbiri olay güvenlik filtrelerini geçersiz kılmaz. Görev loglarında kategori, değişen klip/aralık sayısı ve çıktı ayarı sayısı var; rapor görevleri ayrıca işaretli.

## Mimari
`MainWindow` görev metotları `controllers/` altında Auto, Kill, Project, Export, Playback, Edit, Media mixinlerine ayrıldı. Ortak Qt state hâlâ pencerenin üzerinde; tam bağımsız state yönetimi ve genel tip dönüşümü sonraki iştir. Eski ana pencere metot adları korunur.

## Performans
Tamamlanmış katı-mod analizleri yerel uygulama veri klasöründe `analysis_cache` altında en fazla 8 kayıt olarak saklanır. Kaynak boyutu/değişiklik tarihi, OCR bölgesi, ayarlar, ölüm şablonları, müzik dosyası ve OCR aracı kimliği değişirse yeniden analiz yapılır. Otomatik müzik klasörü ve katı olmayan ses şablonu modu önbellek dışıdır. İptal/başarısız analiz kaydedilmez. İlk taramayı hızlandırdığına dair ölçüm yok. OCR/death paralelleştirme ve adaptif örnekleme bu sürümde yapılmadı.

## Sınırlar
Windows/PySide6 grafik arayüzü ve gerçek oyun kayıtları burada doğrulanmadı. 720p proxy gerçek FFmpeg çıktı testinden geçti, canlı GPU efekt motoru değildir. Oyun semantiği, eğitilmiş kill modeli, manuel onaylardan kalıcı öğrenme, yeni çoklu ses kanalları ve tam hız rampası bu sürümde yok. OTO görevleri kurallıdır. Önceki sürüm yedeğini sakla.
