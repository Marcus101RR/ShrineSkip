"""Unpack a Switch NSO into a flat memory image (text|ro|data at their memory offsets). Pure-python LZ4.

usage: python nso_unpack.py <nso> <out.bin>
"""
import struct, sys

def lz4_block(src, size):
    dst = bytearray(); i = 0; n = len(src)
    while i < n:
        tok = src[i]; i += 1
        lit = tok >> 4
        if lit == 15:
            while True:
                b = src[i]; i += 1; lit += b
                if b != 255: break
        dst += src[i:i+lit]; i += lit
        if i >= n: break
        off = src[i] | (src[i+1] << 8); i += 2
        ml = tok & 15
        if ml == 15:
            while True:
                b = src[i]; i += 1; ml += b
                if b != 255: break
        ml += 4
        st = len(dst) - off
        if off >= ml: dst += dst[st:st+ml]
        else:
            for k in range(ml): dst.append(dst[st+k])
    assert len(dst) == size, (len(dst), size)
    return bytes(dst)

def main():
    d = open(sys.argv[1], "rb").read()
    assert d[:4] == b"NSO0"
    flags = struct.unpack_from("<I", d, 0xC)[0]
    segs = []
    for k in range(3):
        foff, moff, msize = struct.unpack_from("<III", d, 0x10 + 0x10*k)
        csize = struct.unpack_from("<I", d, 0x60 + 4*k)[0]
        raw = d[foff:foff+csize]
        data = lz4_block(raw, msize) if flags & (1 << k) else raw[:msize]
        segs.append((moff, data)); print(f"seg{k} mem=0x{moff:x} size=0x{msize:x} compressed={bool(flags & (1<<k))}")
    end = max(m + len(x) for m, x in segs)
    img = bytearray(end)
    for m, x in segs: img[m:m+len(x)] = x
    open(sys.argv[2], "wb").write(img)

if __name__ == "__main__":
    main()
