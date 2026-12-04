# Güvenlik Politikası

Bir güvenlik açığı bulduysanız lütfen **herkese açık issue açmayın**. Bunun yerine
GitHub'daki *Security → Report a vulnerability* bölümünü kullanın.
Bildirimlere birkaç iş günü içinde yanıt vermeyi hedefliyoruz.

## Mevcut korumalar

| Konu | Önlem |
|---|---|
| Parolalar | `werkzeug` ile hash'lenir, düz metin saklanmaz |
| SQL enjeksiyonu | Tüm sorgular parametrelidir; sıralama beyaz listeyle seçilir |
| CSRF | Tüm POST isteklerinde oturuma bağlı belirteç doğrulanır |
| Yetkilendirme | Her ekip/görev isteğinde sunucuda üyelik kontrolü (403) |
| Oturum çerezi | `HttpOnly`, `SameSite=Lax`, isteğe bağlı `Secure` |
| Kaba kuvvet | Giriş denemeleri (IP + e-posta) başına 5 dakikada 5 deneme |
| Açık yönlendirme | `next` yalnızca `/teams/...` yollarını kabul eder |
| Başlıklar | `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy` |

## Bilinen sınırlar

- Giriş hız sınırı bellek içidir (tek süreç). Çok süreçli üretimde Redis gibi paylaşımlı bir depo gerekir.
- Henüz `Content-Security-Policy` başlığı yoktur (şablonlarda satır içi betik/stil var).
- E-posta doğrulaması ve parola sıfırlama yoktur.
