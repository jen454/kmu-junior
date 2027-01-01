"""ssl/OpenSSL 초기화 전에 환경 설정 후 별도 프로세스로 실행한다."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
p = argparse.ArgumentParser()
p.add_argument('mode', choices=['classic', 'pqc'])
p.add_argument('role', choices=['server', 'client'])
a = p.parse_args()
base = Path(__file__).resolve().parent
env = os.environ.copy()
env['OPENSSL_CONF'] = str(base / f'{a.mode}.cnf')
env['LAB_MODE'] = a.mode
raise SystemExit(subprocess.call([sys.executable, str(base / f'{a.role}.py')], env=env, cwd=base))
