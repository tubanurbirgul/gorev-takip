# Değişiklik Günlüğü

[Keep a Changelog](https://keepachangelog.com/tr/1.1.0/) biçimini ve [SemVer](https://semver.org/lang/tr/) sürümlemesini izler.

## [1.0.0]

### Eklendi
- Ekipler, roller, davet koduyla katılma
- Proje / görev yönetimi; Liste, Kanban (sürükle-bırak) ve Takvim görünümleri
- Ekip paneli, yorumlar, etkinlik geçmişi, açık/koyu tema, klavye kısayolları
- CSRF koruması, `HttpOnly`/`SameSite` oturum çerezi, giriş hız sınırı, güvenlik başlıkları
- `/healthz` sağlık kontrolü, Dockerfile, docker-compose
- 27 otomatik test, GitHub Actions (ruff + pytest + Docker), Dependabot

### Değişti
- Minimum parola uzunluğu 6 → 8
