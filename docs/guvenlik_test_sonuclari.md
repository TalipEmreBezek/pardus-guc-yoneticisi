### Güvenlik, Sızma ve Dayanıklılık Test Sonuçları

| Test Kodu | Saldırı / Risk Vektörü | Doğrulanan Savunma Mekanizması | Sonuç |
| :--- | :--- | :--- | :---: |
| **ST-01** | Bozuk JSON Enjeksiyonu (Fuzzing) | Cokmeden guvenli varsayilana gecis | **BASARILI** |
| **ST-02** | Governor Komut Enjeksiyonu (Whitelist) | Enjeksiyon engellendi, 'schedutil' atandi | **BASARILI** |
| **ST-03** | Sinir Disi TDP Manipulasyonu (9999 W) | Donanim ust sinirina (45.0 W) kisitlandi | **BASARILI** |
| **ST-04** | Polling CPU Flood DoS (0 ms) | Alt sinir olan 200 ms degerine cekildi | **BASARILI** |
| **ST-05** | Termal Esik Devre Disi Birakma (250 C) | Donanim guvenligi geregi 95.0 C'ye cekildi | **BASARILI** |
| **ST-06** | systemd Yetki ve Bellek Sertlestirme | 6/6 izolasyon direktifi dogrulandi | **BASARILI** |
| **ST-07** | Konfigurasyon Izni & Atomik IPC Butunlugu | o-w izni ve bozulmasiz status.json dogrulandi | **BASARILI** |
