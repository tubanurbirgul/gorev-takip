import os
import sys
import tempfile

import pytest

# Testler gerçek veritabanına ve gerçek .env'e dokunmaz.
os.environ.setdefault("SECRET_KEY", "test-anahtari")
_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp.close()
os.environ["DATABASE_PATH"] = _tmp.name

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app as app_module  # noqa: E402
from db import get_db  # noqa: E402


class Client:
    """Test istemcisi: CSRF belirtecini otomatik ekleyen ince bir sarmalayıcı."""

    def __init__(self, raw):
        self.raw = raw

    def token(self):
        self.raw.get("/login", follow_redirects=True)  # oturumda belirteç üretilir
        with self.raw.session_transaction() as sess:
            return sess["_csrf"]

    def get(self, *args, **kwargs):
        return self.raw.get(*args, **kwargs)

    def post(self, url, data=None, csrf=True, **kwargs):
        data = dict(data or {})
        if csrf:
            data["csrf_token"] = self.token()
        return self.raw.post(url, data=data, **kwargs)

    def post_json(self, url, payload, **kwargs):
        return self.raw.post(url, json=payload, headers={"X-CSRFToken": self.token()}, **kwargs)


@pytest.fixture()
def client():
    app_module.app.config.update(TESTING=True)
    # `with` kullanılmaz: istek bağlamı testler arasında (ve istemciler arasında) sızmasın.
    yield Client(app_module.app.test_client())


@pytest.fixture()
def new_client():
    """Aynı testte birden fazla (ayrı oturumlu) kullanıcı gerekirse."""
    def factory():
        app_module.app.config.update(TESTING=True)
        return Client(app_module.app.test_client())
    return factory


def kayit_ve_giris(client, ad="Test Kullanıcı", eposta="test@example.com", sifre="test1234"):
    client.post("/register", data={"name": ad, "email": eposta, "password": sifre})
    client.post("/login", data={"email": eposta, "password": sifre})


def ekip_kur(client, ad="Ekip"):
    """Giriş yapmış kullanıcıyla ekip + proje oluşturur; (team_id, project_id) döndürür."""
    client.post("/teams/create", data={"name": ad})
    with app_module.app.app_context():
        db = get_db()
        team_id = db.execute(
            "SELECT id FROM teams WHERE name = ? ORDER BY id DESC", (ad,)
        ).fetchone()["id"]
    client.post(f"/teams/{team_id}/projects", data={"name": "Proje"})
    with app_module.app.app_context():
        project_id = get_db().execute(
            "SELECT id FROM projects WHERE team_id = ?", (team_id,)
        ).fetchone()["id"]
    return team_id, project_id


def gorev_ekle(client, team_id, project_id, baslik="Görev", **extra):
    client.post(f"/teams/{team_id}/tasks",
                data={"title": baslik, "project_id": project_id, **extra})
    with app_module.app.app_context():
        return get_db().execute(
            "SELECT id FROM tasks WHERE title = ? AND team_id = ? ORDER BY id DESC",
            (baslik, team_id),
        ).fetchone()["id"]
