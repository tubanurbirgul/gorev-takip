from datetime import date, timedelta

from conftest import kayit_ve_giris


def test_giris_sayfasi_aciliyor(client):
    assert client.get("/login").status_code == 200


def test_girissiz_kullanici_yonlendirilir(client):
    r = client.get("/teams/1/panel")
    assert r.status_code in (302, 401, 403)


def test_panel_gecikmis_gorevleri_listeler(client):
    kayit_ve_giris(client, eposta="panel@example.com")
    r = client.post("/teams/create", data={"name": "Test Ekibi"}, follow_redirects=True)
    assert r.status_code == 200

    import app as app_module
    from db import get_db

    with app_module.app.app_context():
        db = get_db()
        team = db.execute("SELECT id FROM teams WHERE name = 'Test Ekibi'").fetchone()
        uid = db.execute("SELECT id FROM users WHERE email = 'panel@example.com'").fetchone()["id"]
        db.execute("INSERT INTO projects (team_id, name, created_by) VALUES (?, 'Proje', ?)",
                   (team["id"], uid))
        pid = db.execute("SELECT id FROM projects WHERE team_id = ?", (team["id"],)).fetchone()["id"]
        dun = (date.today() - timedelta(days=2)).isoformat()
        db.execute(
            "INSERT INTO tasks (team_id, project_id, title, due_date, created_by, created_at) "
            "VALUES (?, ?, 'Geciken iş', ?, ?, datetime('now'))",
            (team["id"], pid, dun, uid),
        )
        db.commit()
        team_id = team["id"]

    html = client.get(f"/teams/{team_id}/panel").get_data(as_text=True)
    assert 'id="gecikmis"' in html
    assert "Geciken iş" in html
    assert "2 gün gecikti" in html


def test_baska_ekibin_paneli_403(client):
    kayit_ve_giris(client, eposta="yabanci@example.com")
    r = client.get("/teams/999/panel")
    assert r.status_code in (403, 404)
