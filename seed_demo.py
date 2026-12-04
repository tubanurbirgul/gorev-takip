"""Demo verisi üretir (ekran görüntüleri ve denemeler için).

Kullanım:
    python seed_demo.py                 # demo_takip.db dosyasını oluşturur
    DATABASE_PATH=demo_takip.db python app.py   # uygulamayı demo verisiyle aç

Demo giriş bilgileri:  demo@example.com  /  demo1234
Gerçek veritabanınıza (gorev_takip.db) dokunmaz.
"""

import os
import sqlite3
import sys
from datetime import date, datetime, timedelta

from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = sys.argv[1] if len(sys.argv) > 1 else os.path.join(BASE_DIR, "demo_takip.db")


def gun(fark):
    return (date.today() + timedelta(days=fark)).isoformat()


def main():
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    db = sqlite3.connect(DB_PATH)
    db.execute("PRAGMA foreign_keys = ON")
    with open(os.path.join(BASE_DIR, "schema.sql"), encoding="utf-8") as f:
        db.executescript(f.read())

    simdi = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    sifre = generate_password_hash("demo1234")

    kullanicilar = [
        ("Deniz Yılmaz", "demo@example.com"),
        ("Elif Kaya", "elif@example.com"),
        ("Mert Demir", "mert@example.com"),
    ]
    for ad, eposta in kullanicilar:
        db.execute("INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                   (ad, eposta, sifre))

    db.execute("INSERT INTO teams (name, invite_code, created_by) VALUES (?, ?, ?)",
               ("Örnek Ekip", "DEMO2026", 1))
    for uid, rol in ((1, "admin"), (2, "member"), (3, "member")):
        db.execute("INSERT INTO team_members (team_id, user_id, role) VALUES (1, ?, ?)", (uid, rol))

    for ad in ("Web Sitesi", "Mobil Uygulama", "Dokümantasyon"):
        db.execute("INSERT INTO projects (team_id, name, created_by) VALUES (1, ?, 1)", (ad,))

    # (proje, başlık, durum, öncelik, son tarih farkı, atanan)
    gorevler = [
        (1, "Ana sayfa tasarımını tamamla", "Tamamlandı", "Yüksek", -10, 2),
        (1, "İletişim formunu bağla", "Tamamlandı", "Orta", -8, 3),
        (1, "SEO başlıklarını gözden geçir", "Devam Ediyor", "Orta", -5, 2),
        (1, "Hız testlerini yap", "Yapılacak", "Düşük", 4, 3),
        (2, "Giriş ekranı hatalarını düzelt", "Devam Ediyor", "Yüksek", -3, 1),
        (2, "Bildirim izinlerini ekle", "Yapılacak", "Yüksek", -1, 3),
        (2, "Mağaza açıklamasını yaz", "Yapılacak", "Orta", 0, 2),
        (2, "Sürüm notlarını hazırla", "Yapılacak", "Düşük", 6, None),
        (3, "Kurulum kılavuzunu güncelle", "Devam Ediyor", "Orta", 2, 1),
        (3, "API örneklerini ekle", "Yapılacak", "Orta", -2, None),
        (3, "Katkı rehberini yaz", "Yapılacak", "Düşük", 12, 2),
    ]
    for proje, baslik, durum, oncelik, fark, atanan in gorevler:
        tamam = (1, simdi) if durum == "Tamamlandı" else (None, None)
        db.execute(
            """INSERT INTO tasks (team_id, project_id, title, priority, due_date, status,
                                  assigned_to, created_by, created_at, completed_by, completed_at)
               VALUES (1, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?)""",
            (proje, baslik, oncelik, gun(fark), durum, atanan, simdi, tamam[0], tamam[1]),
        )

    for detay in ("\"Örnek Ekip\" ekibini oluşturdu.", "\"Web Sitesi\" projesini oluşturdu."):
        db.execute("INSERT INTO activities (team_id, user_id, action, detail, created_at) "
                   "VALUES (1, 1, 'team_created', ?, ?)", (detay, simdi))

    db.commit()
    db.close()
    print(f"Demo veritabanı hazır: {DB_PATH}")
    print("Giriş: demo@example.com / demo1234")


if __name__ == "__main__":
    main()
