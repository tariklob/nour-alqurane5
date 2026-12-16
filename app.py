import os, sqlite3, secrets
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from functools import wraps
from flask import send_file, Flask, render_template, request, redirect, url_for, session, flash, jsonify, abort
from werkzeug.security import generate_password_hash, check_password_hash
from quran_data import SURAHS
from madania_data import LESSONS as MAD, PLAYLIST_ID, PLAYLIST_URL, PASS_PCT, VIDEOS
import re as _re
from arabe_data import COURS as ARABE, levels as arabe_levels
import random as _random
import json as _json


def video_id_for(idx):
    """Identifiant YouTube du chapitre idx (accepte un ID nu ou un lien youtu.be / watch?v= / embed/)."""
    raw = (VIDEOS[idx] if idx < len(VIDEOS) else "") or ""
    raw = raw.strip()
    if not raw:
        return ""
    m = _re.search(r"(?:youtu\.be/|[?&]v=|/embed/|/shorts/)([A-Za-z0-9_-]{11})", raw)
    if m:
        return m.group(1)
    return raw if _re.fullmatch(r"[A-Za-z0-9_-]{11}", raw) else ""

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
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS madania_progress(
            student_id INTEGER NOT NULL, lesson_index INTEGER NOT NULL,
            best_score INTEGER NOT NULL DEFAULT 0, last_score INTEGER NOT NULL DEFAULT 0,
            attempts INTEGER NOT NULL DEFAULT 0, validated INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT DEFAULT ({NOW}),
            PRIMARY KEY(student_id, lesson_index),
            FOREIGN KEY(student_id) REFERENCES users(id))""")
        c.execute("""CREATE TABLE IF NOT EXISTS madania_attempts(
            id {PK}, student_id INTEGER NOT NULL, lesson_index INTEGER NOT NULL,
            correct INTEGER NOT NULL, total INTEGER NOT NULL, score INTEGER NOT NULL,
            created_at TEXT DEFAULT ({NOW}),
            FOREIGN KEY(student_id) REFERENCES users(id))""".replace("{PK}", PK))
    BLOB = "BYTEA" if USE_PG else "BLOB"
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS jarr_phrases(
            id {PK}, k TEXT NOT NULL, before TEXT NOT NULL, rest TEXT NOT NULL, sent TEXT UNIQUE NOT NULL,
            fr TEXT NOT NULL, hl_start INTEGER NOT NULL, hl_len INTEGER NOT NULL, created_at TEXT DEFAULT ({NOW}))""".replace("{PK}", PK))
        c.execute("""CREATE TABLE IF NOT EXISTS jarr_audio(
            text_key TEXT PRIMARY KEY, mime TEXT NOT NULL, data {BLOB} NOT NULL, updated_at TEXT DEFAULT ({NOW}))""".replace("{BLOB}", BLOB))
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS harfy_words(
            id {PK}, ar TEXT UNIQUE NOT NULL, fr TEXT NOT NULL, created_at TEXT DEFAULT ({NOW}))""".replace("{PK}", PK))
        c.execute("""CREATE TABLE IF NOT EXISTS creature_words(
            id {PK}, ar TEXT UNIQUE NOT NULL, fr TEXT NOT NULL, created_at TEXT DEFAULT ({NOW}))""".replace("{PK}", PK))
        c.execute("""CREATE TABLE IF NOT EXISTS conj_verbs(
            id {PK}, root TEXT UNIQUE NOT NULL, vowel TEXT NOT NULL, fr TEXT NOT NULL, created_at TEXT DEFAULT ({NOW}))""".replace("{PK}", PK))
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

def _student_ctx(u):
    with db() as c:
        rows=c.execute("SELECT * FROM progress WHERE student_id=? ORDER BY lesson_index,exercise_index", (u["id"],)).fetchall()
    summary={}
    for r in rows:
        s=summary.setdefault(r["lesson_index"], {"attempts":0,"successes":0})
        s["attempts"]+=r["attempts"]; s["successes"]+=r["successes"]
    mrows = madania_rows(u["id"])
    return dict(lessons=LESSONS, summary=summary, quran_learned=quran_counts(u["id"]),
                mad_done=sum(1 for r in mrows.values() if r["validated"]), mad_total=len(MAD))

@app.route("/tableau-de-bord")
@login_required
def dashboard():
    u=current_user()
    if u["must_change_password"]: return redirect(url_for("change_password"))
    if u["role"]=="teacher": return redirect(url_for("teacher_dashboard"))
    return render_template("student.html", **_student_ctx(u))

@app.route("/lire-ecrire")
@login_required
def lire_ecrire():
    u=current_user()
    if u["must_change_password"]: return redirect(url_for("change_password"))
    ctx = _student_ctx(u)
    seen = [i for i in range(len(LESSONS)) if ctx["summary"].get(i, {}).get("attempts", 0) > 0] or list(range(len(LESSONS)))
    words = sorted({w for i in seen for w in LESSONS[i][1]})
    rnd = _random.Random(u["id"] * 100000 + datetime.now().toordinal())
    dictee = rnd.sample(words, min(8, len(words)))
    return render_template("lire_ecrire.html", **ctx, dictee=dictee, title="Lire et écrire")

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


# ---------------------------------------------------------------------------
# Al Madaniyya : 12 chapitres (vidéo + QCM), validation à PASS_PCT %
# ---------------------------------------------------------------------------
def madania_rows(student_id):
    """{indice de chapitre: ligne madania_progress} d'un élève."""
    with db() as c:
        rows = c.execute("SELECT * FROM madania_progress WHERE student_id=?", (student_id,)).fetchall()
    return {r["lesson_index"]: r for r in rows}

def madania_summary(rows):
    """Synthèse (liste de lignes madania_progress) pour le tableau de bord professeur."""
    done = sorted(r["lesson_index"] + 1 for r in rows if r["validated"])
    started = [r for r in rows if r["attempts"]]
    return {"done": done, "n_done": len(done), "started": len(started), "attempts": sum(r["attempts"] for r in rows),
            "avg": round(sum(r["best_score"] for r in started) / len(started)) if started else 0,
            "updated": max((r["updated_at"] or "" for r in rows), default="")}

def _level_info(u):
    """Niveau débloqué (1 par semaine depuis la création du compte) + date de déblocage de chaque niveau."""
    d = u["created_at"]
    if not isinstance(d, datetime):
        try: d = datetime.fromisoformat(str(d)[:19].replace(" ", "T"))
        except Exception: d = datetime.now()
    if d.tzinfo: d = d.astimezone(timezone.utc).replace(tzinfo=None)
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    cur = 10  # tous les niveaux sont ouverts
    from datetime import timedelta
    return cur, [d + timedelta(days=7 * i) for i in range(10)]

GAMES = {"creature": ("La créature des lettres", "creature_arabe.html", "🐲", "Attrape les bonnes lettres pour nourrir la créature."),
         "jarr": ("Les prépositions (حروف الجر)", "horouf_al_jarr.html", "🧩", "Choisis la bonne préposition : مِنْ، إِلَى، عَنْ، عَلَى، فِي…"),
         "conj": ("La conjugaison (تصريف الأفعال)", "conjugaison.html", "🔄", "Passé, présent, impératif : conjugue les verbes."),
         "harfy": ("Harfy : attrape les lettres", "harfy.html", "🫧", "Lettres, voyelles, mots : attrape les bonnes bulles.")}
# API (préfixe) de chaque jeu connecté à la base ; l'audio du professeur est commun à tous les jeux (/api/jarr/audio)
GAME_API = {"jarr": "/api/jarr", "conj": "/api/conj", "harfy": "/api/harfy"}

@app.route("/arabe/jeux")
@login_required
def arabe_jeux():
    u = current_user()
    if u["must_change_password"]: return redirect(url_for("change_password"))
    return render_template("arabe.html", mode="games", course=None, games=GAMES)

@app.route("/arabe/jeux/<name>")
@login_required
def arabe_jeu(name):
    u = current_user()
    if u["must_change_password"]: return redirect(url_for("change_password"))
    if name not in GAMES: abort(404)
    return render_template("arabe.html", mode="game", course=None, gname=name, game=GAMES[name])

@app.route("/arabe/jeux/<name>/frame")
@login_required
def arabe_jeu_frame(name):
    if name not in GAMES: abort(404)
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "games", GAMES[name][1])
    if name == "creature":
        # La créature : lecture de la voix du professeur (si enregistrée) + bouton 🎤 pour le professeur.
        u = current_user()
        if "csrf_token" not in session: session["csrf_token"] = secrets.token_urlsafe(32)
        cfg = _json.dumps({"api": "/api/creature", "teacher": u["role"] == "teacher", "csrf": session["csrf_token"], "uid": u["id"]})
        with open(path, encoding="utf-8") as f:
            html = f.read().replace('<script src="voix_creature.js"></script>', "").replace("</head>", '<script>window.VOIX_CFG=' + cfg + ';</script><script src="/voix.js"></script></head>', 1)
        resp = app.response_class(html, mimetype="text/html")
        resp.headers["Cache-Control"] = "no-store"
        return resp
    if name not in GAME_API:
        return send_file(path, mimetype="text/html")
    # Le jeu des prépositions reçoit sa configuration (API serveur, rôle, jeton CSRF) : phrases et voix du professeur partagées.
    u = current_user()
    if "csrf_token" not in session: session["csrf_token"] = secrets.token_urlsafe(32)
    cfg = {"api": GAME_API[name], "audio": GAME_API["jarr"], "teacher": u["role"] == "teacher", "csrf": session["csrf_token"], "uid": u["id"]}
    with open(path, encoding="utf-8") as f:
        html = f.read().replace("/*__JARR_CFG__*/null", _json.dumps(cfg).replace("</", "<\\/"))
    resp = app.response_class(html, mimetype="text/html")
    resp.headers["Cache-Control"] = "no-store"
    return resp

@app.route("/voix.js")
def voix_js():
    resp = send_file(os.path.join(os.path.dirname(os.path.abspath(__file__)), "games", "voix.js"), mimetype="application/javascript")
    resp.headers["Cache-Control"] = "no-cache"
    return resp

@app.route("/professeur/voix")
@teacher_required
def teacher_voice():
    """Toutes les voix de l'application : chaque texte lu à voix haute dans un cours ou un jeu peut être remplacé par la voix du professeur."""
    import arabe_data as _ad
    base = os.path.dirname(os.path.abspath(__file__))
    try:
        with open(os.path.join(base, "games", "voix_catalogue.json"), encoding="utf-8") as f: cat = _json.load(f)
    except Exception:
        cat = {}
    try:
        with open(os.path.join(base, "games", "creature_arabe.html"), encoding="utf-8") as f: src = f.read()
        pat = r'"([^"]*[\u0600-\u06FF][^"]*)"'
        easy = _re.findall(pat, src[src.index("const EASY"):src.index("const MID")])
        mid = _re.findall(pat, src[src.index("const MID"):src.index("const ADV_DEMO")])
    except Exception:
        easy, mid = [], []
    with db() as c:
        cw = [r["ar"] for r in c.execute("SELECT ar FROM creature_words ORDER BY id").fetchall()]
        hw = [r["ar"] for r in c.execute("SELECT ar FROM harfy_words ORDER BY id").fetchall()]
        jp = [r["sent"] for r in c.execute("SELECT sent FROM jarr_phrases ORDER BY id").fetchall()]
        cv = [(r["root"], r["vowel"]) for r in c.execute("SELECT root, vowel FROM conj_verbs ORDER BY id").fetchall()]
        keys = [r["text_key"] for r in c.execute("SELECT text_key FROM jarr_audio ORDER BY text_key").fetchall()]
    vw = {"u": _ad.DA, "a": _ad.FA, "i": _ad.KA}
    conj_groups = [(g["verb"], g["forms"]) for g in cat.get("conj", [])]
    for root, v in cv:
        try:
            a_, b_, c_ = root
            conj_groups.append(("Verbe de la classe : " + root, [x for x in _ad.past(a_, b_, c_) + _ad.present(a_, b_, c_, vw[v]) + _ad.imperative(a_, b_, c_, vw[v]) if x]))
        except Exception:
            pass
    sections = [
        ("lire", "✍️", "Lire et écrire", "Lettres, syllabes et mots des leçons et de la dictée.", [(f"{i}. {t}", it) for i, (t, it) in enumerate(LESSONS, 1)]),
        ("creature", "🐲", "La créature des lettres", "Mots des niveaux Facile et Moyen, et mots de la classe du niveau Avancé.",
         [("Niveau 1 · Facile", easy), ("Niveau 2 · Moyen", mid)] + ([("Mots de la classe", cw)] if cw else [])),
        ("harfy", "🫧", "Harfy", "Noms des lettres, mots, syllabes (voyelles, soukoun, chadda, tanwin, madd) et mots de la classe.",
         [("Les 28 lettres", cat.get("harfy_letters", [])), ("Les mots du jeu", cat.get("harfy_words", [])), ("Syllabes : voyelles, tanwin, madd", cat.get("harfy_syl", []))] + ([("Mots de la classe", hw)] if hw else [])),
        ("jarr", "📚", "Les prépositions", "Les 9 prépositions et les phrases du jeu.",
         [("Prépositions et phrases du jeu", cat.get("jarr", []))] + ([("Phrases de la classe", jp)] if jp else [])),
        ("conj", "🔄", "La conjugaison", "Toutes les formes du passé, du présent et de l'impératif de chaque verbe.", conj_groups),
    ]
    known = set()
    for _, _, _, _, groups in sections:
        for _, items in groups: known.update(items)
    others = [k for k in keys if k not in known]
    return render_template("voix_prof.html", sections=sections, others=others, title="Ma voix")

@app.route("/arabe/niveaux")
@login_required
def arabe_niveaux():
    u = current_user()
    if u["must_change_password"]: return redirect(url_for("change_password"))
    cur, dates = _level_info(u)
    lv = [{"n": x["n"], "title": x["title"], "ok": x["n"] <= cur, "date": dates[x["n"] - 1].strftime("%d/%m/%Y")} for x in arabe_levels()]
    return render_template("arabe.html", mode="levels", course=None, lv=lv, cur=cur)

@app.route("/arabe/niveau/<int:n>")
@login_required
def arabe_niveau(n):
    u = current_user()
    if u["must_change_password"]: return redirect(url_for("change_password"))
    cur, dates = _level_info(u)
    if not 1 <= n <= 10: abort(404)
    if n > cur:
        flash("Ce niveau s’ouvrira le %s." % dates[n - 1].strftime("%d/%m/%Y"), "error")
        return redirect(url_for("arabe_niveaux"))
    x = arabe_levels()[n - 1]
    course = {"kind": "niveau", "title": "Niveau %d · %s" % (n, x["title"]), "ar": "", "color": "#7a4fd6", "only_ex": True,
              "screens": [], "ex": [{"title": x["title"], "rows": x["rows"]}]}
    return render_template("arabe.html", mode="level", course=course, cur=cur)

@app.route("/arabe")
@login_required
def arabe():
    u = current_user()
    if u["must_change_password"]: return redirect(url_for("change_password"))
    ctx = _student_ctx(u)
    done = sum(1 for i,(t,items) in enumerate(LESSONS) if ctx["summary"].get(i,{}).get("successes",0) >= len(items))
    return render_template("arabe.html", mode="hub", course=None, le_done=done, le_total=len(LESSONS),
                           mad_done=ctx["mad_done"], mad_total=ctx["mad_total"], cur=_level_info(u)[0])

@app.route("/arabe/grammaire")
@login_required
def arabe_grammaire():
    u = current_user()
    if u["must_change_password"]: return redirect(url_for("change_password"))
    return render_template("arabe.html", mode="sortes", course=None)

@app.route("/arabe/<kind>")
@login_required
def arabe_cours(kind):
    u = current_user()
    if u["must_change_password"]: return redirect(url_for("change_password"))
    if kind not in ARABE: abort(404)
    return render_template("arabe.html", course=ARABE[kind]())

@app.route("/madania")
@login_required
def madania():
    u = current_user()
    if u["must_change_password"]: return redirect(url_for("change_password"))
    if u["role"] != "student":
        flash("Les chapitres Al Madaniyya sont réservés aux élèves. Le suivi se trouve dans le détail de chaque élève.", "success")
        return redirect(url_for("teacher_dashboard"))
    prog = madania_rows(u["id"])
    return render_template("madania.html", lessons=MAD, prog=prog, n_done=sum(1 for r in prog.values() if r["validated"]),
                           pass_pct=PASS_PCT, title="Al Madaniyya")

@app.route("/madania/<int:idx>", methods=["GET", "POST"])
@login_required
def madania_lesson(idx):
    u = current_user()
    if u["must_change_password"]: return redirect(url_for("change_password"))
    if u["role"] != "student": return redirect(url_for("teacher_dashboard"))
    if not 0 <= idx < len(MAD): abort(404)
    lesson, qs = MAD[idx], MAD[idx]["questions"]
    result = None
    if request.method == "POST":
        chosen, marks, correct = {}, [], 0
        for qi, q in enumerate(qs):
            raw = request.form.get(f"q{qi}", "")
            val = int(raw) if raw.isdigit() and int(raw) < len(q[1]) else None
            chosen[qi] = val; good = val == q[2]; marks.append(good); correct += good
        score = round(100 * correct / len(qs)); ok = score >= PASS_PCT
        with db() as c:
            c.execute("""INSERT INTO madania_progress(student_id,lesson_index,best_score,last_score,attempts,validated,updated_at)
                VALUES(?,?,?,?,1,?,{NOW})
                ON CONFLICT(student_id,lesson_index) DO UPDATE SET
                best_score=CASE WHEN excluded.best_score>madania_progress.best_score THEN excluded.best_score ELSE madania_progress.best_score END,
                last_score=excluded.last_score, attempts=madania_progress.attempts+1,
                validated=CASE WHEN excluded.validated>madania_progress.validated THEN excluded.validated ELSE madania_progress.validated END,
                updated_at={NOW}""", (u["id"], idx, score, score, 1 if ok else 0))
            c.execute("INSERT INTO madania_attempts(student_id,lesson_index,correct,total,score) VALUES(?,?,?,?,?)",
                      (u["id"], idx, correct, len(qs), score))
        result = {"score": score, "ok": ok, "correct": correct, "total": len(qs), "marks": marks, "chosen": chosen}
    prog = madania_rows(u["id"]).get(idx)
    return render_template("madania_lesson.html", idx=idx, lesson=lesson, nxt=idx + 1 if idx + 1 < len(MAD) else None, prog=prog, result=result,
                           MAD_N=len(MAD), playlist_id=PLAYLIST_ID, playlist_url=PLAYLIST_URL, video_id=video_id_for(idx), pass_pct=PASS_PCT, title=lesson["title"])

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
        mrows=c.execute("SELECT * FROM madania_progress").fetchall()
    byp, byq, bym = {}, {}, {}
    for r in mrows: bym.setdefault(r["student_id"], []).append(r)
    for r in prog: byp.setdefault(r["student_id"], []).append(r)
    for r in qrows: byq.setdefault(r["student_id"], []).append(r)
    info = {}
    for st in students:
        e = exercise_stats(byp.get(st["id"], [])); q = quran_summary(byq.get(st["id"], []))
        m = madania_summary(bym.get(st["id"], []))
        info[st["id"]] = {"ex": e, "q": q, "m": m, "last": max(e["updated"], q["updated"], m["updated"])}
    return render_template("teacher.html", students=students, info=info, total_exercises=TOTAL_EXERCISES, total_lessons=len(LESSONS), mad_total=len(MAD))

@app.route("/eleves/creer", methods=["POST"])
@teacher_required
def create_student():
    username=request.form.get("username","").strip().lower()
    display=request.form.get("display_name","").strip()
    if not username or not display or len(username)>40 or len(display)>80:
        flash("Renseignez un identifiant et un nom (formats courts).", "error")
        return redirect(url_for("teacher_dashboard"))
    temp=request.form.get("password","").strip()
    if len(temp) < 6 or len(temp) > 64:
        flash("Choisissez un mot de passe initial de 6 à 64 caractères.", "error")
        return redirect(url_for("teacher_dashboard"))
    session["default_pw"]=temp  # pré-rempli pour les prochains comptes
    try:
        with db() as c:
            c.execute("INSERT INTO users(username,display_name,password_hash,role,must_change_password) VALUES(?,?,?,'student',1)",
                      (username, display, generate_password_hash(temp)))
        session["new_student_credentials"]={"username":username,"password":temp}
        flash("Compte élève créé. L’élève devra changer ce mot de passe à sa première connexion.", "success")
    except INTEGRITY_ERRORS:
        flash("Cet identifiant existe déjà. Choisissez-en un autre.", "error")
    return redirect(url_for("teacher_dashboard"))

@app.route("/eleves/<int:student_id>/reinitialiser", methods=["POST"])
@teacher_required
def reset_student_password(student_id):
    pw=request.form.get("password","").strip()
    if len(pw) < 6 or len(pw) > 64:
        flash("Choisissez un mot de passe initial de 6 à 64 caractères.", "error")
        return redirect(url_for("teacher_dashboard"))
    with db() as c:
        s=c.execute("SELECT id,username,display_name FROM users WHERE id=? AND role='student'", (student_id,)).fetchone()
        if not s:
            flash("Élève introuvable.", "error")
            return redirect(url_for("teacher_dashboard"))
        c.execute("UPDATE users SET password_hash=?, must_change_password=1 WHERE id=? AND role='student'",
                  (generate_password_hash(pw), student_id))
    session["default_pw"]=pw
    session["new_student_credentials"]={"username":s["username"],"password":pw}
    flash("Mot de passe de %s réinitialisé. Il devra le changer à sa prochaine connexion." % s["display_name"], "success")
    return redirect(url_for("teacher_dashboard"))

@app.route("/eleves/<int:student_id>/supprimer", methods=["POST"])
@teacher_required
def delete_student(student_id):
    with db() as c:
        s=c.execute("SELECT id,display_name FROM users WHERE id=? AND role='student'", (student_id,)).fetchone()
        if not s:
            flash("Élève introuvable.", "error")
            return redirect(url_for("teacher_dashboard"))
        for t in ("progress","quran_progress","madania_progress","madania_attempts"):
            c.execute("DELETE FROM %s WHERE student_id=?" % t, (student_id,))
        c.execute("DELETE FROM users WHERE id=? AND role='student'", (student_id,))
    flash("Le compte de %s et toute sa progression ont été supprimés." % s["display_name"], "success")
    return redirect(url_for("teacher_dashboard"))

@app.route("/eleves/<int:student_id>")
@teacher_required
def student_detail(student_id):
    with db() as c:
        student=c.execute("SELECT id,username,display_name FROM users WHERE id=? AND role='student'", (student_id,)).fetchone()
        rows=c.execute("SELECT * FROM progress WHERE student_id=? ORDER BY lesson_index,exercise_index", (student_id,)).fetchall()
        qrows=c.execute("SELECT surah, COUNT(*) n, MAX(updated_at) updated FROM quran_progress WHERE student_id=? GROUP BY surah ORDER BY surah", (student_id,)).fetchall()
        mrows=c.execute("SELECT * FROM madania_progress WHERE student_id=?", (student_id,)).fetchall()
        mhist=c.execute("SELECT lesson_index, correct, total, score, created_at FROM madania_attempts WHERE student_id=? ORDER BY id DESC LIMIT 30", (student_id,)).fetchall()
    if not student: abort(404)
    mp = {r["lesson_index"]: r for r in mrows}
    mad = [{"i": i, "title": l["title"], "book": l["book"], "p": mp.get(i)} for i, l in enumerate(MAD)]
    per_lesson=[]
    for li,(title,items) in enumerate(LESSONS):
        lr=[r for r in rows if r["lesson_index"]==li]
        per_lesson.append({"i":li,"title":title,"total":len(items),"stats":exercise_stats(lr)})
    return render_template("detail.html", student=student, rows=rows, lessons=LESSONS, ex=exercise_stats(rows),
                           per_lesson=per_lesson, q=quran_summary(qrows), total_exercises=TOTAL_EXERCISES,
                           mad=mad, msum=madania_summary(mrows), mhist=mhist, mtitles=[l["title"] for l in MAD], pass_pct=PASS_PCT)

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

# --- Jeu des prépositions : phrases et voix du professeur, partagées avec tous les élèves -----------
JARR_KEYS = {"min", "ila", "an", "ala", "fi", "bi", "li", "ka", "hatta"}
JARR_MAX_AUDIO = 600 * 1024   # octets par enregistrement
JARR_MAX_ROWS = 2000

def _api_user():
    u = current_user()
    if not u: abort(401)
    return u

def _api_teacher():
    u = _api_user()
    if u["role"] != "teacher": abort(403)
    return u

@app.route("/api/jarr/data")
def jarr_data():
    _api_user()
    with db() as c:
        ph = c.execute("SELECT k,before,rest,sent,fr,hl_start,hl_len FROM jarr_phrases ORDER BY id").fetchall()
        au = c.execute("SELECT text_key, updated_at FROM jarr_audio").fetchall()
    return jsonify(cs=[[r["k"], r["before"], r["rest"], r["sent"], r["fr"], [r["hl_start"], r["hl_len"]]] for r in ph],
                   audio=[{"k": r["text_key"], "v": (r["updated_at"] or "").replace(" ", "").replace("-", "").replace(":", "")} for r in au])

@app.route("/api/jarr/phrase", methods=["POST"])
def jarr_phrase_add():
    _api_teacher()
    it = (request.get_json(silent=True) or {}).get("item")
    try:
        k, before, rest, full, fr, hl = it
        s0, l0 = int(hl[0]), int(hl[1])
        ok = (k in JARR_KEYS and all(isinstance(x, str) for x in (before, rest, full, fr))
              and 0 < len(full) <= 400 and 0 < len(fr) <= 400 and len(before) <= 400 and len(rest) <= 400
              and 0 <= s0 <= len(full) and 0 < l0 <= len(full))
    except Exception:
        ok = False
    if not ok: abort(400, "Phrase invalide.")
    try:
        with db() as c:
            if c.execute("SELECT COUNT(*) AS n FROM jarr_phrases").fetchone()["n"] >= 200: abort(400, "200 phrases maximum.")
            c.execute("INSERT INTO jarr_phrases(k,before,rest,sent,fr,hl_start,hl_len) VALUES(?,?,?,?,?,?,?)", (k, before, rest, full, fr, s0, l0))
    except INTEGRITY_ERRORS:
        pass  # phrase déjà présente
    return jsonify(saved=True)

@app.route("/api/jarr/phrase/delete", methods=["POST"])
def jarr_phrase_delete():
    _api_teacher()
    full = (request.get_json(silent=True) or {}).get("full")
    if not isinstance(full, str): abort(400)
    with db() as c:
        c.execute("DELETE FROM jarr_phrases WHERE sent=?", (full,))
        c.execute("DELETE FROM jarr_audio WHERE text_key=?", (full,))
    return jsonify(deleted=True)

@app.route("/api/jarr/audio", methods=["GET"])
def jarr_audio_get():
    _api_user()
    k = request.args.get("k", "")
    with db() as c:
        r = c.execute("SELECT mime, data FROM jarr_audio WHERE text_key=?", (k,)).fetchone()
    if not r: abort(404)
    resp = app.response_class(bytes(r["data"]), mimetype=r["mime"])
    resp.headers["Cache-Control"] = "private, max-age=31536000, immutable"  # l'URL change (paramètre v) à chaque nouvel enregistrement
    return resp

@app.route("/api/jarr/audio", methods=["POST"])
def jarr_audio_set():
    _api_teacher()
    k = request.form.get("k", "")
    f = request.files.get("file")
    if not k or len(k) > 400 or not f: abort(400)
    data = f.read(JARR_MAX_AUDIO + 1)
    if not data: abort(400, "Enregistrement vide.")
    if len(data) > JARR_MAX_AUDIO: abort(413, "Enregistrement trop long.")
    mime = (f.mimetype or "audio/webm").split(";")[0].strip().lower()
    if mime == "video/webm": mime = "audio/webm"
    if not mime.startswith("audio/"): abort(400, "Format audio attendu.")
    with db() as c:
        if not c.execute("SELECT 1 FROM jarr_audio WHERE text_key=?", (k,)).fetchone():
            if c.execute("SELECT COUNT(*) AS n FROM jarr_audio").fetchone()["n"] >= JARR_MAX_ROWS: abort(400, "Trop d'enregistrements.")
        c.execute("DELETE FROM jarr_audio WHERE text_key=?", (k,))
        c.execute("INSERT INTO jarr_audio(text_key,mime,data) VALUES(?,?,?)", (k, mime, data))
        row = c.execute("SELECT updated_at FROM jarr_audio WHERE text_key=?", (k,)).fetchone()
    return jsonify(saved=True, v=(row["updated_at"] or "").replace(" ", "").replace("-", "").replace(":", ""))

@app.route("/professeur/voix/sauvegarde")
@teacher_required
def voice_backup():
    """Télécharge toutes les voix enregistrées dans un seul fichier (à garder en lieu sûr)."""
    import base64
    with db() as c:
        rows = c.execute("SELECT text_key, mime, data FROM jarr_audio ORDER BY text_key").fetchall()
    out = {"format": "qaida-voix", "version": 1, "audios": [
        {"k": r["text_key"], "mime": r["mime"], "data": base64.b64encode(bytes(r["data"])).decode("ascii")} for r in rows]}
    body = _json.dumps(out, ensure_ascii=False)
    from flask import Response
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return Response(body, mimetype="application/json", headers={"Content-Disposition": f'attachment; filename="mes_voix_{stamp}.json"'})

@app.route("/professeur/voix/restaurer", methods=["POST"])
@teacher_required
def voice_restore():
    """Recharge un fichier de sauvegarde : les enregistrements du fichier remplacent ceux de même texte."""
    import base64
    f = request.files.get("file")
    try:
        d = _json.loads(f.read().decode("utf-8")) if f else None
        items = d["audios"] if isinstance(d, dict) and d.get("format") == "qaida-voix" else None
    except Exception:
        items = None
    if not isinstance(items, list):
        flash("Fichier de sauvegarde invalide.", "error"); return redirect(url_for("teacher_voice"))
    n = skipped = 0
    with db() as c:
        total = c.execute("SELECT COUNT(*) AS n FROM jarr_audio").fetchone()["n"]
        for it in items:
            try:
                k, mime, data = it["k"], str(it["mime"]).split(";")[0].strip().lower(), base64.b64decode(it["data"], validate=True)
            except Exception:
                skipped += 1; continue
            if not isinstance(k, str) or not k or len(k) > 400 or not mime.startswith("audio/") or not data or len(data) > JARR_MAX_AUDIO:
                skipped += 1; continue
            exists = c.execute("SELECT 1 FROM jarr_audio WHERE text_key=?", (k,)).fetchone()
            if not exists and total >= JARR_MAX_ROWS: skipped += 1; continue
            c.execute("DELETE FROM jarr_audio WHERE text_key=?", (k,))
            c.execute("INSERT INTO jarr_audio(text_key,mime,data) VALUES(?,?,?)", (k, mime, data))
            if not exists: total += 1
            n += 1
    flash(f"{n} enregistrement(s) restauré(s)" + (f", {skipped} ignoré(s)." if skipped else "."), "ok")
    return redirect(url_for("teacher_voice"))

@app.route("/api/jarr/audio/delete", methods=["POST"])
def jarr_audio_delete():
    _api_teacher()
    k = (request.get_json(silent=True) or {}).get("k")
    if not isinstance(k, str): abort(400)
    with db() as c:
        c.execute("DELETE FROM jarr_audio WHERE text_key=?", (k,))
    return jsonify(deleted=True)

# --- Harfy : mots du professeur (partagés avec les élèves ; les voix passent par /api/jarr/audio) -------------
@app.route("/api/harfy/words")
def harfy_words():
    _api_user()
    with db() as c:
        rows = c.execute("SELECT ar, fr FROM harfy_words ORDER BY id").fetchall()
    return jsonify(words=[[r["ar"], r["fr"]] for r in rows])

@app.route("/api/harfy/word", methods=["POST"])
def harfy_word_add():
    _api_teacher()
    d = request.get_json(silent=True) or {}
    ar, fr = d.get("ar"), d.get("fr")
    if not (isinstance(ar, str) and isinstance(fr, str)): abort(400)
    ar, fr = ar.strip(), fr.strip()
    if not (_re.search(r"[\u0600-\u06FF]", ar) and 0 < len(ar) <= 60 and 0 < len(fr) <= 100): abort(400, "Mot invalide.")
    try:
        with db() as c:
            if c.execute("SELECT COUNT(*) AS n FROM harfy_words").fetchone()["n"] >= 300: abort(400, "300 mots maximum.")
            c.execute("INSERT INTO harfy_words(ar,fr) VALUES(?,?)", (ar, fr))
    except INTEGRITY_ERRORS:
        pass
    return jsonify(saved=True)

@app.route("/api/harfy/word/delete", methods=["POST"])
def harfy_word_delete():
    _api_teacher()
    ar = (request.get_json(silent=True) or {}).get("ar")
    if not isinstance(ar, str): abort(400)
    with db() as c:
        c.execute("DELETE FROM harfy_words WHERE ar=?", (ar,))
        c.execute("DELETE FROM jarr_audio WHERE text_key=?", (ar,))
    return jsonify(deleted=True)

# --- La créature : mots de la classe (niveau Avancé), partagés avec les élèves ; voix via /api/jarr/audio ----------
@app.route("/api/creature/words")
def creature_words():
    _api_user()
    with db() as c:
        rows = c.execute("SELECT ar, fr FROM creature_words ORDER BY id").fetchall()
    return jsonify(words=[{"ar": r["ar"], "fr": r["fr"]} for r in rows])

@app.route("/api/creature/words/save", methods=["POST"])
def creature_words_save():
    _api_teacher()
    d = (request.get_json(silent=True) or {}).get("words")
    if not isinstance(d, list) or len(d) > 200: abort(400, "200 mots maximum.")
    out, seen = [], set()
    for w in d:
        if not isinstance(w, dict) or not isinstance(w.get("ar"), str) or not isinstance(w.get("fr", ""), str): abort(400)
        ar, fr = w["ar"].strip(), w.get("fr", "").strip()
        if not (_re.search(r"[\u0600-\u06FF]", ar) and len(ar) <= 60 and len(fr) <= 100): abort(400, "Mot invalide.")
        if ar not in seen: seen.add(ar); out.append((ar, fr))
    with db() as c:
        c.execute("DELETE FROM creature_words")
        for ar, fr in out: c.execute("INSERT INTO creature_words(ar,fr) VALUES(?,?)", (ar, fr))
    return jsonify(words=[{"ar": a, "fr": f} for a, f in out])

# --- Conjugaison : verbes réguliers du professeur (le jeu génère les 3 temps) ---------------------------------
@app.route("/api/conj/verbs")
def conj_verbs():
    _api_user()
    with db() as c:
        rows = c.execute("SELECT root, vowel, fr FROM conj_verbs ORDER BY id").fetchall()
    return jsonify(verbs=[{"r": r["root"], "vw": r["vowel"], "fr": r["fr"]} for r in rows])

@app.route("/api/conj/verb", methods=["POST"])
def conj_verb_add():
    _api_teacher()
    d = request.get_json(silent=True) or {}
    r, vw, fr = d.get("r"), d.get("vw"), d.get("fr")
    ok = (isinstance(r, str) and isinstance(fr, str) and vw in ("u", "a", "i") and _re.fullmatch(r"[\u0621-\u064A]{3}", r)
          and not _re.search(r"[اأإآوىيءؤئة]", r) and r[1] != r[2] and 0 < len(fr.strip()) <= 100)
    if not ok: abort(400, "Verbe invalide (racine régulière de 3 lettres).")
    try:
        with db() as c:
            if c.execute("SELECT COUNT(*) AS n FROM conj_verbs").fetchone()["n"] >= 100: abort(400, "100 verbes maximum.")
            c.execute("INSERT INTO conj_verbs(root,vowel,fr) VALUES(?,?,?)", (r, vw, fr.strip()))
    except INTEGRITY_ERRORS:
        pass
    return jsonify(saved=True)

@app.route("/api/conj/verb/delete", methods=["POST"])
def conj_verb_delete():
    _api_teacher()
    r = (request.get_json(silent=True) or {}).get("r")
    if not isinstance(r, str): abort(400)
    with db() as c:
        c.execute("DELETE FROM conj_verbs WHERE root=?", (r,))
    return jsonify(deleted=True)

@app.route("/sante")
def health(): return {"status":"ok"}

init_db()
if __name__=="__main__":
    app.run(host="127.0.0.1",port=int(os.environ.get("PORT",5000)),debug=False)
