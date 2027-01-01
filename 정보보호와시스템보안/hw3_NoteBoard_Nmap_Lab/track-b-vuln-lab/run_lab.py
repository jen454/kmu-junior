"""Local-only runner. Never enable remote binding or the interactive debugger."""
from pathlib import Path
import argparse
from noteboard.database import init_db, DB_PATH
from noteboard.app import app

def main():
    parser = argparse.ArgumentParser(description="NoteBoard: intentionally vulnerable classroom target")
    parser.add_argument("--reset", action="store_true", help="destroy local exercise data and restore dummy seed")
    parser.add_argument("--yes", action="store_true", help="confirm destructive reset")
    args = parser.parse_args()
    if args.reset:
        if not args.yes:
            parser.error("초기화는 실습 메모를 지웁니다. 서버를 먼저 끄고 --reset --yes 를 사용하세요.")
        init_db()
        return
    if not Path(DB_PATH).exists():
        init_db()
    print("NoteBoard -> http://127.0.0.1:5000 | ONLY dummy classroom data | Ctrl+C to stop")
    app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False)

if __name__ == "__main__":
    main()
