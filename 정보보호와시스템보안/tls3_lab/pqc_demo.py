"""실습 2: 장난감 크기의 격자 암호(LWE)와 Diffie-Hellman으로 PQC의 원리와 방어를 체험한다.

사용법
  python pqc_demo.py lwe [--noise N]          2-1  격자 암호: 키 생성, 암호화, 복호
  python pqc_demo.py dh                       2-2① 클래식 키 교환을 깨는 공격 (양자컴퓨터 역할)
  python pqc_demo.py attack-lwe [--noise N]   2-2② 격자 암호에 같은 식의 공격 시도
  python pqc_demo.py hybrid                   2-2③ 하이브리드 키 교환과 공격

주의: 학습용 예시입니다. 크기가 매우 작아 실제 보안은 없습니다.
"""
import argparse
import hashlib
import math
import random
import time

# ---------------------------------------------------------------- 장난감 LWE 파라미터
Q = 97      # 모든 계산은 mod 97
N = 4       # 비밀 벡터 s의 길이
M = 12      # 공개키 식의 개수 (A의 행 수)


def lwe_keygen(noise):
    s = [random.randrange(Q) for _ in range(N)]                       # 비밀키
    A = [[random.randrange(Q) for _ in range(N)] for _ in range(M)]   # 공개 행렬
    e = [random.randint(-noise, noise) for _ in range(M)]             # 작은 잡음
    b = [(dot(A[i], s) + e[i]) % Q for i in range(M)]                 # b = A·s + e
    return s, A, e, b


def lwe_encrypt(A, b, bit):
    r = [random.randint(0, 1) for _ in range(M)]          # 공개키 식 중 일부를 무작위로 골라 더한다
    u = [sum(r[i] * A[i][j] for i in range(M)) % Q for j in range(N)]
    v = (sum(r[i] * b[i] for i in range(M)) + bit * (Q // 2)) % Q
    return u, v


def lwe_decrypt(s, u, v):
    d = (v - dot(u, s)) % Q                               # = (고른 잡음의 합) + bit·48
    bit = 1 if Q // 4 < d < 3 * Q // 4 else 0             # 0 근처면 0, 48 근처면 1로 반올림
    return bit, d


def dot(x, y):
    return sum(a * b for a, b in zip(x, y)) % Q


def solve_mod(A, b):
    """공격자: 공개키 식 N개를 연립방정식으로 보고 가우스 소거법으로 s를 구한다."""
    rows = [list(A[i]) + [b[i]] for i in range(len(A))]
    r = 0
    for c in range(N):
        p = next((i for i in range(r, len(rows)) if rows[i][c] % Q), None)
        if p is None:
            return None
        rows[r], rows[p] = rows[p], rows[r]
        inv = pow(rows[r][c], -1, Q)
        rows[r] = [x * inv % Q for x in rows[r]]
        for i in range(len(rows)):
            if i != r and rows[i][c]:
                f = rows[i][c]
                rows[i] = [(x - f * y) % Q for x, y in zip(rows[i], rows[r])]
        r += 1
    return [rows[i][N] for i in range(N)]


def signed(x):
    return x - Q if x > Q // 2 else x


# ---------------------------------------------------------------- 장난감 Diffie-Hellman
P = 2147483647   # 2^31 - 1 (31비트 소수). 실제 X25519는 255비트
G = 7


def dlog(h):
    """공격자: g^x = h인 x를 찾는다 (baby-step giant-step). 양자컴퓨터의 쇼어 알고리즘 역할."""
    m = math.isqrt(P - 1) + 1
    table = {}
    e = 1
    for j in range(m):
        table.setdefault(e, j)
        e = e * G % P
    factor = pow(G, P - 1 - m, P)       # g^(-m)
    gamma = h
    for i in range(m):
        if gamma in table:
            return i * m + table[gamma]
        gamma = gamma * factor % P
    return None


def kdf(*parts):
    return hashlib.sha256(b"".join(parts)).hexdigest()[:16]


def bits_to_bytes(bits):
    return bytes(int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8))


# ---------------------------------------------------------------- 단계별 실행
def step_lwe(noise):
    print(f"[2-1] 장난감 격자 암호  (mod {Q}, 비밀 {N}개, 공개키 식 {M}개, 잡음 범위 ±{noise})\n")
    s, A, e, b = lwe_keygen(noise)
    print("① 키 만들기: 공개키 b = A·s + e")
    print(f"   비밀키 s = {s}")
    print("   공개키 식 앞의 4개 (A의 행 · s  +  잡음 e  =  b):")
    for i in range(4):
        print(f"     {A[i]} · s = {dot(A[i], s):2d}   {e[i]:+d}   →  b = {b[i]:2d}")
    print("   ... 공개되는 것은 A와 b뿐, s와 e는 비밀\n")

    msg = [random.randint(0, 1) for _ in range(8)]
    print(f"② 8비트 비밀 {''.join(map(str, msg))} 을 한 비트씩 암호화하고 복호")
    print("   비트   d (남은 잡음)  →  읽은 비트      (d가 0 근처면 0, 48 근처면 1)")
    out = []
    for bit in msg:
        u, v = lwe_encrypt(A, b, bit)
        got, d = lwe_decrypt(s, u, v)
        out.append(got)
        mark = "" if got == bit else "   ← 틀림"
        left = signed(d) if bit == 0 else d - 48
        print(f"    {bit}      {d:2d} ({left:+d})         {got}{mark}")
    ok = out == msg
    print(f"\n   복호 결과 {''.join(map(str, out))}  →  {'모두 맞음' if ok else '틀린 비트 있음'}")
    if noise and ok:
        print("   잡음이 섞였지만 주인은 s를 알기 때문에 잡음이 작게 남고, 반올림으로 지워진다.")
    if not ok:
        print("   잡음이 너무 커서 반올림으로 지워지지 않았다. 주인도 복호에 실패한다.")

    trials, wrong = 200, 0
    for _ in range(trials):
        s2, A2, _, b2 = lwe_keygen(noise)
        x = random.randint(0, 1)
        wrong += lwe_decrypt(s2, *lwe_encrypt(A2, b2, x))[0] != x
    print(f"   같은 시험을 {trials}번 반복: 주인의 복호가 {wrong}번 틀림")


def step_dh():
    print(f"[2-2①] 장난감 Diffie-Hellman (31비트)  ─  실습 1의 X25519 역할\n")
    a, b = random.randrange(2, P - 1), random.randrange(2, P - 1)
    A, B = pow(G, a, P), pow(G, b, P)
    shared = pow(B, a, P)
    print("① 정상 키 교환")
    print(f"   클라이언트 공개값 A = {A}")
    print(f"   서버 공개값      B = {B}")
    print(f"   양쪽의 공유 비밀 = {shared}   → 세션 키 {kdf(shared.to_bytes(4, 'big'))}\n")
    print("② 공격자: 도청한 A에서 비밀 a를 계산 (양자컴퓨터의 쇼어 알고리즘 역할)")
    t = time.time()
    a_found = dlog(A)
    t = time.time() - t
    s_found = pow(B, a_found, P)
    print(f"   찾은 a로 계산한 공유 비밀 = {s_found}   ({t:.2f}초)")
    print(f"   공격자의 세션 키 {kdf(s_found.to_bytes(4, 'big'))}")
    print(f"\n   → {'공격 성공: 정상 사용자와 같은 세션 키' if s_found == shared else '공격 실패'}")


def step_attack_lwe(noise):
    print(f"[2-2②] 격자 암호에 연립방정식 공격  (잡음 범위 ±{noise})\n")
    s, A, e, b = lwe_keygen(noise)
    print("① 공격자는 공개키 A, b를 도청했다. 식 4개로 연립방정식을 풀어 s를 구한다.")
    guess = solve_mod(A[:N], b[:N])
    print(f"   공격자가 구한 s = {guess}")
    print(f"   실제 비밀키   s = {s}")
    msg = [random.randint(0, 1) for _ in range(8)]
    cts = [lwe_encrypt(A, b, x) for x in msg]
    got = [lwe_decrypt(guess, u, v)[0] for u, v in cts] if guess else None
    print("\n② 공격자가 구한 s로 도청한 암호문 8비트를 복호")
    print(f"   실제 비밀 {''.join(map(str, msg))}")
    print(f"   공격 결과 {''.join(map(str, got)) if got else '실패'}")
    hit = guess == s
    print(f"\n   → {'공격 성공: 잡음이 없으면 그냥 연립방정식이다' if hit else '공격 실패: 잡음 때문에 연립방정식의 답이 틀린다'}")

    # 같은 시험을 200번
    trials, succ = 200, 0
    for _ in range(trials):
        s2, A2, _, b2 = lwe_keygen(noise)
        succ += solve_mod(A2[:N], b2[:N]) == s2
    print(f"   같은 공격을 {trials}번 반복: {succ}번 성공")


def step_hybrid():
    print("[2-2③] 하이브리드 키 교환  ─  X25519MLKEM768의 구조\n")
    # 클래식 부분
    a, bb = random.randrange(2, P - 1), random.randrange(2, P - 1)
    A_pub, B_pub = pow(G, a, P), pow(G, bb, P)
    dh_secret = pow(B_pub, a, P).to_bytes(4, "big")
    # 격자 부분: 클라이언트가 키쌍, 서버가 16비트 비밀을 암호화해 보냄 (KEM 역할)
    s, A, e, b = lwe_keygen(2)
    kem_bits = [random.randint(0, 1) for _ in range(16)]
    cts = [lwe_encrypt(A, b, x) for x in kem_bits]
    kem_client = [lwe_decrypt(s, u, v)[0] for u, v in cts]
    kem_secret = bits_to_bytes(kem_bits)
    print("① 정상 키 교환: 두 비밀을 이어 붙여 세션 키를 만든다")
    print(f"   격자 비밀(서버) {kem_secret.hex()}   격자 비밀(클라이언트) {bits_to_bytes(kem_client).hex()}")
    print(f"   DH 비밀 {dh_secret.hex()}")
    session = kdf(kem_secret, dh_secret)
    classic = kdf(dh_secret)
    print(f"   하이브리드 세션 키 = KDF(격자 비밀 ‖ DH 비밀) = {session}")
    print(f"   (비교) DH만 쓴 클래식 세션 키 = {classic}\n")

    print("② 공격자: 도청한 공개값으로 두 비밀을 모두 노린다")
    a_found = dlog(A_pub)
    dh_found = pow(B_pub, a_found, P).to_bytes(4, "big")
    print(f"   DH: 이산로그로 비밀 복구 {dh_found.hex()}  ({'성공' if dh_found == dh_secret else '실패'})")
    guess = solve_mod(A[:N], b[:N])
    kem_found = bits_to_bytes([lwe_decrypt(guess, u, v)[0] for u, v in cts]) if guess else b"\0\0"
    print(f"   격자: 연립방정식으로 구한 s로 복호 {kem_found.hex()}  ({'성공' if kem_found == kem_secret else '실패'})")
    atk_classic = kdf(dh_found)
    atk_hybrid = kdf(kem_found, dh_found)
    print(f"\n   클래식 연결이었다면: 공격자 키 {atk_classic}  → {'일치, 해독 가능' if atk_classic == classic else '불일치'}")
    print(f"   하이브리드 연결:     공격자 키 {atk_hybrid}  → {'일치, 해독 가능' if atk_hybrid == session else '불일치, 해독 불가'}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="실습 2: PQC 원리와 방어 체험")
    ap.add_argument("step", choices=["lwe", "dh", "attack-lwe", "hybrid"])
    ap.add_argument("--noise", type=int, default=2, help="잡음 범위 (기본 2)")
    ap.add_argument("--seed", type=int, help="결과를 재현하고 싶을 때")
    args = ap.parse_args()
    if args.seed is not None:
        random.seed(args.seed)
    {"lwe": lambda: step_lwe(args.noise),
     "dh": step_dh,
     "attack-lwe": lambda: step_attack_lwe(args.noise),
     "hybrid": step_hybrid}[args.step]()
