# 📱 Telegram Hatırlatıcı Botu — Kurulum Rehberi

Railway.app üzerinde ücretsiz çalışan, iPhone'dan Telegram ile kullanabileceğiniz hatırlatıcı botu.

---

## 🚀 Adım Adım Kurulum

### 1. GitHub'a Yükle

1. [github.com](https://github.com) adresinde ücretsiz hesap açın
2. Sağ üstten **"New repository"** → isim verin (örn: `telegram-hatirlat`)
3. **"uploading an existing file"** linkine tıklayın
4. Bu klasördeki 4 dosyayı sürükleyin:
   - `bot.py`
   - `requirements.txt`
   - `Procfile`
   - `railway.toml`
5. **"Commit changes"** butonuna basın

---

### 2. Railway'e Bağla

1. [railway.app](https://railway.app) adresine gidin → **"Login with GitHub"**
2. **"New Project"** → **"Deploy from GitHub repo"**
3. Az önce oluşturduğunuz repo'yu seçin
4. Proje oluşturulunca soldaki menüden projeye tıklayın
5. **"Variables"** sekmesine gelin

---

### 3. Ortam Değişkenlerini Ekle

**Variables** sekmesinde **"New Variable"** ile şunları ekleyin:

| Değişken | Değer |
|---|---|
| `TELEGRAM_BOT_TOKEN` | BotFather'dan aldığınız token |
| `TIMEZONE` | `Europe/Istanbul` |
| `DB_PATH` | `/data/reminders.db` |

---

### 4. Volume (Kalıcı Depolama) Ekle

Hatırlatıcıların kaybolmaması için:

1. Railway projenizde **"Add Service"** → **"Volume"** seçin
2. Mount path olarak `/data` yazın
3. Kaydedin — bot otomatik yeniden başlar ✅

---

### 5. Botu Dene!

iPhone'da Telegram'ı açın, botunuzu bulun ve mesaj gönderin:

---

## 💬 Nasıl Kullanılır

### Hatırlatıcı Ekle (direkt yaz):

```
30 dakika sonra su iç
2 saat sonra toplantı
yarın saat 09:00 doktor randevusu
yarın toplantı
bugün 18:30 spor
saat 15:00 öğle yemeği
25.07 14:30 tatil başlıyor
1 gün sonra ödev teslim
```

### Komutlar:

| Komut | Açıklama |
|---|---|
| `/liste` | Bekleyen hatırlatıcıları göster |
| `/sil` | Hatırlatıcı sil (buton menüsü çıkar) |
| `/yardim` | Yardım menüsü |

---

## ❓ Sık Sorulan Sorular

**Bot cevap vermiyor?**
→ Railway → Deployments → Logs kısmından hatayı kontrol edin.
→ `TELEGRAM_BOT_TOKEN` doğru girildiğinden emin olun.

**Hatırlatıcılar gelmiyor?**
→ Volume eklendiğinden emin olun (`/data` mount path).
→ Saat dilimi değişkeni `Europe/Istanbul` olmalı.

**Ücretsiz limit nedir?**
→ Railway'de her ay $5 kredi ücretsiz verilir. Bu bot için yıllar boyunca yeterlidir.

---

## 📁 Dosya Yapısı

```
telegram-hatirlat/
├── bot.py           ← Ana bot kodu
├── requirements.txt ← Python bağımlılıkları
├── Procfile         ← Railway başlatma komutu
└── railway.toml     ← Railway yapılandırması
```
