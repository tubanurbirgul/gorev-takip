-- =========================================================
--  Ekip Görev Takip Sistemi — Veritabanı Şeması (SQLite)
--  Bu dosya uygulama ilk çalıştığında otomatik olarak
--  okunur ve tablolar yoksa oluşturulur.
-- =========================================================

PRAGMA foreign_keys = ON;

-- Kullanıcılar
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT    NOT NULL,
    email         TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT    NOT NULL,           -- Şifre ASLA düz metin değil, hash olarak saklanır
    created_at    TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Ekipler
CREATE TABLE IF NOT EXISTS teams (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL,
    invite_code TEXT    NOT NULL UNIQUE,      -- Ekibe katılmak için kullanılan kod
    created_by  INTEGER NOT NULL REFERENCES users(id),
    created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Ekip üyelikleri (hangi kullanıcı hangi ekipte, hangi rolde)
CREATE TABLE IF NOT EXISTS team_members (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    team_id   INTEGER NOT NULL REFERENCES teams(id) ON DELETE CASCADE,
    user_id   INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    role      TEXT    NOT NULL DEFAULT 'member' CHECK (role IN ('admin', 'member')),
    joined_at TEXT    NOT NULL DEFAULT (datetime('now')),
    UNIQUE (team_id, user_id)                 -- Aynı kişi aynı ekibe iki kez katılamaz
);

-- Projeler (her proje bir ekibe aittir)
CREATE TABLE IF NOT EXISTS projects (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    team_id     INTEGER NOT NULL REFERENCES teams(id) ON DELETE CASCADE,
    name        TEXT    NOT NULL,
    description TEXT,
    created_by  INTEGER NOT NULL REFERENCES users(id),
    created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Görevler
CREATE TABLE IF NOT EXISTS tasks (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    team_id      INTEGER NOT NULL REFERENCES teams(id) ON DELETE CASCADE,
    project_id   INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    title        TEXT    NOT NULL,
    description  TEXT,
    category     TEXT,
    priority     TEXT    NOT NULL DEFAULT 'Orta'      CHECK (priority IN ('Düşük', 'Orta', 'Yüksek')),
    due_date     TEXT,                                -- YYYY-MM-DD biçiminde
    status       TEXT    NOT NULL DEFAULT 'Yapılacak' CHECK (status IN ('Yapılacak', 'Devam Ediyor', 'Tamamlandı')),
    assigned_to  INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_by   INTEGER NOT NULL REFERENCES users(id),   -- Görevi kim oluşturdu
    created_at   TEXT    NOT NULL,                        -- Ne zaman oluşturuldu
    completed_by INTEGER REFERENCES users(id) ON DELETE SET NULL, -- Kim tamamladı
    completed_at TEXT                                     -- Ne zaman tamamlandı
);

-- Görev yorumları
CREATE TABLE IF NOT EXISTS comments (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id    INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    body       TEXT    NOT NULL,
    created_at TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Etkinlik geçmişi (Aşama 3)
-- Görev silinse bile kayıt kalsın diye task_id NULL'a düşer (ON DELETE SET NULL).
CREATE TABLE IF NOT EXISTS activities (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    team_id    INTEGER NOT NULL REFERENCES teams(id) ON DELETE CASCADE,
    task_id    INTEGER REFERENCES tasks(id) ON DELETE SET NULL,
    user_id    INTEGER REFERENCES users(id) ON DELETE SET NULL,
    action     TEXT    NOT NULL,   -- ör. task_created, status_changed, comment_added
    detail     TEXT    NOT NULL,   -- kullanıcıya gösterilecek açıklama
    created_at TEXT    NOT NULL
);

-- Sorguları hızlandıran indeksler
CREATE INDEX IF NOT EXISTS idx_tasks_team       ON tasks(team_id);
CREATE INDEX IF NOT EXISTS idx_members_user     ON team_members(user_id);
CREATE INDEX IF NOT EXISTS idx_projects_team    ON projects(team_id);
CREATE INDEX IF NOT EXISTS idx_activities_team  ON activities(team_id);
CREATE INDEX IF NOT EXISTS idx_activities_task  ON activities(task_id);
CREATE INDEX IF NOT EXISTS idx_comments_task    ON comments(task_id);
