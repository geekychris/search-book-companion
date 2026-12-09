"""Chapter 1, Acquire and Maintain the Corpus.
Section: Duplicates, near-duplicates, translations, and revisions > MinHash.
Source: book/chapters/ch01-corpus.adoc, listing at line 420.

Computes word 3-shingles and 16-function MinHash signatures for the SB-113 rev C and
rev B procedure lines and a bearing-inspection line, and prints the true Jaccard
coefficient against the MinHash estimate. The book states: J(C, B) = 10/14 = 0.714,
"11 of the 16 minima agree, an estimate of 0.6875", and C against the bearing line
agrees on 0 of 16. Texts are illustrative.

Run: .venv/bin/python examples/ch01-corpus/minhash.py
"""
import hashlib

def shingles(text, k=3):
    t = text.split()
    return {" ".join(t[i:i + k]) for i in range(len(t) - k + 1)}

def h(seed, s):
    return int(hashlib.md5(f"{seed}:{s}".encode()).hexdigest()[:8], 16)

def minhash(shingle_set, num_hashes=16):
    return [min(h(i, s) for s in shingle_set) for i in range(num_hashes)]

def estimate_jaccard(sig_a, sig_b):
    return sum(a == b for a, b in zip(sig_a, sig_b)) / len(sig_a)


C = "replace the a17-004 heater seal before restart after cold soak below minus 20 c"
B = "replace the a17-004 heater seal before restart after cold soak below minus 25 c"
BEARING = "inspect the a17-004 bearing for wear after every 500 operating hours"


def main():
    sc, sb, sx = shingles(C), shingles(B), shingles(BEARING)
    j = len(sc & sb) / len(sc | sb)
    print(f"shingles: C={len(sc)} B={len(sb)} shared={len(sc & sb)} union={len(sc | sb)}")
    print(f"true J(C, B) = {len(sc & sb)}/{len(sc | sb)} = {j:.3f}")
    assert round(j, 3) == 0.714
    sig_c, sig_b, sig_x = minhash(sc), minhash(sb), minhash(sx)
    print(f"{'i':>2}  {'C':>8} {'B':>8} {'bearing':>8}")
    for i, (a, b, x) in enumerate(zip(sig_c, sig_b, sig_x)):
        print(f"{i:>2}  {a:08x} {b:08x} {x:08x}{'  *' if a == b else ''}")
    agree = sum(a == b for a, b in zip(sig_c, sig_b))
    est = estimate_jaccard(sig_c, sig_b)
    print(f"C vs B: {agree} of 16 minima agree, estimate {est:.4f} (book: 11 of 16, 0.6875)")
    agree_x = sum(a == b for a, b in zip(sig_c, sig_x))
    print(f"C vs bearing line: {agree_x} of 16 agree (book: 0 of 16); true J = "
          f"{len(sc & sx) / len(sc | sx):.3f}")
    print(f"standard error sqrt(J(1-J)/16) = {(j * (1 - j) / 16) ** 0.5:.2f} (book: 0.11)")
    bands = [all(sig_c[r] == sig_b[r] for r in range(4 * i, 4 * i + 4)) for i in range(4)]
    print("bands (4 rows each) fully agreeing:", [i + 1 for i, ok in enumerate(bands) if ok],
          "(book figure: band 3)")
    if agree == 11:
        assert est == 0.6875
    assert agree_x == 0


if __name__ == "__main__":
    main()
