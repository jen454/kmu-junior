"""
NoteBoard · 데이터베이스 계층 (SQLite)
────────────────────────────────────────────────────────────
학습용으로 '일부러' 안전하지 않은 방식을 사용하는 곳이 있습니다.
각 취약점은 소스 곳곳에  [VULN-n] 주석으로 표시해 두었습니다.
이 파일 자체는 스키마/시드만 담당하고, 실제 취약 쿼리는 app.py 에 있습니다.
"""
import sqlite3
import hashlib
import os

DB_PATH = os.environ.get("NOTEBOARD_DB", os.path.join(os.path.dirname(__file__), "noteboard.db"))


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# [VULN-7] 비밀번호를 솔트 없는 SHA-1 로 저장한다 (OWASP Top 10:2025 A04: Cryptographic Failures).
#          레인보우 테이블·단순 크래킹에 취약하다. 4차시에서 scrypt 검증 함수로 교체. OWASP 2025: A04.
def weak_hash(password: str) -> str:
    return hashlib.sha1(password.encode()).hexdigest()


SCHEMA = """
DROP TABLE IF EXISTS users;
DROP TABLE IF EXISTS notes;

CREATE TABLE users (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password TEXT NOT NULL,          -- 약한 해시 (VULN-7)
    role     TEXT NOT NULL DEFAULT 'user',
    email    TEXT
);

CREATE TABLE notes (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id INTEGER NOT NULL,
    title    TEXT NOT NULL,
    body     TEXT NOT NULL,
    secret   INTEGER NOT NULL DEFAULT 0,   -- 1이면 비공개 메모
    created  TEXT DEFAULT (datetime('now'))
);
"""

SEED_USERS = [
    # username, password, role, email
    ("alice", "Alice!2024", "user", "alice@example.invalid"),
    ("bob", "bob12345", "user", "bob@example.invalid"),
    ("admin", "admin123", "admin", "admin@example.invalid"),
]

SEED_NOTES = [
    # owner_username, title, body, secret
    ("alice", "장보기", "우유, 계란, 빵", 0),
    ("alice", "비밀 메모", "수업용 가상 비밀: RECOVER-7781-ALICE", 1),  # IDOR 표적
    ("bob", "회의 메모", "금요일 3시 보안 스터디", 0),
    ("admin", "운영 메모", "서버 점검은 매주 일요일 새벽", 1),
]


def init_db():
    conn = get_db()
    conn.executescript(SCHEMA)
    user_ids = {}
    for username, pw, role, email in SEED_USERS:
        cur = conn.execute(
            "INSERT INTO users (username, password, role, email) VALUES (?,?,?,?)",
            (username, weak_hash(pw), role, email),
        )
        user_ids[username] = cur.lastrowid
    for owner, title, body, secret in SEED_NOTES:
        conn.execute(
            "INSERT INTO notes (owner_id, title, body, secret) VALUES (?,?,?,?)",
            (user_ids[owner], title, body, secret),
        )
    conn.commit()
    conn.close()
    print(f"[db] initialized at {DB_PATH}")
    print("[db] seed accounts:  alice / Alice!2024   bob / bob12345   admin / admin123")


if __name__ == "__main__":
    init_db()
