# Görev Takip

[![CI](https://github.com/tubanurbirgul/gorev-takip/actions/workflows/ci.yml/badge.svg)](https://github.com/tubanurbirgul/gorev-takip/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.x-000000?logo=flask)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
[![Lisans: MIT](https://img.shields.io/badge/lisans-MIT-green.svg)](LICENSE)
![Docker](https://img.shields.io/badge/Docker-hazır-2496ED?logo=docker&logoColor=white)

**🇹🇷 Türkçe** · [🇬🇧 English](README.en.md)

Türkçe arayüzlü, **Flask + SQLite** ile yazılmış ekip görev takip uygulaması.
Liste, Kanban ve Takvim görünümleri, ekip paneli, yorumlar ve etkinlik geçmişi sunar.
Ek paket veya veritabanı sunucusu gerektirmez.

<p align="center">
  <img src="docs/screenshots/panel.png" alt="Ekip paneli" width="860">
</p>

<details>
<summary>Daha fazla ekran görüntüsü</summary>

| Koyu tema | Kanban |
|---|---|
| ![Koyu tema panel](docs/screenshots/panel-dark.png) | ![Kanban](docs/screenshots/kanban.png) |

</details>

## Özellikler

- **Ekipler ve roller:** davet koduyla katılma, yönetici / üye rolleri, ekip verisine yalnızca üyeler erişir
- **Görevler:** proje, kategori, öncelik, son tarih, durum, atanan kişi
- **Üç görünüm:** Liste, Kanban (sürükle-bırak) ve Takvim
- **Panel:** durum dağılımı, üye başına görevler, proje ilerlemesi ve **tıklanabilir istatistik kutuları**;
  *Gecikmiş* kutusuna tıklayınca gecikmiş görevler kaç gün geciktiğiyle birlikte listelenir
- **Görev detay paneli:** sağdan açılır, `?task=ID` ile bağlantı paylaşılabilir
- **Hızlı kullanım:** tek satırlık görev ekleme, filtre ve arama, silmede 5 sn **Geri al**
- **Açık ve koyu tema**, mobil uyumlu arayüz, klavye kısayolları

## Neden bu proje?

Bir görev takip aracının "yapılacaklar listesi"nden fazlası olduğunu göstermek için yazıldı:
çok kullanıcılı yetkilendirme, etkileşimli bir arayüz ve üretime hazır güvenlik pratikleri,
**sıfır ek bağımlılıkla** (yalnızca Flask + SQLite; ön yüzde framework yok).

- **Güvenlik önceliği:** CSRF belirteçleri, `HttpOnly`/`SameSite` çerez, giriş hız sınırı, her istekte sunucu tarafı üyelik kontrolü ([SECURITY.md](SECURITY.md))
- **Test edilmiş:** yetkilendirme sızıntıları (başka ekibin verisine erişim), CSRF, hız sınırı ve açık yönlendirme için testler
- **Tek komutla çalışır:** `docker compose up` ya da `make demo`
- **CI:** ruff + pytest (Python 3.10–3.13) + Docker derleme ve sağlık kontrolü

## Hızlı başlangıç

```bash
git clone https://github.com/tubanurbirgul/gorev-takip.git
cd gorev-takip

python -m venv .venv
# Windows (PowerShell):  .venv\Scripts\Activate.ps1
# macOS / Linux:         source .venv/bin/activate

pip install -r requirements.txt

cp .env.example .env      # Windows: Copy-Item .env.example .env
# .env içindeki SECRET_KEY değerini kendi anahtarınızla değiştirin:
python -c "import secrets; print(secrets.token_hex(32))"

python app.py
```

Tarayıcıda **http://127.0.0.1:5000** adresini açın. Veritabanı (`gorev_takip.db`) ilk çalıştırmada kendiliğinden oluşur.

### Docker ile

```bash
export SECRET_KEY=$(python -c "import secrets; print(secrets.token_hex(32))")
docker compose up --build        # http://localhost:8000
```

Veriler `data` biriminde saklanır. HTTPS arkasında çalıştırırken `SESSION_COOKIE_SECURE=1` verin.

### Demo verisiyle denemek

```bash
python seed_demo.py                       # demo_takip.db oluşturur (örnek ekip, proje, görev)
DATABASE_PATH=demo_takip.db python app.py # Windows PowerShell: $env:DATABASE_PATH="demo_takip.db"; python app.py
```

Giriş: `demo@example.com` / `demo1234`. Gerçek veritabanınıza dokunulmaz.

## Klavye kısayolları

| Tuş | İşlev |
|---|---|
| `C` | Yeni görev |
| `/` | Ara |
| `1` `2` `3` | Liste · Kanban · Takvim |
| `G` sonra `B` | Benim görevlerim |
| `G` sonra `T` | Bugün |
| `G` sonra `P` | Ekip paneli |
| `G` sonra `H` | Ekiplerim |
| `Esc` | Paneli / pencereyi kapat |
| `?` | Kısayol listesi |

## Proje yapısı

```
├── app.py              # Rotalar, güvenlik katmanı (CSRF, hız sınırı, başlıklar)
├── db.py               # SQLite bağlantısı
├── schema.sql          # Tablolar
├── seed_demo.py        # Demo verisi üretici
├── templates/          # Jinja şablonları (base, team, panel, my_tasks, ...)
├── static/             # style.css (CSS değişkenleri, açık+koyu tema), app.js
├── tests/              # pytest: kimlik doğrulama, güvenlik, görevler
├── docs/               # Mimari belgesi ve ekran görüntüleri
├── Dockerfile · docker-compose.yml · Makefile
└── .github/            # CI, Dependabot, issue/PR şablonları
```

Veri modeli ve tasarım kararları için: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Geliştirme

```bash
pip install -r requirements-dev.txt
make lint test      # ya da: ruff check . && pytest
make cov            # kapsama raporu
```

Katkı rehberi: [CONTRIBUTING.md](CONTRIBUTING.md)

Hata ayıklama modu için `.env` dosyasına `FLASK_DEBUG=1` ekleyin (varsayılan kapalıdır).

## Güvenlik

- Şifreler hash'lenerek saklanır; tüm SQL sorguları parametrelidir.
- **CSRF:** tüm POST isteklerinde oturuma bağlı belirteç doğrulanır (form alanı veya `X-CSRFToken` başlığı).
- **Oturum:** `HttpOnly`, `SameSite=Lax`, HTTPS'te `Secure`; 14 gün geçerli.
- **Kaba kuvvet:** (IP + e-posta) başına 5 dakikada 5 başarısız girişten sonra `429`.
- Her ekip / görev / panel isteği sunucuda üyelik kontrolünden geçer (üye değilse 403).
- Yönlendirme adresi (`next`) yalnızca `/teams/...` ile başlıyorsa kabul edilir.
- `.env` ve `*.db` dosyaları `.gitignore` ile dışarıda tutulur; **asla commit etmeyin.**
- Üretimde `app.run` yerine WSGI sunucusu (Dockerfile'da gunicorn) ve HTTPS kullanın.

Ayrıntılar ve bilinen sınırlar: [SECURITY.md](SECURITY.md)

## Yol haritası

- [x] Formlar için CSRF koruması
- [x] Oturum çerezleri için `HttpOnly` / `SameSite` / `Secure` ayarları
- [x] Giriş denemelerine hız sınırı
- [ ] `Content-Security-Policy` (satır içi betik/stillerin taşınması)
- [ ] Parola sıfırlama ve e-posta doğrulama
- [ ] Gecikmiş görevler için e-posta hatırlatması
- [ ] Rotaların Flask Blueprint'lerine bölünmesi

## Lisans

[MIT](LICENSE)
