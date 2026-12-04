from conftest import kayit_ve_giris


def test_kayit_ve_giris_akisi(client):
    r = client.post("/register",
                    data={"name": "Ada", "email": "ada@example.com", "password": "uzunsifre1"},
                    follow_redirects=True)
    assert "Kayıt başarılı" in r.get_data(as_text=True)
    r = client.post("/login", data={"email": "ada@example.com", "password": "uzunsifre1"},
                    follow_redirects=True)
    assert "Hoş geldin, Ada" in r.get_data(as_text=True)


def test_kisa_sifre_reddedilir(client):
    r = client.post("/register",
                    data={"name": "Kısa", "email": "kisa@example.com", "password": "1234567"},
                    follow_redirects=True)
    assert "en az 8 karakter" in r.get_data(as_text=True)


def test_ayni_eposta_iki_kez_kaydedilemez(client):
    veri = {"name": "Ada", "email": "tekrar@example.com", "password": "uzunsifre1"}
    client.post("/register", data=veri)
    r = client.post("/register", data=veri, follow_redirects=True)
    assert "zaten kayıtlı" in r.get_data(as_text=True)


def test_yanlis_sifre_genel_hata_verir(client):
    kayit_ve_giris(client, eposta="yanlis@example.com")
    client.post("/logout")
    r = client.post("/login", data={"email": "yanlis@example.com", "password": "baska-sifre"})
    assert "E-posta veya şifre hatalı" in r.get_data(as_text=True)


def test_cikis_oturumu_kapatir(client):
    kayit_ve_giris(client, eposta="cikis@example.com")
    client.post("/logout")
    assert client.get("/my-tasks").status_code == 302
