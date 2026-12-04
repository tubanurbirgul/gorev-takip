# Mimari

## Genel bakış

```mermaid
flowchart LR
    B[Tarayıcı<br/>Jinja HTML + vanilla JS] -->|form / fetch + CSRF| F[Flask app.py]
    F -->|parametreli SQL| D[(SQLite)]
    F --> T[Jinja şablonları]
```

Sunucu tarafında çizilen sayfalar (Jinja) üzerine ince bir JavaScript katmanı biner:
sürükle-bırak Kanban, yan görev paneli, hızlı ekleme ve klavye kısayolları.
Ön yüzde framework ve derleme adımı yoktur.

## Veri modeli

```mermaid
erDiagram
    users ||--o{ team_members : "üyedir"
    teams ||--o{ team_members : "içerir"
    teams ||--o{ projects : "sahiptir"
    projects ||--o{ tasks : "içerir"
    users ||--o{ tasks : "atanır / oluşturur"
    tasks ||--o{ comments : "sahiptir"
    teams ||--o{ activities : "kaydeder"
```

## Tasarım kararları

| Karar | Gerekçe |
|---|---|
| **SQLite** | Kurulumsuz, tek dosya; bu ölçek için yeterli. `PRAGMA foreign_keys=ON` ile bütünlük korunur. |
| **İstek başına tek bağlantı** (`db.py`, `flask.g`) | Bağlantı sızıntısı olmaz; `teardown_appcontext` ile kapanır. |
| **Yetki kontrolü sunucuda** (`require_member`) | Arayüzde bir şeyi gizlemek yetki değildir; her ekip/görev rotası üyeliği doğrular. |
| **Etkinlik kaydı ve değişiklik aynı transaction'da** | Kayıt ile geçmiş tutarsız kalmaz. |
| **Sıralama beyaz listesi** (`SORT_OPTIONS`) | `ORDER BY` parametrelenemediği için kullanıcı girdisi SQL'e hiç girmez. |
| **CSRF: oturuma bağlı belirteç** | Form alanı + `X-CSRFToken`; JS `fetch` çağrıları belirteci otomatik ekler. |
| **Bellek içi giriş hız sınırı** | Ek altyapı gerektirmez; çok süreçli üretimde Redis'e taşınmalıdır. |
| **Docker'da tek gunicorn işçisi + iş parçacıkları** | SQLite'ın tek yazıcı modeline uyumlu. |

## Sonraki adımlar

`app.py` rotaları Blueprint'lere (`auth`, `teams`, `tasks`) bölmek ve bir uygulama fabrikası
(`create_app`) eklemek test izolasyonunu daha da kolaylaştırır.
