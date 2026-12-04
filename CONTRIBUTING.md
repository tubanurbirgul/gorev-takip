# Katkıda bulunma

Katkılarınız memnuniyetle karşılanır.

```bash
git clone https://github.com/tubanurbirgul/gorev-takip.git && cd gorev-takip
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
cp .env.example .env
pre-commit install   # isteğe bağlı
```

1. `main`'den bir dal açın (`feat/...`, `fix/...`).
2. Değişikliği yapın; **davranış değiştiyse test ekleyin**.
3. `make lint test` komutlarının geçtiğinden emin olun.
4. Commit mesajlarında [Conventional Commits](https://www.conventionalcommits.org/tr/) biçimini kullanın (`feat:`, `fix:`, `docs:`, `test:`, `refactor:`).
5. Pull request açın; şablondaki kontrol listesini doldurun.

## Kurallar

- Durum değiştiren her `<form method="post">` içinde `csrf_token` gizli alanı olmalı.
- SQL'e kullanıcı girdisini asla birleştirmeyin; `?` parametrelerini kullanın.
- Yeni rota eklerken `@login_required` ve `require_member(...)` kullanın.
