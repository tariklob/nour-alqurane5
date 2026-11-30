import os, sqlite3, secrets
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, abort
from werkzeug.security import generate_password_hash, check_password_hash
from quran_data import SURAHS

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DATABASE_PATH", os.path.join(APP_DIR, "qaida.db"))

# --- Persistance -----------------------------------------------------------
# Sur Render, le disque d'un service web est éphémère : un fichier SQLite local
# est effacé à chaque redéploiement, redémarrage ou mise en veille.
# Si DATABASE_URL est défini (PostgreSQL), les données y sont stockées durablement.
# Sinon, repli sur SQLite (développement local, ou disque persistant via DATABASE_PATH).
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = "postgresql://" + DATABASE_URL[len("postgres://"):]
USE_PG = DATABASE_URL.startswith("postgresql://")
if USE_PG:
    import psycopg
    from psycopg.rows import dict_row
    INTEGRITY_ERRORS = (sqlite3.IntegrityError, psycopg.IntegrityError)
    NOW = "to_char(now() at time zone 'utc','YYYY-MM-DD HH24:MI:SS')"
else:
    INTEGRITY_ERRORS = (sqlite3.IntegrityError,)
    NOW = "CURRENT_TIMESTAMP"

class Conn:
    """Connexion unifiée SQLite / PostgreSQL : placeholders ?, validation et fermeture automatiques."""
    def __init__(self):
        if USE_PG:
            self.raw = psycopg.connect(DATABASE_URL, row_factory=dict_row)
        else:
            self.raw = sqlite3.connect(DB_PATH)
            self.raw.row_factory = sqlite3.Row
    def execute(self, sql, params=()):
        if USE_PG:
            sql = sql.replace("?", "%s")
        return self.raw.execute(sql.replace("{NOW}", NOW), params)
    def __enter__(self): return self
    def __exit__(self, et, ev, tb):
        try:
            if et is None: self.raw.commit()
            else: self.raw.rollback()
        finally:
            self.raw.close()
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "CHANGE-ME-before-deployment")
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                  SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "0") == "1")

LESSONS = [
    ("Les lettres isolées", ["ا","ب","ت","ث","ج","ح","خ","د","ذ","ر"]),
    ("La Fatha", ["بَ","تَ","ثَ","جَ","حَ","خَ","دَ","رَ","سَ","مَ"]),
    ("La Kasra", ["بِ","تِ","ثِ","جِ","حِ","خِ","دِ","رِ","سِ","مِ"]),
    ("La Damma", ["بُ","تُ","ثُ","جُ","حُ","خُ","دُ","رُ","سُ","مُ"]),
    ("Combiner les voyelles", ["بَتَ","سَمَ","كَتَبَ","جَلَسَ","سُمِعَ","عَلِمَ","حَسُنَ","مَنَعَ"]),
    ("Les tanwîn", ["بً","بٍ","بٌ","تً","تٍ","تٌ","كِتَابٌ","قَلَمٌ"]),
    ("Les prolongations", ["بَا","بِي","بُو","تَا","تِي","تُو","قَالَ","نُورٌ"]),
    ("Le Sukûn", ["أَبْ","أَتْ","بَتْ","مِنْ","عَنْ","هَلْ","يَكْتُبُ"]),
    ("La Chadda", ["بَّ","تَّ","رَّ","مُحَمَّدٌ","رَبِّ","ثُمَّ","إِنَّ"]),
    ("Mélange et consolidation", ["بَتَ","سُمِعَ","مُحَمَّدٌ","كَتَبَ","قَالَ","مِنْ","ثُمَّ","كِتَابٌ"])
]

def db():
    return Conn()

def init_db():
    teacher_user = os.environ.get("TEACHER_USERNAME", "professeur").strip().lower()
    teacher_pass = os.environ.get("TEACHER_PASSWORD")
    PK = "SERIAL PRIMARY KEY" if USE_PG else "INTEGER PRIMARY KEY AUTOINCREMENT"
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS users(
            id {PK}, username TEXT UNIQUE NOT NULL,
            display_name TEXT NOT NULL, password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('teacher','student')),
            must_change_password INTEGER NOT NULL DEFAULT 0,
            created_at TEXT DEFAULT ({NOW}))""".replace("{PK}", PK))
        c.execute("""CREATE TABLE IF NOT EXISTS progress(
            id {PK}, student_id INTEGER NOT NULL,
            lesson_index INTEGER NOT NULL, exercise_index INTEGER NOT NULL,
            attempts INTEGER NOT NULL DEFAULT 0, successes INTEGER NOT NULL DEFAULT 0,
            last_result INTEGER NOT NULL DEFAULT 0, updated_at TEXT DEFAULT ({NOW}),
            UNIQUE(student_id, lesson_index, exercise_index),
            FOREIGN KEY(student_id) REFERENCES users(id))""".replace("{PK}", PK))
        c.execute("""CREATE TABLE IF NOT EXISTS quran_progress(
            student_id INTEGER NOT NULL, surah INTEGER NOT NULL, verse INTEGER NOT NULL,
            updated_at TEXT DEFAULT ({NOW}),
            PRIMARY KEY(student_id, surah, verse),
            FOREIGN KEY(student_id) REFERENCES users(id))""")
    if teacher_pass:
        try:
            with db() as c:
                if not c.execute("SELECT id FROM users WHERE username=?", (teacher_user,)).fetchone():
                    c.execute("INSERT INTO users(username,display_name,password_hash,role) VALUES(?,?,?,'teacher')",
                              (teacher_user, "Professeur", generate_password_hash(teacher_pass)))
        except INTEGRITY_ERRORS:
            pass  # un autre worker gunicorn l'a créé en même temps

def current_user():
    if "user_id" not in session: return None
    with db() as c:
        return c.execute("SELECT * FROM users WHERE id=?", (session["user_id"],)).fetchone()

def login_required(fn):
    @wraps(fn)
    def wrapped(*a, **kw):
        if not current_user(): return redirect(url_for("login"))
        return fn(*a, **kw)
    return wrapped

def teacher_required(fn):
    @wraps(fn)
    def wrapped(*a, **kw):
        u=current_user()
        if not u: return redirect(url_for("login"))
        if u["role"] != "teacher": abort(403)
        return fn(*a, **kw)
    return wrapped

@app.before_request
def csrf_guard():
    if request.method == "POST":
        token = session.get("csrf_token")
        sent = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
        if not token or not sent or not secrets.compare_digest(token, sent):
            abort(400, "Jeton de sécurité invalide. Rechargez la page.")

@app.context_processor
def inject():
    if "csrf_token" not in session: session["csrf_token"] = secrets.token_urlsafe(32)
    return {"csrf_token": session["csrf_token"], "user": current_user()}

@app.route("/")
def home():
    return redirect(url_for("dashboard") if current_user() else url_for("login"))

@app.route("/connexion", methods=["GET","POST"])
def login():
    if request.method=="POST":
        username=request.form.get("username","").strip().lower()
        password=request.form.get("password","")
        with db() as c: u=c.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
        if u and check_password_hash(u["password_hash"], password):
            session.clear(); session["user_id"]=u["id"]; session["csrf_token"]=secrets.token_urlsafe(32)
            return redirect(url_for("change_password") if u["must_change_password"] else url_for("dashboard"))
        flash("Identifiant ou mot de passe incorrect.", "error")
    return render_template("login.html")

@app.route("/deconnexion", methods=["POST"])
@login_required
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/tableau-de-bord")
@login_required
def dashboard():
    u=current_user()
    if u["must_change_password"]: return redirect(url_for("change_password"))
    if u["role"]=="teacher": return redirect(url_for("teacher_dashboard"))
    with db() as c:
        rows=c.execute("SELECT * FROM progress WHERE student_id=? ORDER BY lesson_index,exercise_index", (u["id"],)).fetchall()
    summary={}
    for r in rows:
        s=summary.setdefault(r["lesson_index"], {"attempts":0,"successes":0})
        s["attempts"]+=r["attempts"]; s["successes"]+=r["successes"]
    return render_template("student.html", lessons=LESSONS, summary=summary, quran_learned=quran_counts(u["id"]))

def quran_counts(student_id):
    """Nombre de versets appris par sourate : {numéro de sourate: nombre}."""
    with db() as c:
        rows = c.execute("SELECT surah, COUNT(*) n FROM quran_progress WHERE student_id=? GROUP BY surah", (student_id,)).fetchall()
    return {r["surah"]: r["n"] for r in rows}

@app.route("/coran")
@login_required
def coran():
    u = current_user()
    if u["must_change_password"]: return redirect(url_for("change_password"))
    cfg = {"userId": u["id"], "canSave": u["role"] == "student", "csrf": session.get("csrf_token"),
           "saveUrl": url_for("coran_progress"), "sur": [list(x) for x in SURAHS]}
    return render_template("coran.html", cfg=cfg, title="Coran – Apprentissage")

@app.route("/api/coran/progression", methods=["GET", "POST"])
@login_required
def coran_progress():
    u = current_user()
    if request.method == "GET":
        if u["role"] != "student": return jsonify(learned={})
        with db() as c:
            rows = c.execute("SELECT surah, verse FROM quran_progress WHERE student_id=? ORDER BY surah, verse", (u["id"],)).fetchall()
        out = {}
        for r in rows: out.setdefault(str(r["surah"]), []).append(r["verse"])
        return jsonify(learned=out)
    if u["role"] != "student": abort(403)
    d = request.get_json(silent=True) or {}
    sn, vn, val = d.get("surah"), d.get("verse"), d.get("learned")
    if not isinstance(sn, int) or isinstance(sn, bool) or not isinstance(vn, int) or isinstance(vn, bool) or not isinstance(val, bool):
        return jsonify(error="Données invalides"), 400
    if not (1 <= sn <= len(SURAHS)) or not (1 <= vn <= SURAHS[sn-1][0]): return jsonify(error="Verset inconnu"), 400
    with db() as c:
        if val:
            c.execute("INSERT INTO quran_progress(student_id,surah,verse,updated_at) VALUES(?,?,?,{NOW}) ON CONFLICT(student_id,surah,verse) DO UPDATE SET updated_at={NOW}", (u["id"], sn, vn))
        else:
            c.execute("DELETE FROM quran_progress WHERE student_id=? AND surah=? AND verse=?", (u["id"], sn, vn))
    return jsonify(saved=True)

TOTAL_EXERCISES = sum(len(l[1]) for l in LESSONS)

def exercise_stats(rows):
    """Synthèse des exercices d'un élève à partir de ses lignes de la table progress."""
    att = sum(r["attempts"] for r in rows); suc = sum(r["successes"] for r in rows)
    return {"attempts": att, "successes": suc, "rate": round(100*suc/att) if att else 0,
            "exercises": len(rows), "mastered": sum(1 for r in rows if r["last_result"]),
            "lessons": len({r["lesson_index"] for r in rows}),
            "updated": max((r["updated_at"] or "" for r in rows), default="")}

def quran_summary(rows):
    """Synthèse Coran d'un élève : rows = lignes (surah, n, updated) de quran_progress groupées par sourate."""
    done, part = [], []
    for r in rows:
        total = SURAHS[r["surah"]-1][0]
        item = {"n": r["surah"], "fr": SURAHS[r["surah"]-1][2], "ar": SURAHS[r["surah"]-1][1],
                "learned": r["n"], "total": total, "pct": round(100*r["n"]/total), "updated": r["updated"] or ""}
        (done if r["n"] >= total else part).append(item)
    done.sort(key=lambda x: x["n"]); part.sort(key=lambda x: x["updated"], reverse=True)
    return {"done": done, "part": part, "current": part[0] if part else None,
            "verses": sum(r["n"] for r in rows), "updated": max((r["updated"] or "" for r in rows), default="")}

@app.template_filter("fdate")
def fdate(v):
    """Date UTC de SQLite -> JJ/MM/AAAA HH:MM (heure de Paris)."""
    if not v: return "Aucune activité"
    try:
        d = datetime.strptime(v[:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
        try: d = d.astimezone(ZoneInfo("Europe/Paris"))
        except Exception: pass
        return d.strftime("%d/%m/%Y %H:%M")
    except ValueError:
        return v

@app.route("/professeur")
@teacher_required
def teacher_dashboard():
    with db() as c:
        students=c.execute("SELECT id,username,display_name,created_at FROM users WHERE role='student' ORDER BY display_name").fetchall()
        prog=c.execute("SELECT * FROM progress").fetchall()
        qrows=c.execute("SELECT student_id, surah, COUNT(*) n, MAX(updated_at) updated FROM quran_progress GROUP BY student_id, surah ORDER BY surah").fetchall()
    byp, byq = {}, {}
    for r in prog: byp.setdefault(r["student_id"], []).append(r)
    for r in qrows: byq.setdefault(r["student_id"], []).append(r)
    info = {}
    for st in students:
        e = exercise_stats(byp.get(st["id"], [])); q = quran_summary(byq.get(st["id"], []))
        info[st["id"]] = {"ex": e, "q": q, "last": max(e["updated"], q["updated"])}
    return render_template("teacher.html", students=students, info=info, total_exercises=TOTAL_EXERCISES, total_lessons=len(LESSONS))

@app.route("/eleves/creer", methods=["POST"])
@teacher_required
def create_student():
    username=request.form.get("username","").strip().lower()
    display=request.form.get("display_name","").strip()
    if not username or not display or len(username)>40 or len(display)>80:
        flash("Renseignez un identifiant et un nom (formats courts).", "error")
        return redirect(url_for("teacher_dashboard"))
    temp=secrets.token_urlsafe(9)
    try:
        with db() as c:
            c.execute("INSERT INTO users(username,display_name,password_hash,role,must_change_password) VALUES(?,?,?,'student',1)",
                      (username, display, generate_password_hash(temp)))
        session["new_student_credentials"]={"username":username,"password":temp}
        flash("Compte élève créé. Communiquez le mot de passe temporaire en privé.", "success")
    except INTEGRITY_ERRORS:
        flash("Cet identifiant existe déjà. Choisissez-en un autre.", "error")
    return redirect(url_for("teacher_dashboard"))

@app.route("/eleves/<int:student_id>")
@teacher_required
def student_detail(student_id):
    with db() as c:
        student=c.execute("SELECT id,username,display_name FROM users WHERE id=? AND role='student'", (student_id,)).fetchone()
        rows=c.execute("SELECT * FROM progress WHERE student_id=? ORDER BY lesson_index,exercise_index", (student_id,)).fetchall()
        qrows=c.execute("SELECT surah, COUNT(*) n, MAX(updated_at) updated FROM quran_progress WHERE student_id=? GROUP BY surah ORDER BY surah", (student_id,)).fetchall()
    if not student: abort(404)
    per_lesson=[]
    for li,(title,items) in enumerate(LESSONS):
        lr=[r for r in rows if r["lesson_index"]==li]
        per_lesson.append({"i":li,"title":title,"total":len(items),"stats":exercise_stats(lr)})
    return render_template("detail.html", student=student, rows=rows, lessons=LESSONS, ex=exercise_stats(rows),
                           per_lesson=per_lesson, q=quran_summary(qrows), total_exercises=TOTAL_EXERCISES)

@app.route("/mot-de-passe", methods=["GET","POST"])
@login_required
def change_password():
    if request.method=="POST":
        old=request.form.get("old_password","")
        new=request.form.get("new_password","")
        u=current_user()
        if not check_password_hash(u["password_hash"], old):
            flash("Mot de passe actuel incorrect.", "error")
        elif len(new)<12:
            flash("Choisissez un mot de passe d'au moins 12 caractères.", "error")
        else:
            with db() as c:
                c.execute("UPDATE users SET password_hash=?,must_change_password=0 WHERE id=?",
                          (generate_password_hash(new),u["id"]))
            flash("Mot de passe modifié.", "success")
            return redirect(url_for("dashboard"))
    return render_template("change_password.html")

@app.route("/api/progression", methods=["POST"])
@login_required
def save_progress():
    u=current_user()
    if u["role"]!="student": abort(403)
    data=request.get_json(silent=True) or {}
    li=data.get("lesson_index"); ei=data.get("exercise_index"); ok=data.get("success")
    if not isinstance(li,int) or not isinstance(ei,int) or not isinstance(ok,bool): return jsonify(error="Données invalides"),400
    if not (0<=li<len(LESSONS)) or not (0<=ei<len(LESSONS[li][1])): return jsonify(error="Exercice inconnu"),400
    with db() as c:
        c.execute("""INSERT INTO progress(student_id,lesson_index,exercise_index,attempts,successes,last_result,updated_at)
          VALUES(?,?,?,?,?,?,{NOW})
          ON CONFLICT(student_id,lesson_index,exercise_index) DO UPDATE SET
          attempts=progress.attempts+1,successes=progress.successes+excluded.successes,last_result=excluded.last_result,updated_at={NOW}""",
          (u["id"],li,ei,1,1 if ok else 0,1 if ok else 0))
    return jsonify(saved=True)

@app.route("/sante")
def health(): return {"status":"ok"}

init_db()
if __name__=="__main__":
    app.run(host="127.0.0.1",port=int(os.environ.get("PORT",5000)),debug=False)
