# İSG Uzmanları Maliyet Hesaplama Uygulaması

Bu uygulama, iş güvenliği uzmanlarının maliyet hesaplamalarını yönetmek için geliştirilmiş bir web uygulamasıdır.

## Özellikler

- İSG uzmanı ekleme ve yönetme
- Excel dosyalarından veri yükleme
- Maliyet verilerini görüntüleme ve analiz etme
- SQLite veritabanı ile veri saklama

## Kurulum

1. Gerekli paketleri yükleyin:
```bash
pip install -r requirements.txt
```

2. Uygulamayı başlatın:
```bash
streamlit run app.py
```

## Kullanım

1. "Uzman Ekle" sayfasından yeni İSG uzmanları ekleyebilirsiniz.
2. "Excel 1 Veri Yükle" ve "Excel 2 Veri Yükle" sayfalarından Excel dosyalarını yükleyebilirsiniz.
3. "Verileri Görüntüle" sayfasından tüm verileri görüntüleyebilirsiniz.

## Veritabanı Yapısı

- `uzmanlar`: İSG uzmanlarının bilgilerini içerir
- `excel1_veriler`: Birinci Excel dosyasından yüklenen verileri içerir
- `excel2_veriler`: İkinci Excel dosyasından yüklenen verileri içerir 