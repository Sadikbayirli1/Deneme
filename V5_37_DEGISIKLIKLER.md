# V5.37 — Sıkı seçim ve kısa form

- V5.36 izinli aday seçimi, ölüm önceliği, ±350 ms kill koruması ve 2,5/3,5 sn varsayılan pencere korunur. Kaynak dosya yazılmaz.
- Yatayda doğrulanmış kill bulunan kaynak bölümlerinde eş zamanlı düşük hareket (<0.018; önceki 0.012) ve düşük ses (kullanıcının eşiği, en fazla 0.025 RMS) en az 2 sn sürerse kısaltılır. Sakin kenarlarda 250 ms, güçlü ateş/hareket yanında 750 ms bırakılır. Eksik veriler kesim gerekçesi değildir. Koruma pencereleri ve eşleşen ölüm bölgeleri ayrı ele alınır.
- Shorts: doğrulanmış olaylar adaylardan önce gelir. Olayın -1,5/+1 sn çevresinde eş zamanlı hareket ve sesin ortalaması (%80) ve zirvesi (%20) puanlanır. Bu puan doğrulama güveni veya semantik kill/loot tanıma değildir. Eşitlikte önceki zaman seçilir, çıktı kronolojik kalır. Bir seçim başka doğrulanmış olayın ±350 ms çevresine girerse o olayın tam penceresi de bütçeye dahil edilir. Tam pencere sığmazsa kaynak korunur.
- Olay dışlama gerekçeleri sağ inceleme panelinin mevcut rapor biçiminde puan ve süre bütçesiyle aktarılır. Ölüm çıkarma süresi benzersiz kaynak zamanına göre hesaplanır. İzinli aday sayısı ve 3–7 sn aralığındaki klip oranı raporlanır.
- OTO filtreleri, geçiş politikası, OCR, ölüm şablonu motoru ve arayüz yerleşimi değiştirilmedi. Sürüm metni güncellendi.
- Sınırlar: hareketli loot/koşma veya düşük sesli gerçek vuruşlar semantik olarak tanınmaz. Şüpheli görüntü korunur; 3–7 sn hedefi güvenlikten üstün değildir. Testler sentetik/Linux ve FFmpeg tabanlıdır, Windows ve gerçek PUBG doğrulaması yoktur.
