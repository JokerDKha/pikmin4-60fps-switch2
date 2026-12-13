#!/usr/bin/env python3
"""
Pikmin 4 - Nintendo Switch 2 Edition (v2.0.0) : 60 FPS + Pikmin movement patcher.

Patches the game's exefs 'main' directly, for loaders that cannot read IPS32.
No third-party packages needed - the LZ4 decoder is built in.

    python3 patch_pikmin4_main.py <path to original main> [-o main]
"""
import argparse, hashlib, struct, sys

BUILD_ID = "D3A417650133546A11EDFB4EF0FE70B9"

def lz4_decompress(src, dst_size):
    dst = bytearray(dst_size); s = 0; d = 0; n = len(src); mv = memoryview(src)
    while s < n:
        tok = src[s]; s += 1
        ll = tok >> 4
        if ll == 15:
            while True:
                b = src[s]; s += 1; ll += b
                if b != 255: break
        if ll:
            dst[d:d+ll] = mv[s:s+ll]; s += ll; d += ll
        if s >= n: break
        off = src[s] | (src[s+1] << 8); s += 2
        ml = (tok & 15)
        if ml == 15:
            while True:
                b = src[s]; s += 1; ml += b
                if b != 255: break
        ml += 4
        start = d - off
        if off >= ml:
            dst[d:d+ml] = dst[start:start+ml]; d += ml
        else:
            for _ in range(ml):
                dst[d] = dst[start]; d += 1; start += 1
    return bytes(dst)

PATCHES = [
 (0x1e44, "000000000000000000000000000000000000000000000000", "e80f1ff8e8fa039001a143fd2140621ee80741f8c0035fd6", "trampoline: s1 = FApp::DeltaTime"),
 (0x1feb10, "08b543f9080540bd", "a830a8520801271e", "DynamicRes frame time budget 33.3 -> 16.625 ms"),
 (0x3fa724, "35a59f1a", "35008052", "NVN present interval -> 1"),
 (0x3fe8bc, "b7200035", "1f2003d5", "skip FApp::UseFixedTimeStep branch"),
 (0x3fe928, "68925e3961aa47bd1f011a72080c211e", "084ea8520801271e1f2003d51f2003d5", "engine frame cap -> 60 fps"),
 (0x3feaac, "e8003036", "07000014", "skip bUseFixedFrameRate CurrentTime override"),
 (0x3fec84, "c8f43736", "a6ffff17", "skip bUseFixedFrameRate branch"),
 (0x3fecfc, "68093037", "1f2003d5", "skip LastTime override"),
 (0xae2ad0, "201c201e", "1f2003d5", "world delta override #1"),
 (0xae2b20, "281c201e", "0840201e", "world delta override #2"),
 (0x31f6108, "01fd4abd", "4f2f3897", "stuck timer += real delta"),
 (0x31f6250, "01fd4abd", "fd2e3897", "stuck timer += real delta"),
 (0x31f63c8, "01fd4abd", "9f2e3897", "stuck timer += real delta"),
 (0x31f6680, "01fd4abd", "f12d3897", "stuck timer += real delta"),
 (0x31f66ec, "01fd4abd", "d62d3897", "stuck timer += real delta"),
 (0x3200588, "01fd4abd", "2f063897", "stuck timer += real delta"),
 (0x3200b08, "01fd4abd", "cf043897", "stuck timer += real delta"),
 (0x34d04, "00000000000000000000000000000000000000000000000000000000", "e80f1ff8e20f1ffc0101271e48f903b002a143fd4240621e0a1e0614", "threshold trampoline @0x34d04"),
 (0x1bc544, "00000000000000000000000000000000000000000000000000000000", "2108221e2108221e02d0271e2108221e2108221ee20741fca31af917", "threshold trampoline @0x1bc544"),
 (0x2fe8, "0000000000000000", "e80741f8c0035fd6", "threshold trampoline @0x2fe8"),
 (0x31f63b4, "0101271e", "54fa3897", "stuck threshold x (30*dt)^2"),
 (0x31f666c, "0101271e", "a6f93897", "stuck threshold x (30*dt)^2"),
 (0x3200af4, "0101271e", "84d03897", "stuck threshold x (30*dt)^2"),
 (0x3fe86c, "202200b5", "1f2003d5", "UEngine ignores CustomTimeStep entirely -> engine clock always runs"),
 (0x3feee4, "17832a39", "1f832a39", "break frozen-delta loop: engine always measures real time"),
]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input"); ap.add_argument("-o","--output",default="main")
    ap.add_argument("--force",action="store_true",help="patch even if a site does not match")
    ap.add_argument("--verify",action="store_true",
                    help="only report which patches a file already contains; write nothing")
    ap.add_argument("--no-pikmin",action="store_true",
                    help="apply only the 12 frame-rate/speed patches, skip the Pikmin movement fixes")
    a = ap.parse_args()

    d = open(a.input,"rb").read()
    if d[:4] != b"NSO0": sys.exit("Not an NSO file (missing NSO0 magic).")
    bid = d[0x40:0x50].hex().upper()
    print("BuildID:", bid)
    if bid != BUILD_ID:
        sys.exit("Wrong build. This patcher is for %s (Pikmin 4 Switch 2 Edition v2.0.0)." % BUILD_ID)

    flags = struct.unpack_from("<I", d, 0xC)[0]
    segs  = [struct.unpack_from("<III", d, off) for off in (0x10,0x20,0x30)]
    csize = struct.unpack_from("<III", d, 0x60)
    out = []
    print("Decompressing...")
    for i,(s,c) in enumerate(zip(segs,csize)):
        raw = d[s[0]:s[0]+c]
        blob = lz4_decompress(raw, s[2]) if flags & (1<<i) else raw[:s[2]]
        if len(blob) != s[2]: sys.exit("Segment %d decompressed to the wrong size." % i)
        out.append(bytearray(blob))
    text = out[0]
    print("Segments: text %d, rodata %d, data %d bytes" % tuple(len(b) for b in out))

    if a.verify:
        n_on=n_off=n_bad=0
        print("\n%-12s %-56s %s" % ("OFFSET","PATCH","STATE"))
        for va, old, new, why in PATCHES:
            cur = bytes(text[va:va+len(old)//2]).hex()
            st = "APPLIED" if cur==new else ("original" if cur==old else "UNKNOWN %s"%cur)
            n_on += cur==new; n_off += cur==old; n_bad += (cur!=new and cur!=old)
            print("  0x%07X  %-56s %s" % (va+0x100, why, st))
        print("\n%d applied, %d still original, %d unknown  (of %d)" % (n_on,n_off,n_bad,len(PATCHES)))
        return
    patches = PATCHES
    if a.no_pikmin:
        patches = [p for p in PATCHES if "stuck" not in p[3] and "trampoline" not in p[3]]
        print("Applying %d of %d patches (Pikmin fixes skipped)." % (len(patches), len(PATCHES)))
    bad = 0; already = 0
    for va, old, new, why in patches:
        cur = bytes(text[va:va+len(old)//2]).hex()
        if cur == new:
            already += 1; continue
        if cur != old:
            print("  MISMATCH @ %#x  expected %s got %s   (%s)" % (va, old, cur, why)); bad += 1
            if not a.force: continue
        text[va:va+len(new)//2] = bytes.fromhex(new)
        print("  ok  %#x  %-46s %s" % (va, why, new))
    if already == len(patches):
        sys.exit("\nThis file is ALREADY PATCHED - all %d sites carry the patched bytes.\n"
                 "You dropped the output of a previous run. Use the ORIGINAL 'main' from the\n"
                 "game's exefs dump instead." % already)
    if already:
        print("  (%d site(s) were already patched)" % already)
    if bad and not a.force:
        sys.exit("\n%d site(s) did not match; nothing written. Wrong game version?" % bad)

    hdr = bytearray(d[:0x100])
    struct.pack_into("<I", hdr, 0xC, 0x38)
    off = 0x100
    for i,(s,blob) in enumerate(zip(segs,out)):
        struct.pack_into("<III", hdr, 0x10+i*0x10, off, s[1], len(blob))
        struct.pack_into("<I", hdr, 0x60+i*4, len(blob))
        struct.pack_into("32s", hdr, 0xA0+i*0x20, hashlib.sha256(blob).digest())
        off += len(blob)
    with open(a.output,"wb") as f:
        f.write(hdr)
        for blob in out: f.write(blob)
    print("\nWrote %s (%d bytes, uncompressed NSO)." % (a.output, off))
    print("Place it at:  load/0400B7C00933A000/pikmin4_60fps/exefs/main")

main()
