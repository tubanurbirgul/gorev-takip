from conftest import ekip_kur, gorev_ekle, kayit_ve_giris

import app as app_module
from db import get_db


def _gorev(gorev_id):
    with app_module.app.app_context():
        return get_db().execute("SELECT * FROM tasks WHERE id = ?", (gorev_id,)).fetchone()


def test_gorev_olusturma_ve_listeleme(client):
    kayit_ve_giris(client, eposta="gorev1@example.com")
    team_id, pid = ekip_kur(client, "Ekip G1")
    gorev_ekle(client, team_id, pid, "İlk görev", priority="Yüksek")
    html = client.get(f"/teams/{team_id}").get_data(as_text=True)
    assert "İlk görev" in html


def test_bos_baslikli_gorev_eklenmez(client):
    kayit_ve_giris(client, eposta="gorev2@example.com")
    team_id, pid = ekip_kur(client, "Ekip G2")
    client.post(f"/teams/{team_id}/tasks", data={"title": "   ", "project_id": pid})
    with app_module.app.app_context():
        n = get_db().execute("SELECT COUNT(*) c FROM tasks WHERE team_id = ?", (team_id,)).fetchone()["c"]
    assert n == 0


def test_durum_degistirme_tamamlayani_kaydeder(client):
    kayit_ve_giris(client, eposta="gorev3@example.com")
    team_id, pid = ekip_kur(client, "Ekip G3")
    gid = gorev_ekle(client, team_id, pid, "Bitecek iş")
    r = client.post_json(f"/tasks/{gid}/move", {"status": "Tamamlandı"})
    assert r.status_code == 200 and r.get_json()["ok"] is True
    gorev = _gorev(gid)
    assert gorev["status"] == "Tamamlandı"
    assert gorev["completed_by"] is not None and gorev["completed_at"]


def test_gecersiz_durum_400(client):
    kayit_ve_giris(client, eposta="gorev4@example.com")
    team_id, pid = ekip_kur(client, "Ekip G4")
    gid = gorev_ekle(client, team_id, pid, "Durum testi")
    assert client.post_json(f"/tasks/{gid}/move", {"status": "Uydurma"}).status_code == 400
    assert _gorev(gid)["status"] == "Yapılacak"


def test_yorum_ve_etkinlik_gecmisi(client):
    kayit_ve_giris(client, eposta="gorev5@example.com")
    team_id, pid = ekip_kur(client, "Ekip G5")
    gid = gorev_ekle(client, team_id, pid, "Yorumlu iş")
    client.post(f"/tasks/{gid}/comments", data={"body": "Merhaba ekip"})
    assert "Merhaba ekip" in client.get(f"/tasks/{gid}").get_data(as_text=True)
    assert "Yorumlu iş" in client.get(f"/teams/{team_id}/activity").get_data(as_text=True)


def test_gorev_silme(client):
    kayit_ve_giris(client, eposta="gorev6@example.com")
    team_id, pid = ekip_kur(client, "Ekip G6")
    gid = gorev_ekle(client, team_id, pid, "Silinecek")
    client.post(f"/tasks/{gid}/delete")
    assert _gorev(gid) is None


def test_davet_koduyla_katilma(client, new_client):
    kayit_ve_giris(client, eposta="admin7@example.com")
    team_id, _ = ekip_kur(client, "Ekip G7")
    with app_module.app.app_context():
        kod = get_db().execute("SELECT invite_code FROM teams WHERE id = ?", (team_id,)).fetchone()[0]
    uye = new_client()
    kayit_ve_giris(uye, eposta="uye7@example.com")
    assert uye.get(f"/teams/{team_id}").status_code == 403
    uye.post("/teams/join", data={"invite_code": kod})
    assert uye.get(f"/teams/{team_id}").status_code == 200
