"""
Görev Takip — ekip görev takip uygulaması (Flask + SQLite).

Bu dosya uygulamanın giriş noktasıdır: rotalar, güvenlik katmanı
(CSRF, oturum çerezi, giriş hız sınırı, güvenlik başlıkları) ve
şablon yardımcıları burada yer alır.

Çalıştırmak için terminalde:
    python app.py
Sonra tarayıcıda http://127.0.0.1:5000 adresini açın.
"""

import math
import os
import secrets
import time
from datetime import date, datetime, timedelta
from functools import wraps

from dotenv import load_dotenv
from flask import (
    Flask,
    abort,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from db import close_db, get_db, init_db

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# .env dosyasındaki değerleri okur (ör. SECRET_KEY).
# Dosya yolu açıkça veriliyor ki uygulama başka klasörden çalıştırılsa da bulunsun.
load_dotenv(os.path.join(BASE_DIR, ".env"))

# Formlarda kullanılan sabit seçenekler
PRIORITIES = ["Düşük", "Orta", "Yüksek"]
STATUSES = ["Yapılacak", "Devam Ediyor", "Tamamlandı"]

# CSS renk sınıfları için eşlemeler
PRIORITY_CLASSES = {"Yüksek": "high", "Orta": "medium", "Düşük": "low"}
STATUS_CLASSES = {"Yapılacak": "todo", "Devam Ediyor": "doing", "Tamamlandı": "done"}

# Sıralama seçenekleri.
# Anahtar: adres çubuğunda görünen değer. Değer: SQL ORDER BY parçası.
# Bu sözlük sayesinde kullanıcıdan gelen değer doğrudan SQL'e yazılmaz;
# yalnızca buradaki sabit metinlerden biri kullanılır.
SORT_OPTIONS = {
    "yeni": "t.created_at DESC",
    "eski": "t.created_at ASC",
    "tarih": "(t.due_date IS NULL), t.due_date ASC",
    "oncelik": "CASE t.priority WHEN 'Yüksek' THEN 0 WHEN 'Orta' THEN 1 ELSE 2 END",
    "baslik": "t.title COLLATE NOCASE ASC",
}

# Şablonda açılır liste için (değer, etiket) çiftleri
SORT_CHOICES = [
    ("yeni", "En yeni önce"),
    ("eski", "En eski önce"),
    ("tarih", "Son tarihi yakın"),
    ("oncelik", "Öncelik (yüksek önce)"),
    ("baslik", "Başlık (A-Z)"),
]

# Etkinlik geçmişinde her olay türü için gösterilecek simge
ACTIVITY_ICONS = {
    "team_created": "🎉",
    "member_joined": "👋",
    "project_created": "📁",
    "task_created": "✨",
    "task_updated": "✏️",
    "status_changed": "🔄",
    "task_deleted": "🗑️",
    "comment_added": "💬",
}


# ---------------------------------------------------------------------------
# Uygulama ayarları
# ---------------------------------------------------------------------------
app = Flask(__name__)

# Gizli anahtar KODUN İÇİNDE DEĞİL, .env dosyasından okunur.
secret_key = os.environ.get("SECRET_KEY")
if not secret_key:
    raise RuntimeError(
        "SECRET_KEY bulunamadı. Lütfen proje klasöründe .env dosyası "
        "oluşturun. Örnek için .env.example dosyasına bakabilirsiniz."
    )

app.config["SECRET_KEY"] = secret_key

# Oturum çerezi: JavaScript erişemez, başka sitelerden gelen isteklerde gönderilmez.
# HTTPS arkasında çalışırken .env içine SESSION_COOKIE_SECURE=1 ekleyin.
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("SESSION_COOKIE_SECURE") == "1",
    PERMANENT_SESSION_LIFETIME=timedelta(days=14),
)
# Veritabanı yolu: isteğe bağlı olarak .env içindeki DATABASE_PATH ile değiştirilebilir
# (demo verisi ve testler için kullanışlıdır). Varsayılan: proje klasöründeki gorev_takip.db
app.config["DATABASE"] = os.environ.get(
    "DATABASE_PATH", os.path.join(BASE_DIR, "gorev_takip.db")
)

# İstek bitince veritabanı bağlantısını kapat
app.teardown_appcontext(close_db)

# Uygulama ilk açıldığında tabloları oluştur (varsa dokunmaz)
with app.app_context():
    init_db()


# ---------------------------------------------------------------------------
# Güvenlik katmanı: CSRF, güvenlik başlıkları, giriş hız sınırı
# ---------------------------------------------------------------------------
def csrf_token():
    """Oturuma özel CSRF belirtecini döndürür (yoksa üretir)."""
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_urlsafe(32)
    return session["_csrf"]


app.jinja_env.globals["csrf_token"] = csrf_token


@app.before_request
def protect_from_csrf():
    """Durum değiştiren tüm isteklerde (POST/PUT/PATCH/DELETE) belirteci doğrular.

    Belirteç form alanından (`csrf_token`) ya da `X-CSRFToken` başlığından gelebilir.
    """
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return None
    expected = session.get("_csrf")
    sent = request.form.get("csrf_token") or request.headers.get("X-CSRFToken")
    if not expected or not sent or not secrets.compare_digest(expected, sent):
        abort(400, description="Geçersiz veya eksik CSRF belirteci.")
    return None


@app.after_request
def set_security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    return response


# Basit, bellek içi giriş hız sınırı: (IP, e-posta) başına pencere içinde en fazla N başarısız deneme.
# Tek süreçli kurulumlar için yeterlidir; çok süreçli üretimde Redis tabanlı bir çözüm kullanın.
LOGIN_MAX_ATTEMPTS = 5
LOGIN_WINDOW_SECONDS = 300
_login_failures = {}


def _login_key(email):
    return (request.remote_addr or "?", email)


def login_blocked(email):
    now = time.monotonic()
    recent = [t for t in _login_failures.get(_login_key(email), []) if now - t < LOGIN_WINDOW_SECONDS]
    _login_failures[_login_key(email)] = recent
    return len(recent) >= LOGIN_MAX_ATTEMPTS


def record_login_failure(email):
    _login_failures.setdefault(_login_key(email), []).append(time.monotonic())


def clear_login_failures(email):
    _login_failures.pop(_login_key(email), None)


# ---------------------------------------------------------------------------
# Yardımcı fonksiyonlar
# ---------------------------------------------------------------------------
def now_str():
    """Şu anki tarih-saati veritabanı biçiminde döndürür."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_current_user():
    """Giriş yapmış kullanıcıyı döndürür; yoksa None."""
    if "user" not in g:
        g.user = None
        user_id = session.get("user_id")
        if user_id is not None:
            g.user = get_db().execute(
                "SELECT * FROM users WHERE id = ?", (user_id,)
            ).fetchone()
            # Kullanıcı silinmişse oturumu temizle
            if g.user is None:
                session.clear()
    return g.user


def login_required(view):
    """Bu süsleyici, giriş yapılmamışsa kullanıcıyı giriş sayfasına gönderir."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if get_current_user() is None:
            flash("Bu sayfayı görmek için giriş yapmalısınız.", "error")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def require_member(team_id):
    """Kullanıcının bu ekibin üyesi olup olmadığını SUNUCUDA kontrol eder.

    Üye değilse 403 (yasak) hatası verir. Bu kontrol sayesinde
    bir ekibin verilerine başka ekibin üyeleri erişemez.
    Rolü ('admin' / 'member') döndürür.
    """
    row = get_db().execute(
        "SELECT role FROM team_members WHERE team_id = ? AND user_id = ?",
        (team_id, session["user_id"]),
    ).fetchone()
    if row is None:
        abort(403)
    return row["role"]


def get_task_for_user(task_id):
    """Görevi getirir ve kullanıcının o ekibin üyesi olduğunu doğrular."""
    task = get_db().execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    if task is None:
        abort(404)
    require_member(task["team_id"])
    return task


def log_activity(team_id, action, detail, task_id=None):
    """Etkinlik geçmişine bir kayıt ekler.

    Not: commit çağıran fonksiyonda yapılır; böylece aynı işlem
    (ör. görev + etkinlik kaydı) tek seferde kaydedilir.
    """
    get_db().execute(
        """
        INSERT INTO activities (team_id, task_id, user_id, action, detail, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (team_id, task_id, session["user_id"], action, detail, now_str()),
    )


def get_team_activities(team_id, limit=8):
    """Bir ekibin son etkinliklerini, yapan kişinin adıyla getirir."""
    return get_db().execute(
        """
        SELECT a.*, u.name AS user_name
        FROM activities a
        LEFT JOIN users u ON u.id = a.user_id
        WHERE a.team_id = ?
        ORDER BY a.id DESC
        LIMIT ?
        """,
        (team_id, limit),
    ).fetchall()


def get_task_activities(task_id, limit=50):
    """Tek bir görevin etkinlik geçmişini getirir."""
    return get_db().execute(
        """
        SELECT a.*, u.name AS user_name
        FROM activities a
        LEFT JOIN users u ON u.id = a.user_id
        WHERE a.task_id = ?
        ORDER BY a.id DESC
        LIMIT ?
        """,
        (task_id, limit),
    ).fetchall()


def format_dt(value):
    """'2026-11-21 15:40:00' -> '21.11.2026 15:40'"""
    if not value:
        return "-"
    try:
        return datetime.strptime(value, "%Y-%m-%d %H:%M:%S").strftime("%d.%m.%Y %H:%M")
    except ValueError:
        return value


def format_date(value):
    """'2026-11-21' -> '21.11.2026'"""
    if not value:
        return "-"
    try:
        return datetime.strptime(value, "%Y-%m-%d").strftime("%d.%m.%Y")
    except ValueError:
        return value


def time_ago(value):
    """'2026-11-21 15:40:00' -> '5 dk önce', '2 sa önce', 'dün' ..."""
    try:
        moment = datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
    except (ValueError, TypeError):
        return format_dt(value)
    secs = max(0, int((datetime.now() - moment).total_seconds()))
    if secs < 60:
        return "az önce"
    if secs < 3600:
        return f"{secs // 60} dk önce"
    if secs < 86400:
        return f"{secs // 3600} sa önce"
    days = secs // 86400
    if days == 1:
        return "dün"
    if days < 7:
        return f"{days} gün önce"
    return format_date(value[:10])


def safe_next(default_url):
    """Formdan gelen 'next' adresini yalnızca site içi ise kabul eder.

    Böylece görev eklendikten sonra kullanıcı aynı görünümde (Kanban, takvim,
    filtreler) kalır; dışarıya yönlendirme (open redirect) mümkün olmaz.
    """
    target = request.form.get("next", "")
    if (target.startswith("/teams/") and "//" not in target
            and "\\" not in target and "\n" not in target and "\r" not in target):
        return target
    return default_url


def get_nav_teams(user_id):
    """Kenar çubuğu için kullanıcının ekiplerini ve projelerini getirir."""
    if "nav_teams" in g:
        return g.nav_teams
    db = get_db()
    teams = db.execute(
        """
        SELECT t.id, t.name, tm.role
        FROM teams t
        JOIN team_members tm ON tm.team_id = t.id
        WHERE tm.user_id = ?
        ORDER BY t.name COLLATE NOCASE
        """,
        (user_id,),
    ).fetchall()
    projects = db.execute(
        """
        SELECT p.id, p.team_id, p.name
        FROM projects p
        JOIN team_members tm ON tm.team_id = p.team_id
        WHERE tm.user_id = ?
        ORDER BY p.name COLLATE NOCASE
        """,
        (user_id,),
    ).fetchall()
    by_team = {}
    for p in projects:
        by_team.setdefault(p["team_id"], []).append({"id": p["id"], "name": p["name"]})
    g.nav_teams = [
        {"id": t["id"], "name": t["name"], "role": t["role"],
         "projects": by_team.get(t["id"], [])}
        for t in teams
    ]
    return g.nav_teams


def enrich_task(task):
    """Göreve şablonda kullanılacak ek bilgileri ekler.

    Burada SQL kullanmıyoruz; sadece görüntüleme sınıflarını hazırlıyoruz.
    """
    task["priority_class"] = PRIORITY_CLASSES.get(task["priority"], "medium")
    task["status_class"] = STATUS_CLASSES.get(task["status"], "todo")

    # Gecikmiş mi? (son tarihi geçmiş ve henüz tamamlanmamış)
    task["overdue"] = False
    if task["due_date"] and task["status"] != "Tamamlandı":
        try:
            task["overdue"] = (
                datetime.strptime(task["due_date"], "%Y-%m-%d").date() < date.today()
            )
        except ValueError:
            pass
    return task


def parse_task_form(db, team_id):
    """Görev formundaki alanları okur ve doğrular.

    (veri, hatalar) şeklinde bir ikili döndürür.
    """
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    project_id = request.form.get("project_id", "")
    category = request.form.get("category", "").strip()
    priority = request.form.get("priority", "Orta")
    due_date = request.form.get("due_date", "").strip()
    status = request.form.get("status", "Yapılacak")
    assigned_to = request.form.get("assigned_to", "").strip()

    errors = []

    # Boş başlıkla görev eklenemez
    if not title:
        errors.append("Görev başlığı boş olamaz.")

    # Proje gerçekten bu ekibe mi ait? (parametreli sorgu)
    project = db.execute(
        "SELECT * FROM projects WHERE id = ? AND team_id = ?",
        (project_id or 0, team_id),
    ).fetchone()
    if project is None:
        errors.append("Geçerli bir proje seçin.")

    if priority not in PRIORITIES:
        errors.append("Geçersiz öncelik değeri.")
    if status not in STATUSES:
        errors.append("Geçersiz durum değeri.")

    if due_date:
        try:
            datetime.strptime(due_date, "%Y-%m-%d")
        except ValueError:
            errors.append("Geçerli bir son tarih seçin.")
            due_date = ""

    # Atanan kişi, ekipte üye olmalı
    assigned_id = None
    if assigned_to:
        try:
            assigned_id = int(assigned_to)
        except ValueError:
            assigned_id = None
        if assigned_id is not None:
            is_member = db.execute(
                "SELECT 1 FROM team_members WHERE team_id = ? AND user_id = ?",
                (team_id, assigned_id),
            ).fetchone()
            if not is_member:
                errors.append("Görev yalnızca bu ekibin üyelerine atanabilir.")
                assigned_id = None

    data = {
        "title": title,
        "description": description,
        "project_id": project["id"] if project else None,
        "category": category,
        "priority": priority,
        "due_date": due_date or None,
        "status": status,
        "assigned_to": assigned_id,
    }
    return data, errors


def build_team_tasks(team_id, q="", status="", priority="", project_id=None,
                     assignee=None, overdue_only=False, sort="yeni"):
    """Bir ekibin görevlerini arama, filtre ve sıralama uygulayarak getirir.

    Güvenlik notu: WHERE ve ORDER BY parçaları sabit metinlerden oluşturulur;
    kullanıcıdan gelen DEĞERLER her zaman "?" parametreleriyle gönderilir.
    Böylece SQL injection mümkün olmaz.
    """
    conditions = ["t.team_id = ?"]
    params = [team_id]

    # Arama: başlık, açıklama, kategori veya atanan kişinin adı
    if q:
        like = f"%{q}%"
        conditions.append(
            "(t.title LIKE ? OR t.description LIKE ? OR t.category LIKE ? OR a.name LIKE ?)"
        )
        params.extend([like, like, like, like])

    if status in STATUSES:
        conditions.append("t.status = ?")
        params.append(status)

    if priority in PRIORITIES:
        conditions.append("t.priority = ?")
        params.append(priority)

    if project_id:
        conditions.append("t.project_id = ?")
        params.append(project_id)

    # assignee: None -> hepsi, "none" -> atanmamış, sayı -> o kullanıcı
    if assignee == "none":
        conditions.append("t.assigned_to IS NULL")
    elif isinstance(assignee, int):
        conditions.append("t.assigned_to = ?")
        params.append(assignee)

    if overdue_only:
        conditions.append(
            "t.due_date IS NOT NULL AND t.due_date < ? AND t.status != 'Tamamlandı'"
        )
        params.append(date.today().isoformat())

    # Sadece izin verilen sıralama seçenekleri kullanılabilir
    order_by = SORT_OPTIONS.get(sort, SORT_OPTIONS["yeni"])

    sql = f"""
        SELECT t.*,
               p.name  AS project_name,
               c.name  AS creator_name,
               co.name AS completer_name,
               a.name  AS assignee_name,
               (SELECT COUNT(*) FROM comments WHERE task_id = t.id) AS comment_count
        FROM tasks t
        JOIN projects p     ON p.id  = t.project_id
        JOIN users c        ON c.id  = t.created_by
        LEFT JOIN users co  ON co.id = t.completed_by
        LEFT JOIN users a   ON a.id  = t.assigned_to
        WHERE {' AND '.join(conditions)}
        ORDER BY {order_by}
    """
    rows = get_db().execute(sql, params).fetchall()
    return [enrich_task(dict(row)) for row in rows]


def get_team_stats(team_id):
    """İstatistik paneli için ekibin TÜM görevlerinin özetini hesaplar.

    Bu özet, arama/filtrelerden etkilenmez; her zaman tüm ekibi gösterir.
    """
    row = get_db().execute(
        """
        SELECT
            COUNT(*) AS total,
            SUM(CASE WHEN status = 'Tamamlandı'  THEN 1 ELSE 0 END) AS done,
            SUM(CASE WHEN status = 'Devam Ediyor' THEN 1 ELSE 0 END) AS doing,
            SUM(CASE WHEN status = 'Yapılacak'    THEN 1 ELSE 0 END) AS todo,
            SUM(CASE WHEN due_date IS NOT NULL AND status != 'Tamamlandı'
                      AND due_date < date('now', 'localtime')
                     THEN 1 ELSE 0 END) AS overdue,
            SUM(CASE WHEN completed_at IS NOT NULL
                      AND completed_at >= datetime('now', 'localtime', '-7 days')
                     THEN 1 ELSE 0 END) AS done_week
        FROM tasks
        WHERE team_id = ?
        """,
        (team_id,),
    ).fetchone()

    stats = {key: (row[key] or 0) for key in row.keys()}
    stats["percent"] = (
        round(stats["done"] * 100 / stats["total"]) if stats["total"] else 0
    )
    return stats


def apply_status_change(task, new_status):
    """Görevin durumunu değiştirir; tamamlanma takip bilgilerini düzenler.

    Tamamlandı'ya geçince kim/ne zaman bilgisi otomatik doldurulur,
    tamamlandıdan çıkınca bu bilgiler temizlenir.
    """
    db = get_db()
    completed_by = task["completed_by"]
    completed_at = task["completed_at"]

    if new_status == "Tamamlandı":
        if task["status"] != "Tamamlandı" or completed_by is None:
            completed_by = session["user_id"]
            completed_at = now_str()
    else:
        completed_by = None
        completed_at = None

    db.execute(
        "UPDATE tasks SET status = ?, completed_by = ?, completed_at = ? WHERE id = ?",
        (new_status, completed_by, completed_at, task["id"]),
    )

    if new_status != task["status"]:
        log_activity(
            task["team_id"], "status_changed",
            f'"{task["title"]}" görevini {task["status"]} → {new_status} olarak değiştirdi.',
            task["id"],
        )

    db.commit()


# Şablonlarda her zaman erişilebilecek değerler
@app.context_processor
def inject_globals():
    user = get_current_user()
    return {
        "current_user": user,
        "nav_teams": get_nav_teams(user["id"]) if user else [],
        "format_dt": format_dt,
        "format_date": format_date,
        "time_ago": time_ago,
        "activity_icons": ACTIVITY_ICONS,
    }


# ---------------------------------------------------------------------------
# Hesap işlemleri
# ---------------------------------------------------------------------------
@app.route("/register", methods=["GET", "POST"])
def register():
    # Zaten giriş yapmışsa ana sayfaya gönder
    if get_current_user():
        return redirect(url_for("dashboard"))

    name = ""
    email = ""

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        errors = []
        if not name:
            errors.append("Ad soyad alanı boş olamaz.")
        if not email or "@" not in email:
            errors.append("Geçerli bir e-posta adresi girin.")
        if len(password) < 8:
            errors.append("Şifre en az 8 karakter olmalıdır.")

        db = get_db()
        if not errors:
            exists = db.execute(
                "SELECT id FROM users WHERE email = ?", (email,)
            ).fetchone()
            if exists:
                errors.append("Bu e-posta adresi zaten kayıtlı.")

        if errors:
            for error in errors:
                flash(error, "error")
            return render_template("register.html", name=name, email=email)

        # Şifreyi hash'leyerek sakla (asla düz metin değil)
        db.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            (name, email, generate_password_hash(password)),
        )
        db.commit()

        flash("Kayıt başarılı! Şimdi giriş yapabilirsiniz.", "success")
        return redirect(url_for("login"))

    return render_template("register.html", name=name, email=email)


@app.route("/login", methods=["GET", "POST"])
def login():
    if get_current_user():
        return redirect(url_for("dashboard"))

    email = ""

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if login_blocked(email):
            flash("Çok fazla başarısız deneme. Lütfen birkaç dakika sonra tekrar deneyin.", "error")
            return render_template("login.html", email=email), 429

        user = get_db().execute(
            "SELECT * FROM users WHERE email = ?", (email,)
        ).fetchone()

        # Kullanıcı yoksa veya şifre yanlışsa aynı mesajı ver
        # (hangi e-postaların kayıtlı olduğu dışarıya sızmasın diye)
        if user is None or not check_password_hash(user["password_hash"], password):
            record_login_failure(email)
            flash("E-posta veya şifre hatalı.", "error")
            return render_template("login.html", email=email)

        clear_login_failures(email)
        session.clear()
        session.permanent = True
        session["user_id"] = user["id"]
        flash(f"Hoş geldin, {user['name']}!", "success")
        return redirect(url_for("dashboard"))

    return render_template("login.html", email=email)


@app.post("/logout")
@login_required
def logout():
    session.clear()
    flash("Çıkış yaptınız.", "info")
    return redirect(url_for("login"))


# ---------------------------------------------------------------------------
# Ana sayfa ve ekipler
# ---------------------------------------------------------------------------
@app.route("/")
@login_required
def dashboard():
    teams = get_db().execute(
        """
        SELECT t.*, tm.role,
            (SELECT COUNT(*) FROM tasks WHERE team_id = t.id) AS task_count,
            (SELECT COUNT(*) FROM tasks WHERE team_id = t.id
                 AND status = 'Tamamlandı') AS done_count
        FROM teams t
        JOIN team_members tm ON tm.team_id = t.id
        WHERE tm.user_id = ?
        ORDER BY t.name COLLATE NOCASE
        """,
        (session["user_id"],),
    ).fetchall()
    return render_template("dashboard.html", teams=teams)


@app.post("/teams/create")
@login_required
def create_team():
    name = request.form.get("name", "").strip()
    if not name:
        flash("Ekip adı boş olamaz.", "error")
        return redirect(url_for("dashboard"))

    db = get_db()

    # 8 karakterlik, karıştırılması zor benzersiz davet kodu üret
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    while True:
        code = "".join(secrets.choice(alphabet) for _ in range(8))
        var_mi = db.execute(
            "SELECT 1 FROM teams WHERE invite_code = ?", (code,)
        ).fetchone()
        if not var_mi:
            break

    cursor = db.execute(
        "INSERT INTO teams (name, invite_code, created_by) VALUES (?, ?, ?)",
        (name, code, session["user_id"]),
    )
    team_id = cursor.lastrowid

    # Ekip kurucusu otomatik olarak yönetici olur
    db.execute(
        "INSERT INTO team_members (team_id, user_id, role) VALUES (?, ?, 'admin')",
        (team_id, session["user_id"]),
    )
    log_activity(team_id, "team_created", f'"{name}" ekibini oluşturdu.')
    db.commit()

    flash(f'"{name}" ekibi oluşturuldu. Davet kodu: {code}', "success")
    return redirect(url_for("team_page", team_id=team_id))


@app.post("/teams/join")
@login_required
def join_team():
    code = request.form.get("invite_code", "").strip().upper()
    if not code:
        flash("Davet kodunu girin.", "error")
        return redirect(url_for("dashboard"))

    db = get_db()
    team = db.execute(
        "SELECT * FROM teams WHERE invite_code = ?", (code,)
    ).fetchone()

    if team is None:
        flash("Bu davet koduna ait ekip bulunamadı.", "error")
        return redirect(url_for("dashboard"))

    already = db.execute(
        "SELECT 1 FROM team_members WHERE team_id = ? AND user_id = ?",
        (team["id"], session["user_id"]),
    ).fetchone()

    if already:
        flash("Zaten bu ekibin üyesisiniz.", "info")
    else:
        db.execute(
            "INSERT INTO team_members (team_id, user_id, role) VALUES (?, ?, 'member')",
            (team["id"], session["user_id"]),
        )
        log_activity(team["id"], "member_joined", "ekibe katıldı.")
        db.commit()
        flash(f'"{team["name"]}" ekibine katıldınız.', "success")

    return redirect(url_for("team_page", team_id=team["id"]))


@app.route("/teams/<int:team_id>")
@login_required
def team_page(team_id):
    db = get_db()

    # Güvenlik: kullanıcı bu ekibin üyesi mi? (değilse 403)
    role = require_member(team_id)

    team = db.execute("SELECT * FROM teams WHERE id = ?", (team_id,)).fetchone()
    if team is None:
        abort(404)

    projects = db.execute(
        "SELECT * FROM projects WHERE team_id = ? ORDER BY name COLLATE NOCASE",
        (team_id,),
    ).fetchall()

    members = db.execute(
        """
        SELECT u.id, u.name, tm.role
        FROM team_members tm
        JOIN users u ON u.id = tm.user_id
        WHERE tm.team_id = ?
        ORDER BY u.name COLLATE NOCASE
        """,
        (team_id,),
    ).fetchall()

    # ------------------------------------------------------------------
    # Arama / filtre / sıralama ayarlarını adres çubuğundan oku
    # Her değer doğrulanır; geçersiz değerler yok sayılır.
    # ------------------------------------------------------------------
    q = request.args.get("q", "").strip()[:100]

    status = request.args.get("status", "")
    if status not in STATUSES:
        status = ""

    priority = request.args.get("priority", "")
    if priority not in PRIORITIES:
        priority = ""

    # Proje yalnızca bu ekibe aitse filtre olarak kabul edilir
    project_param = request.args.get("project", "")
    project_id = None
    if project_param.isdigit():
        aday = int(project_param)
        if db.execute(
            "SELECT 1 FROM projects WHERE id = ? AND team_id = ?", (aday, team_id)
        ).fetchone():
            project_id = aday

    # Atanan kişi: "none" (atanmamış) veya ekip üyesi bir kullanıcı
    assignee_param = request.args.get("assignee", "")
    assignee = None
    if assignee_param == "none":
        assignee = "none"
    elif assignee_param.isdigit():
        aday = int(assignee_param)
        if db.execute(
            "SELECT 1 FROM team_members WHERE team_id = ? AND user_id = ?",
            (team_id, aday),
        ).fetchone():
            assignee = aday

    overdue_only = request.args.get("overdue") == "1"

    sort = request.args.get("sort", "yeni")
    if sort not in SORT_OPTIONS:
        sort = "yeni"

    view = request.args.get("view", "liste")
    if view not in ("liste", "kanban", "takvim"):
        view = "liste"

    filters = {
        "q": q,
        "status": status,
        "priority": priority,
        "project": str(project_id) if project_id else "",
        "assignee": (
            "none" if assignee == "none"
            else (str(assignee) if isinstance(assignee, int) else "")
        ),
        "overdue": overdue_only,
        "sort": sort,
        "view": view,
    }

    has_filters = bool(
        q or status or priority or project_id or assignee or overdue_only
    )

    tasks = build_team_tasks(
        team_id,
        q=q,
        status=status,
        priority=priority,
        project_id=project_id,
        assignee=assignee,
        overdue_only=overdue_only,
        sort=sort,
    )

    # Kanban sütun başlıklarındaki sayılar (filtrelenmiş sonuca göre)
    status_counts = {st: 0 for st in STATUSES}
    for task in tasks:
        status_counts[task["status"]] += 1

    stats = get_team_stats(team_id)

    return render_template(
        "team.html",
        team=team,
        role=role,
        projects=projects,
        members=members,
        tasks=tasks,
        status_counts=status_counts,
        stats=stats,
        filters=filters,
        has_filters=has_filters,
        sort_choices=SORT_CHOICES,
        priorities=PRIORITIES,
        statuses=STATUSES,
        activities=get_team_activities(team_id, 8),
    )


@app.get("/teams/<int:team_id>/activity")
@login_required
def team_activity(team_id):
    """Ekibin tüm etkinlik geçmişini gösterir."""
    require_member(team_id)

    db = get_db()
    team = db.execute("SELECT * FROM teams WHERE id = ?", (team_id,)).fetchone()
    if team is None:
        abort(404)

    return render_template(
        "activity.html",
        team=team,
        activities=get_team_activities(team_id, 200),
    )


@app.get("/teams/<int:team_id>/panel")
@login_required
def team_panel(team_id):
    """Ekibin özet paneli: sayılar, durum dağılımı, üye ve proje ilerlemesi."""
    role = require_member(team_id)
    db = get_db()

    team = db.execute("SELECT * FROM teams WHERE id = ?", (team_id,)).fetchone()
    if team is None:
        abort(404)

    stats = get_team_stats(team_id)

    # Halka grafik dilimleri (SVG stroke-dasharray ile çizilir)
    radius = 42
    circumference = 2 * math.pi * radius
    donut = []
    cumulative = 0.0
    for label, key, css in (
        ("Yapılacak", "todo", "todo"),
        ("Devam ediyor", "doing", "doing"),
        ("Tamamlandı", "done", "done"),
    ):
        count = stats[key]
        length = circumference * count / stats["total"] if stats["total"] else 0
        donut.append({
            "label": label, "count": count, "css": css,
            "dash": round(length, 2),
            "gap": round(circumference - length, 2),
            "offset": round(-cumulative, 2),
        })
        cumulative += length

    member_rows = db.execute(
        """
        SELECT u.id, u.name,
               SUM(CASE WHEN t.id IS NOT NULL AND t.status != 'Tamamlandı'
                        THEN 1 ELSE 0 END) AS open_count,
               SUM(CASE WHEN t.status = 'Tamamlandı' THEN 1 ELSE 0 END) AS done_count
        FROM team_members tm
        JOIN users u ON u.id = tm.user_id
        LEFT JOIN tasks t ON t.assigned_to = u.id AND t.team_id = tm.team_id
        WHERE tm.team_id = ?
        GROUP BY u.id
        ORDER BY (open_count + done_count) DESC, u.name COLLATE NOCASE
        """,
        (team_id,),
    ).fetchall()
    members = [dict(r) for r in member_rows]
    unassigned = db.execute(
        "SELECT COUNT(*) FROM tasks WHERE team_id = ? AND assigned_to IS NULL "
        "AND status != 'Tamamlandı'",
        (team_id,),
    ).fetchone()[0]
    if unassigned:
        members.append({"id": None, "name": "Atanmamış",
                        "open_count": unassigned, "done_count": 0})
    member_max = max([m["open_count"] + m["done_count"] for m in members] or [1]) or 1

    project_rows = db.execute(
        """
        SELECT p.id, p.name, COUNT(t.id) AS total,
               SUM(CASE WHEN t.status = 'Tamamlandı' THEN 1 ELSE 0 END) AS done
        FROM projects p
        LEFT JOIN tasks t ON t.project_id = p.id
        WHERE p.team_id = ?
        GROUP BY p.id
        ORDER BY p.name COLLATE NOCASE
        """,
        (team_id,),
    ).fetchall()
    projects = []
    for r in project_rows:
        done = r["done"] or 0
        projects.append({
            "id": r["id"], "name": r["name"], "total": r["total"], "done": done,
            "percent": round(done * 100 / r["total"]) if r["total"] else 0,
        })

    today = date.today()

    # Gecikmiş: son tarihi geçmiş, tamamlanmamış görevler (en eski gecikme önce).
    # Sadece okuma amaçlıdır; "Gecikmiş" kutusuna tıklanınca panelde gösterilir.
    overdue_rows = db.execute(
        """
        SELECT t.*, p.name AS project_name, a.name AS assignee_name
        FROM tasks t
        JOIN projects p ON p.id = t.project_id
        LEFT JOIN users a ON a.id = t.assigned_to
        WHERE t.team_id = ? AND t.status != 'Tamamlandı'
          AND t.due_date IS NOT NULL AND t.due_date < ?
        ORDER BY t.due_date ASC, t.title COLLATE NOCASE
        LIMIT 8
        """,
        (team_id, today.isoformat()),
    ).fetchall()
    overdue_tasks = []
    for r in overdue_rows:
        task = enrich_task(dict(r))
        try:
            due = datetime.strptime(task["due_date"], "%Y-%m-%d").date()
            task["days_late"] = (today - due).days
        except ValueError:
            task["days_late"] = 0
        overdue_tasks.append(task)

    # Yaklaşan: bugünden başlayıp önümüzdeki 7 gün (gecikmişler yukarıda ayrı listelenir)
    horizon = (today + timedelta(days=7)).isoformat()
    upcoming_rows = db.execute(
        """
        SELECT t.*, p.name AS project_name, a.name AS assignee_name
        FROM tasks t
        JOIN projects p ON p.id = t.project_id
        LEFT JOIN users a ON a.id = t.assigned_to
        WHERE t.team_id = ? AND t.status != 'Tamamlandı'
          AND t.due_date IS NOT NULL AND t.due_date >= ? AND t.due_date <= ?
        ORDER BY t.due_date ASC, t.title COLLATE NOCASE
        LIMIT 6
        """,
        (team_id, today.isoformat(), horizon),
    ).fetchall()
    upcoming = [enrich_task(dict(r)) for r in upcoming_rows]

    return render_template(
        "panel.html",
        team=team,
        role=role,
        stats=stats,
        donut=donut,
        circumference=round(circumference, 2),
        members=members,
        member_max=member_max,
        projects=projects,
        overdue_tasks=overdue_tasks,
        upcoming=upcoming,
        activities=get_team_activities(team_id, 6),
    )


@app.get("/my-tasks")
@login_required
def my_tasks():
    """Bana atanan görevler: TÜM ekiplerimden, tarihe göre bölümlenmiş.

    ?f=today verilirse yalnızca gecikmiş ve bugünkü görevler gösterilir.
    Yalnızca kullanıcının üyesi olduğu ekiplerin görevleri gelir.
    """
    only_today = request.args.get("f") == "today"
    uid = session["user_id"]

    rows = get_db().execute(
        """
        SELECT t.*, p.name AS project_name, te.name AS team_name
        FROM tasks t
        JOIN projects p ON p.id = t.project_id
        JOIN teams te ON te.id = t.team_id
        JOIN team_members m ON m.team_id = t.team_id AND m.user_id = ?
        WHERE t.assigned_to = ?
        ORDER BY (t.due_date IS NULL), t.due_date ASC,
                 CASE t.priority WHEN 'Yüksek' THEN 0 WHEN 'Orta' THEN 1 ELSE 2 END,
                 t.title COLLATE NOCASE
        """,
        (uid, uid),
    ).fetchall()
    tasks = [enrich_task(dict(r)) for r in rows]

    today = date.today().isoformat()
    week_end = (date.today() + timedelta(days=7)).isoformat()
    buckets = {key: [] for key in ("overdue", "today", "week", "later", "nodate", "done")}

    for t in tasks:
        if t["status"] == "Tamamlandı":
            buckets["done"].append(t)
        elif not t["due_date"]:
            buckets["nodate"].append(t)
        elif t["due_date"] < today:
            buckets["overdue"].append(t)
        elif t["due_date"] == today:
            buckets["today"].append(t)
        elif t["due_date"] <= week_end:
            buckets["week"].append(t)
        else:
            buckets["later"].append(t)

    buckets["done"].sort(key=lambda t: t["completed_at"] or "", reverse=True)
    buckets["done"] = buckets["done"][:10]

    order = [
        ("overdue", "Gecikmiş", "alert-triangle"),
        ("today", "Bugün", "sun"),
        ("week", "Bu hafta", "calendar"),
        ("later", "Daha sonra", "clock"),
        ("nodate", "Tarihsiz", "circle-dashed"),
        ("done", "Tamamlanan", "check-circle"),
    ]
    if only_today:
        order = order[:2]

    sections = [
        {"key": key, "label": label, "icon": icon_name, "tasks": buckets[key]}
        for key, label, icon_name in order
    ]
    open_total = sum(len(buckets[k]) for k in ("overdue", "today", "week", "later", "nodate"))

    return render_template(
        "my_tasks.html",
        sections=sections,
        only_today=only_today,
        open_total=open_total,
        overdue_total=len(buckets["overdue"]),
        today_total=len(buckets["today"]),
    )


# ---------------------------------------------------------------------------
# Projeler
# ---------------------------------------------------------------------------
@app.post("/teams/<int:team_id>/projects")
@login_required
def create_project(team_id):
    require_member(team_id)

    name = request.form.get("name", "").strip()
    description = request.form.get("description", "").strip()

    if not name:
        flash("Proje adı boş olamaz.", "error")
    else:
        db = get_db()
        db.execute(
            "INSERT INTO projects (team_id, name, description, created_by) "
            "VALUES (?, ?, ?, ?)",
            (team_id, name, description, session["user_id"]),
        )
        log_activity(team_id, "project_created", f'"{name}" projesini oluşturdu.')
        db.commit()
        flash("Proje eklendi.", "success")

    return redirect(url_for("team_page", team_id=team_id))


# ---------------------------------------------------------------------------
# Görevler
# ---------------------------------------------------------------------------
@app.post("/teams/<int:team_id>/tasks")
@login_required
def create_task(team_id):
    require_member(team_id)

    db = get_db()
    data, errors = parse_task_form(db, team_id)

    back_url = safe_next(url_for("team_page", team_id=team_id))

    if errors:
        for error in errors:
            flash(error, "error")
        return redirect(back_url)

    # Görev doğrudan "Tamamlandı" durumunda eklendiyse takip bilgisi dolsun
    tamamlandi = data["status"] == "Tamamlandı"
    completed_by = session["user_id"] if tamamlandi else None
    completed_at = now_str() if tamamlandi else None

    cursor = db.execute(
        """
        INSERT INTO tasks
            (team_id, project_id, title, description, category, priority,
             due_date, status, assigned_to, created_by, created_at,
             completed_by, completed_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            team_id, data["project_id"], data["title"], data["description"],
            data["category"], data["priority"], data["due_date"], data["status"],
            data["assigned_to"], session["user_id"], now_str(),
            completed_by, completed_at,
        ),
    )
    log_activity(
        team_id, "task_created",
        f'"{data["title"]}" görevini oluşturdu.', cursor.lastrowid,
    )
    db.commit()

    flash("Görev eklendi.", "success")
    return redirect(back_url)


@app.route("/tasks/<int:task_id>/edit", methods=["GET", "POST"])
@login_required
def edit_task(task_id):
    task = get_task_for_user(task_id)
    team_id = task["team_id"]
    db = get_db()

    if request.method == "POST":
        data, errors = parse_task_form(db, team_id)

        if errors:
            for error in errors:
                flash(error, "error")
            return redirect(url_for("edit_task", task_id=task_id))

        # Tamamlanma takibini otomatik yönet
        completed_by = task["completed_by"]
        completed_at = task["completed_at"]

        if data["status"] == "Tamamlandı":
            # Durum yeni tamamlandıysa veya daha önce kim tamamladığı boşsa doldur
            if task["status"] != "Tamamlandı" or completed_by is None:
                completed_by = session["user_id"]
                completed_at = now_str()
        else:
            # Görev yeniden açıldıysa tamamlanma bilgisini temizle
            completed_by = None
            completed_at = None

        db.execute(
            """
            UPDATE tasks SET
                project_id = ?, title = ?, description = ?, category = ?,
                priority = ?, due_date = ?, status = ?, assigned_to = ?,
                completed_by = ?, completed_at = ?
            WHERE id = ?
            """,
            (
                data["project_id"], data["title"], data["description"],
                data["category"], data["priority"], data["due_date"],
                data["status"], data["assigned_to"],
                completed_by, completed_at, task_id,
            ),
        )

        log_activity(
            team_id, "task_updated",
            f'"{data["title"]}" görevini güncelledi.', task_id,
        )
        if data["status"] != task["status"]:
            log_activity(
                team_id, "status_changed",
                f'"{data["title"]}" görevini {task["status"]} → {data["status"]} olarak değiştirdi.',
                task_id,
            )

        db.commit()

        flash("Görev güncellendi.", "success")
        return redirect(url_for("team_page", team_id=team_id))

    projects = db.execute(
        "SELECT * FROM projects WHERE team_id = ? ORDER BY name COLLATE NOCASE",
        (team_id,),
    ).fetchall()

    members = db.execute(
        """
        SELECT u.id, u.name, tm.role
        FROM team_members tm
        JOIN users u ON u.id = tm.user_id
        WHERE tm.team_id = ?
        ORDER BY u.name COLLATE NOCASE
        """,
        (team_id,),
    ).fetchall()

    # Takip bilgilerinde isim göstermek için oluşturan ve tamamlayan kişileri bul
    creator = db.execute(
        "SELECT name FROM users WHERE id = ?", (task["created_by"],)
    ).fetchone()
    completer = None
    if task["completed_by"]:
        completer = db.execute(
            "SELECT name FROM users WHERE id = ?", (task["completed_by"],)
        ).fetchone()

    return render_template(
        "task_edit.html",
        task=task,
        projects=projects,
        members=members,
        priorities=PRIORITIES,
        statuses=STATUSES,
        creator_name=creator["name"] if creator else "-",
        completer_name=completer["name"] if completer else "-",
    )


@app.post("/tasks/<int:task_id>/toggle")
@login_required
def toggle_task(task_id):
    """Görevi tamamlandı olarak işaretler veya yeniden açar."""
    task = get_task_for_user(task_id)

    if task["status"] == "Tamamlandı":
        apply_status_change(task, "Yapılacak")
        flash("Görev yeniden açıldı.", "info")
    else:
        apply_status_change(task, "Tamamlandı")
        flash("Görev tamamlandı olarak işaretlendi.", "success")

    return redirect(url_for("team_page", team_id=task["team_id"]))


@app.post("/tasks/<int:task_id>/move")
@login_required
def move_task(task_id):
    """Kanban panosunda görevi başka bir sütuna taşır (JSON yanıt).

    JavaScript bu adrese gönderim yapar; yanıt gelince sayfa yenilenir.
    """
    task = get_task_for_user(task_id)   # üyelik kontrolü burada yapılır

    data = request.get_json(silent=True) or request.form
    new_status = (data.get("status") or "").strip()

    if new_status not in STATUSES:
        return jsonify(ok=False, error="Geçersiz durum."), 400

    apply_status_change(task, new_status)
    return jsonify(ok=True, status=new_status)


@app.get("/tasks/<int:task_id>")
@login_required
def task_detail(task_id):
    """Görevin tüm bilgilerini, yorumlarını ve etkinliklerini gösterir."""
    get_task_for_user(task_id)          # üyelik kontrolü
    db = get_db()

    row = db.execute(
        """
        SELECT t.*,
               p.name  AS project_name,
               c.name  AS creator_name,
               co.name AS completer_name,
               a.name  AS assignee_name,
               (SELECT COUNT(*) FROM comments WHERE task_id = t.id) AS comment_count
        FROM tasks t
        JOIN projects p     ON p.id  = t.project_id
        JOIN users c        ON c.id  = t.created_by
        LEFT JOIN users co  ON co.id = t.completed_by
        LEFT JOIN users a   ON a.id  = t.assigned_to
        WHERE t.id = ?
        """,
        (task_id,),
    ).fetchone()

    task = enrich_task(dict(row))

    comments = db.execute(
        """
        SELECT cm.*, u.name AS user_name
        FROM comments cm
        LEFT JOIN users u ON u.id = cm.user_id
        WHERE cm.task_id = ?
        ORDER BY cm.id ASC
        """,
        (task_id,),
    ).fetchall()

    activities = get_task_activities(task_id)

    return render_template(
        "task_detail.html",
        task=task,
        comments=comments,
        activities=activities,
    )


@app.post("/tasks/<int:task_id>/comments")
@login_required
def add_comment(task_id):
    """Göreve yorum ekler."""
    task = get_task_for_user(task_id)
    body = request.form.get("body", "").strip()

    if not body:
        flash("Yorum metni boş olamaz.", "error")
    elif len(body) > 2000:
        flash("Yorum en fazla 2000 karakter olabilir.", "error")
    else:
        db = get_db()
        db.execute(
            "INSERT INTO comments (task_id, user_id, body) VALUES (?, ?, ?)",
            (task_id, session["user_id"], body),
        )
        log_activity(
            task["team_id"], "comment_added",
            f'"{task["title"]}" görevine yorum yaptı.', task_id,
        )
        db.commit()
        flash("Yorum eklendi.", "success")

    return redirect(
        url_for("task_detail", task_id=task_id, _anchor="yorumlar")
    )


@app.post("/tasks/<int:task_id>/delete")
@login_required
def delete_task(task_id):
    task = get_task_for_user(task_id)
    db = get_db()

    # Görev silinse de etkinlik kaydı kalsın (task_id otomatik NULL olur)
    log_activity(
        task["team_id"], "task_deleted",
        f'"{task["title"]}" görevini sildi.', task_id,
    )
    db.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    db.commit()

    flash("Görev silindi.", "success")
    return redirect(url_for("team_page", team_id=task["team_id"]))


# ---------------------------------------------------------------------------
# Sağlık kontrolü (Docker / yük dengeleyici için)
# ---------------------------------------------------------------------------
@app.get("/healthz")
def healthz():
    """Uygulama ve veritabanı ayakta mı? Kimlik doğrulaması gerektirmez."""
    get_db().execute("SELECT 1").fetchone()
    return jsonify(status="ok")


# ---------------------------------------------------------------------------
# Hata sayfaları
# ---------------------------------------------------------------------------
@app.errorhandler(403)
def forbidden(error):
    return render_template(
        "error.html",
        code=403,
        message="Bu ekibin verilerini görme yetkiniz yok. Yalnızca üyesi olduğunuz ekiplere erişebilirsiniz.",
    ), 403


@app.errorhandler(400)
def bad_request(error):
    return render_template(
        "error.html",
        code=400,
        message="İstek doğrulanamadı. Sayfayı yenileyip tekrar deneyin.",
    ), 400


@app.errorhandler(404)
def not_found(error):
    return render_template(
        "error.html",
        code=404,
        message="Aradığınız sayfa veya kayıt bulunamadı.",
    ), 404


# ---------------------------------------------------------------------------
# Uygulamayı başlat
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    # Debug modu sadece geliştirme içindir; hataları tarayıcıda gösterir.
    # Açmak için .env dosyasına FLASK_DEBUG=1 yazın. Varsayılan: kapalı.
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")  # http://127.0.0.1:5000
