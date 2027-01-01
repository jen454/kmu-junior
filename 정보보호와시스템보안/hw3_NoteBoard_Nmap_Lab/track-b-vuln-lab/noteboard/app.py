"""
NoteBoard — 웹서버 보안 실습용 의도적 취약 앱  (Flask)
════════════════════════════════════════════════════════════════════
⚠️  경고 / WARNING
    이 앱은 '일부러' 취약하게 만들어졌습니다. 교육 목적 전용입니다.
    반드시 본인 노트북의 127.0.0.1(로컬)에서만 실행하세요.
    절대 공개 인터넷·학교망에 배포하지 마세요.

실행:
    setup.bat               # 최초 1회: 가상환경과 의존성 설치
    run_app.bat             # 실행 → http://127.0.0.1:5000
    reset_lab.bat           # 서버 종료 후 수업용 DB 재설정

로그인은 '단순 로컬 로그인'(아이디/비밀번호)만 사용한다.
(OAuth 는 별도 '트랙 A — 실제 Google OAuth' 에서 제대로 구현해 배운다.)

────────────────────────────────────────────────────────────────────
심어 둔 취약점 (차시 1–4에서 관찰 → 원리 → 재현 → 수정 → 재검증)
    [VULN-1] SQL Injection         (로그인 / 검색)
    [VULN-2] Stored XSS            (메모 본문)
    [VULN-3] Reflected XSS         (검색어 반사)
    [VULN-4] Broken Access Control (메모 IDOR / admin)
    [VULN-5] CSRF                  (메모 삭제 / 프로필 변경)
    [VULN-6] 취약한 세션 설정       (약한 SECRET_KEY / HttpOnly off)
    [VULN-7] 약한 비밀번호 저장      (database.py: 솔트 없는 SHA-1)
    [VULN-8] 보안 설정 미흡          (상세 쿼리·예외 노출; interactive debugger는 안전을 위해 비활성화)
    [VULN-9] Open Redirect         (/go?next=)
"""
from flask import (Flask, request, redirect, render_template, session,
                   url_for, abort)
from .database import get_db, weak_hash, init_db, DB_PATH
import os

app = Flask(__name__)

# ── 설정 ──────────────────────────────────────────────────────────
# [VULN-6] 약하고 하드코딩된 SECRET_KEY. 유출 시 세션 쿠키 위조 가능.
app.config["SECRET_KEY"] = "dev-secret-key-change-me"
# [VULN-6] HttpOnly 를 꺼서 자바스크립트(document.cookie)로 세션을 읽을 수 있음
#          → Stored XSS(VULN-2)와 결합하면 세션 탈취가 가능해진다.
app.config["SESSION_COOKIE_HTTPONLY"] = False
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_NAME"] = "noteboard_lab_session"
app.config["TRUSTED_HOSTS"] = ["127.0.0.1", "localhost"]
app.config["MAX_CONTENT_LENGTH"] = 256 * 1024
# 로컬 범위 제한은 취약점을 고치는 기능이 아니다. 실제 계정/개인정보를 입력하지 않는다.
@app.before_request
def local_only():
    if request.remote_addr not in ("127.0.0.1", "::1"):
        abort(403)

@app.route("/lab-check")
def lab_check():
    return "NoteBoard classroom marker: /lab-check\n", 200, {"Content-Type": "text/plain; charset=utf-8"}



# ── 헬퍼 ──────────────────────────────────────────────────────────
def current_user():
    uid = session.get("uid")
    if uid is None:
        return None
    conn = get_db()
    row = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    conn.close()
    return row


@app.context_processor
def inject_user():
    return {"me": current_user()}


# ── 홈 ────────────────────────────────────────────────────────────
@app.route("/")
def home():
    user = current_user()
    notes = []
    if user:
        conn = get_db()
        notes = conn.execute(
            "SELECT * FROM notes WHERE owner_id=? ORDER BY id DESC", (user["id"],)
        ).fetchall()
        conn.close()
    return render_template("home.html", notes=notes)


# ── 회원가입 ──────────────────────────────────────────────────────
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        email = request.form.get("email", "")
        if not username or not password:
            return render_template("register.html", error="아이디와 비밀번호를 입력하세요.")
        conn = get_db()
        try:
            conn.execute(
                "INSERT INTO users (username, password, email) VALUES (?,?,?)",
                (username, weak_hash(password), email),
            )
            conn.commit()
        except Exception as e:
            conn.close()
            # [VULN-8] 예외 메시지를 그대로 노출 (정보 유출)
            return render_template("register.html", error=f"가입 실패: {e}")
        conn.close()
        return redirect(url_for("login"))
    return render_template("register.html")


# ── 로그인 ────────────────────────────────────────────────────────
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        pw_hash = weak_hash(password)
        conn = get_db()
        # [VULN-1] SQL Injection — 사용자 입력을 문자열로 직접 이어 붙인다.
        #   예) username 에  admin'--  을 넣으면 비밀번호 검사가 주석 처리된다.
        query = (
            "SELECT * FROM users WHERE username = '%s' AND password = '%s'"
            % (username, pw_hash)
        )
        try:
            row = conn.execute(query).fetchone()
        except Exception as e:
            conn.close()
            return render_template("login.html", error=f"쿼리 오류: {e}", query=query)
        conn.close()
        if row:
            session["uid"] = row["id"]
            return redirect(url_for("home"))
        return render_template("login.html", error="로그인 실패", query=query)
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


# ── 메모 작성 ─────────────────────────────────────────────────────
@app.route("/note/new", methods=["POST"])
def note_new():
    user = current_user()
    if not user:
        return redirect(url_for("login"))
    title = request.form.get("title", "")
    body = request.form.get("body", "")
    secret = 1 if request.form.get("secret") else 0
    conn = get_db()
    conn.execute(
        "INSERT INTO notes (owner_id, title, body, secret) VALUES (?,?,?,?)",
        (user["id"], title, body, secret),
    )
    conn.commit()
    conn.close()
    return redirect(url_for("home"))


# ── 메모 보기 ─────────────────────────────────────────────────────
@app.route("/note/<int:note_id>")
def note_view(note_id):
    conn = get_db()
    # [VULN-4] IDOR / Broken Access Control — note_id 만으로 조회하고
    #          소유자(owner_id)가 현재 로그인 사용자인지 확인하지 않는다.
    #          → /note/2 처럼 남의 비공개 메모도 열람 가능.
    note = conn.execute("SELECT * FROM notes WHERE id=?", (note_id,)).fetchone()
    conn.close()
    if not note:
        abort(404)
    # [VULN-2] Stored XSS — 본문을 템플릿에서 |safe 로 그대로 렌더링한다.
    return render_template("note.html", note=note)


# ── 메모 삭제 ─────────────────────────────────────────────────────
# [VULN-5] 로그인과 소유자 검사를 통과해도 GET 요청+CSRF 토큰 부재가 남는다.
# 수정본은 POST + 토큰 검증으로 변경한다. 무인증 삭제와 CSRF를 혼동하지 않는다.
@app.route("/note/<int:note_id>/delete")
def note_delete(note_id):
    user = current_user()
    if not user:
        abort(401)
    conn = get_db()
    note = conn.execute("SELECT * FROM notes WHERE id=?", (note_id,)).fetchone()
    if not note:
        conn.close()
        abort(404)
    if note["owner_id"] != user["id"]:
        conn.close()
        abort(403)
    conn.execute("DELETE FROM notes WHERE id=?", (note_id,))
    conn.commit()
    conn.close()
    return redirect(url_for("home"))


# ── 검색 ──────────────────────────────────────────────────────────
@app.route("/search")
def search():
    q = request.args.get("q", "")
    conn = get_db()
    # [VULN-1] SQL Injection — LIKE 절에 입력을 그대로 이어 붙인다.
    query = "SELECT * FROM notes WHERE title LIKE '%%%s%%'" % q
    error = None
    rows = []
    try:
        rows = conn.execute(query).fetchall()
    except Exception as e:
        error = str(e)
    conn.close()
    # [VULN-3] Reflected XSS — 검색어 q 를 템플릿에서 |safe 로 그대로 출력한다.
    return render_template("search.html", q=q, rows=rows, error=error, query=query)


# ── 프로필 ────────────────────────────────────────────────────────
@app.route("/profile", methods=["GET", "POST"])
def profile():
    user = current_user()
    if not user:
        return redirect(url_for("login"))
    if request.method == "POST":
        # [VULN-5] CSRF — 이메일 변경에 CSRF 토큰이 없다.
        new_email = request.form.get("email", "")
        conn = get_db()
        conn.execute("UPDATE users SET email=? WHERE id=?", (new_email, user["id"]))
        conn.commit()
        conn.close()
        return redirect(url_for("profile"))
    return render_template("profile.html")


# ── 관리자 ────────────────────────────────────────────────────────
@app.route("/admin")
def admin():
    user = current_user()
    # [VULN-4] Broken Access Control — 로그인만 하면 누구나 접근 가능.
    #          role=='admin' 검사를 하지 않는다. (심지어 비로그인 시 안내만 함)
    if not user:
        return "로그인이 필요합니다. <a href='/login'>로그인</a>", 401
    conn = get_db()
    users = conn.execute("SELECT id, username, role, email FROM users").fetchall()
    notes = conn.execute("SELECT * FROM notes").fetchall()
    conn.close()
    return render_template("admin.html", users=users, notes=notes)


# ── Open Redirect ─────────────────────────────────────────────────
# [VULN-9] next 파라미터를 검증 없이 그대로 리다이렉트한다.
#           → /go?next=https://evil.example 피싱에 악용 가능.
@app.route("/go")
def go():
    nxt = request.args.get("next", "/")
    return redirect(nxt)


# ── 에러 핸들러 ───────────────────────────────────────────────────
@app.errorhandler(404)
def not_found(e):
    return render_template("404.html"), 404


if __name__ == "__main__":
    raise SystemExit("상위 폴더에서 python run_lab.py 로 실행하세요.")
