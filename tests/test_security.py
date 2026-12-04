import pytest
from conftest import ekip_kur, gorev_ekle, kayit_ve_giris


def test_csrf_belirteci_olmadan_post_reddedilir(client):
    r = client.post("/login", data={"email": "a@b.co", "password": "x"}, csrf=False)
    assert r.status_code == 400


def test_yanlis_csrf_belirteci_reddedilir(client):
    client.token()
    r = client.post("/login", data={"email": "a@b.co", "password": "x", "csrf_token": "sahte"},
                    csrf=False)
    assert r.status_code == 400


def test_sayfalar_csrf_alani_icerir(client):
    html = client.get("/login").get_data(as_text=True)
    assert 'name="csrf_token"' in html
    assert 'name="csrf-token"' in html


def test_guvenlik_basliklari(client):
    r = client.get("/login")
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["X-Frame-Options"] == "DENY"
    assert r.headers["Referrer-Policy"] == "same-origin"


def test_oturum_cerezi_httponly_ve_samesite(client):
    r = client.get("/login")
    cerez = r.headers.get("Set-Cookie", "")
    assert "HttpOnly" in cerez
    assert "SameSite=Lax" in cerez


def test_giris_denemeleri_sinirlanir(client):
    kayit_ve_giris(client, eposta="brute@example.com")
    client.post("/logout")
    kodlar = [
        client.post("/login", data={"email": "brute@example.com", "password": "yanlis"}).status_code
        for _ in range(7)
    ]
    assert kodlar[:5] == [200] * 5
    assert kodlar[5] == 429
    # Doğru şifre bile blok süresince kabul edilmez
    r = client.post("/login", data={"email": "brute@example.com", "password": "test1234"})
    assert r.status_code == 429


def test_baska_ekibin_gorevi_gorulemez_ve_degistirilemez(client, new_client):
    sahip = client
    kayit_ve_giris(sahip, eposta="sahip@example.com")
    team_id, pid = ekip_kur(sahip, "Gizli Ekip")
    gorev_id = gorev_ekle(sahip, team_id, pid, "Gizli görev")

    yabanci = new_client()
    kayit_ve_giris(yabanci, eposta="yabanci2@example.com")
    assert yabanci.get(f"/tasks/{gorev_id}").status_code == 403
    assert yabanci.get(f"/teams/{team_id}").status_code == 403
    assert yabanci.post(f"/tasks/{gorev_id}/delete").status_code == 403
    assert yabanci.post_json(f"/tasks/{gorev_id}/move", {"status": "Tamamlandı"}).status_code == 403
    assert sahip.get(f"/tasks/{gorev_id}").status_code == 200


@pytest.mark.parametrize("hedef", ["https://kotu.example/", "//kotu.example", "/teams/1\\@kotu"])
def test_open_redirect_engellenir(client, hedef):
    kayit_ve_giris(client, eposta=f"redirect{abs(hash(hedef))}@example.com")
    team_id, pid = ekip_kur(client, f"R{abs(hash(hedef))}")
    r = client.post(f"/teams/{team_id}/tasks",
                    data={"title": "x", "project_id": pid, "next": hedef})
    assert r.status_code == 302
    assert "kotu" not in r.headers["Location"]


def test_saglik_kontrolu(client):
    r = client.get("/healthz")
    assert r.status_code == 200 and r.get_json() == {"status": "ok"}
