# Transkript Studio

Windows üzerinde ses ve video dosyalarını yerel olarak metne dönüştüren Türkçe arayüzlü masaüstü uygulaması. PySide6, faster-whisper ve CTranslate2 kullanır.

## Kullanım

1. Model Yöneticisi üzerinden modeli seçin. İlk indirme için internet gerekir.
2. Ayarlar bölümünde dili, çıktı biçimlerini ve hedef klasörü seçin.
3. Dosyaları pencereye sürükleyin ve işlem kuyruğunda **Başlat** düğmesine basın.

TXT, DOCX, SRT, VTT, JSON, CSV ve PDF çıktıları desteklenir. Türkçe kayıtlarda kelime zamanlaması açık ve sessizlik filtresi kapalıyken uzun boşluklar tekrar taranır. Olası hatalar ve uzun boşluklar için ek bir kontrol dosyası oluşturulabilir. Özellikle şarkıları, özel adları ve üst üste konuşmaları yayın öncesi dinleyerek doğrulayın.

## Windows üzerinde geliştirme

Windows 10 veya 11 x64, Python 3.11 ve pip gerekir. Proje kökünde PowerShell ile çalıştırın.

~~~powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m app.main
~~~

## Test ve paketleme

~~~powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m pip install pyinstaller==6.22.3
.\build.ps1
~~~

Bazı testler Windows ses sentezi ve yerel model gerektirir. Kurulum için .NET Framework 4.x C# derleyicisi kullanılır. Çıktı dosyası TranskriptStudio-Kurulum.exe olur.

## Gizlilik ve lisans

Ayarlar, kuyruk geçmişi, metinler ve modeller kullanıcı profilindeki %APPDATA%\TranskriptStudio altında tutulabilir. Hata bildirirken kişisel dosya yollarını ve konuşmaları kaldırın.

Proje kodu MIT lisanslıdır. Üçüncü taraf bileşenlerin, simgelerin ve model ağırlıklarının kendi lisansları geçerlidir. İkili paket dağıtmadan önce ilgili lisansları ve bildirimleri kontrol edin.
