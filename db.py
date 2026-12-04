"""
Veritabanı yardımcıları.

Flask'ta her HTTP isteği için tek bir veritabanı bağlantısı açıp
istek bitince kapatmak en doğru yöntemdir. Bu dosya o işi yönetir.
"""

import os
import sqlite3

from flask import current_app, g


def get_db():
    """O anki istek için SQLite bağlantısını döndürür.

    Bağlantı daha önce açılmışsa aynısını kullanır (her istekte tek bağlantı).
    """
    if "db" not in g:
        # Veritabanı dosyasına bağlan (dosya yoksa ilk yazmada oluşur)
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        # Sütunlara satır["sütun_adi"] şeklinde erişebilmek için
        g.db.row_factory = sqlite3.Row
        # Yabancı anahtar (foreign key) kurallarını aç
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(exception=None):
    """İstek bitince bağlantıyı kapatır."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """schema.sql dosyasındaki SQL'i çalıştırır; tabloları oluşturur.

    CREATE TABLE IF NOT EXISTS kullanıldığı için bu işlem tekrar
    çalıştırılsa bile mevcut veriler silinmez.
    """
    base_dir = os.path.dirname(os.path.abspath(__file__))
    schema_yolu = os.path.join(base_dir, "schema.sql")

    with open(schema_yolu, encoding="utf-8") as dosya:
        sql = dosya.read()

    db = get_db()
    db.executescript(sql)   # Birden fazla SQL komutunu birlikte çalıştırır
    db.commit()
