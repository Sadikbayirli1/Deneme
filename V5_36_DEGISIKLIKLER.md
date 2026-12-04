# V5.36 — Güvenli OTO seçim ve ölüm önceliği

## Kurallar
- Sadece OCR tarafından doğrulanan +1 artış kill olarak kabul edilir. OCR ve ölüm şablonu algılama çekirdekleri değiştirilmemiştir.
- Yeni `use_candidates` onayı açıkça True olmalıdır. Eski `strict_kills=False` veya `protect_candidates=True` ayarları bunu açmaz. Aday: aynı 250 ms örneğinde hareket >= 0.12 ve ses RMS >= 0.30, ayrıca her ikisi kendi medyanının en az 1.8 katı. Yerel ses şablonu varsa ±350 ms içinde >=0.88 eşleşme zorunludur. Ölüm aralığındaki aday kabul edilmez. Bunlar kill değil, yalnızca adaydır. Eşikler gerçek PUBG verisiyle kalibre edilmemiştir.
- Kill yoksa, aday seçimi de yoksa, mevcut klip aralıkları ve sırası korunur. İsteğe bağlı renk/ses ayarları devam edebilir. Kalibre edilmiş ölüm eşleşmesi varsa, OCR olmadan da kesilebilir. Ölüm taraması artık OCR sonucu boş olduğunda atlanmaz; başarısız tarama raporlanır. Bütün görüntü ölüm olarak eşleşir ve kurgu boş kalacaksa orijinal taslak korunur.
- Yatay kurgu: doğrulanmış olay varsa yalnızca ses RMS ve hareketi birlikte düşük olan en az 2 saniyelik, tam örneklenmiş aralıklar kısaltılır. Ses eşiği en fazla 0.025, hareket eşiği 0.012. İç kesim kenarlarında 0.5 sn tampon bulunur. Eksik örnek, hareketli veya sesli görüntü korunur; bunlar otomatik kill olarak etiketlenmez. Ölüm şablonu eşleşen alanlar sessizlik aşamasından muaf tutulur, ölüm görevinde ele alınır. Süre hedefi yatayda güvenlikten üstün değildir.
- Kill öncesi 2.5 sn, sonrası 3.5 sn varsayılan; önceki tam varsayılan (1.5/2) yeni tercih kaydedilmemişse yükseltilir. Kullanıcının farklı değerleri korunur; en az ±350 ms. Önceki yüksek ses örneği gerekiyorsa iki saniyeye kadar ek bağlam korur. Ölüm filtresi kill çevresindeki ±350 ms'yi korur; bu sınır dışındaki eşleşen ölüm görüntüsü çıkarılır. Hassas kesim ve ritim görevleri artık kanıtlı sessiz ve hareketsiz, koruma penceresi dışı uçları kısaltabilir.
- Shorts hedefi ayrı: bütün olay pencereleri puanlanır, bütçeye sığmayanlar açıkça raporlanır. Bir pencerenin ortasından kesilmez. Hiçbiri sığmıyorsa kaynak korunabilir ve hedef aşılabilir. Yatay ve dikey kurgu bağımsız kalır.
- OTO raporunda doğrulanmış kill kapsamı, ölüm eşleşme ve gerçek çıkarma sayısı/süresi, aday fallback kullanımı ve dışarıda kalan aralık gerekçeleri var. Eski sağ inceleme panelinden görüntüler oynatılıp geri eklenebilir. Her şeyi tespit etme garantisi yoktur.
- Önceden kaydedilmiş analiz önbelleği yeni anahtar sürümüyle tekrar taranır. Oyun şablonu bulunan aday modunda önbellek kullanılmaz (klasör içeriği değişebilir).

## Kullanım
1. ZIP'i ayrı klasöre çıkar ve BASLAT.bat çalıştır. Bağımlılıklar eksikse önce KUR.bat.
2. Sayaç ve ölüm/izleme/killcam şablonlarını kalibre et. Aday olaylar kullan seçeneğini yalnızca özellikle istiyorsan aç.
3. OTO → taslak ve rapor → Kill İnceleme → Montajı Uygula. Orijinal video korunur.

## Testler ve sınırlar
`TEST_SONUCLARI.txt` gerçek test komutu çıktısıdır. Mevcut testler yeni güvenlik sözleşmesine göre güncellendi; OCR, ölüm şablonu ve akış politika kaynak dosyaları aynı. Yeni testler sentetik sinyaller ve gerçek FFmpeg sentetik video kullanır. Gerçek PUBG kaydı, Windows arayüzü ve donma performansı doğrulanmadı. Sessizlik/hareket ölçümü semantik olay tanıma değildir; çok sessiz vuruşların veya eşleşmeyen ölüm görüntülerinin hatasız sınıflandırılması garanti edilemez. Gürültülü fakat gereksiz görüntüler bu sürümde şüpheliyse korunur. Yeni arayüz/oynatma motoru veya model eklenmemiştir.
