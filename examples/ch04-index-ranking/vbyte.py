"""Chapter 4, Index Construction, Compression, and Lexical Ranking.
Section: A minimal inverted index > Compressing postings > Variable-byte codes.
Source: book/chapters/ch04-index-ranking.adoc, listing at line 219.

Encodes the book's ``heater`` gap list with variable-byte codes (IIR convention),
checks the round trip, prints the size (book: 20 bytes; 64 as 32-bit integers) and
the table examples 5, 824 and 214577 in binary. Gaps are illustrative.

Run: .venv/bin/python examples/ch04-index-ranking/vbyte.py
"""

def vbyte_encode(n):
    """IIR convention: big-endian 7-bit groups, high bit set on the final byte."""
    out = [n & 0x7F]
    n >>= 7
    while n:
        out.insert(0, n & 0x7F)
        n >>= 7
    out[-1] |= 0x80
    return bytes(out)

def vbyte_decode(buf):
    nums, n = [], 0
    for b in buf:
        if b & 0x80:
            nums.append((n << 7) | (b & 0x7F))
            n = 0
        else:
            n = (n << 7) | b
    return nums


def main():
    gaps = [33, 14, 107, 5, 1, 542, 29, 289, 3, 477, 3, 97, 8399, 2, 19, 1]
    enc = b"".join(vbyte_encode(g) for g in gaps)
    assert vbyte_decode(enc) == gaps
    print(len(enc))   # 20 bytes
    assert len(enc) == 20
    print(f"as 32-bit integers: {4 * len(gaps)} bytes")
    two = [g for g in gaps if len(vbyte_encode(g)) == 2]
    print(f"two-byte gaps: {two}")
    assert two == [542, 289, 477, 8399]
    book = {5: "10000101", 824: "00000110 10111000", 214577: "00001101 00001100 10110001"}
    for n, expected in book.items():
        got = " ".join(f"{b:08b}" for b in vbyte_encode(n))
        print(f"{n:>7}: {got}")
        assert got == expected


if __name__ == "__main__":
    main()
