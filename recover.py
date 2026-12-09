#!/usr/bin/env python3
"""从 stripped Go 二进制里恢复函数名（解析 .gopclntab，Go 1.20+ 布局）。"""
import struct
import sys


def read_elf_sections(path):
    data = open(path, "rb").read()
    if data[:4] != b"\x7fELF" or data[4] != 2 or data[5] != 1:
        raise SystemExit("not ELF64 little-endian")
    e_shoff = struct.unpack_from("<Q", data, 0x28)[0]
    e_shentsize, e_shnum, e_shstrndx = struct.unpack_from("<HHH", data, 0x3A)
    secs = []
    for i in range(e_shnum):
        base = e_shoff + i * e_shentsize
        name, typ, flags, addr, off, size = struct.unpack_from("<IIQQQQ", data, base)
        link, info, align, entsize = struct.unpack_from("<IIQQ", data, base + 40)
        secs.append(dict(name=name, typ=typ, addr=addr, off=off, size=size))
    strtab = secs[e_shstrndx]
    for s in secs:
        end = data.index(b"\0", strtab["off"] + s["name"])
        s["sname"] = data[strtab["off"] + s["name"]:end].decode()
    return data, secs


def main():
    path = sys.argv[1]
    data, secs = read_elf_sections(path)
    names = {s["sname"]: s for s in secs}
    symtab = [s for s in secs if s["typ"] == 2]
    print(f"symtab_sections={len(symtab)}")
    if ".gopclntab" not in names:
        raise SystemExit("no .gopclntab")
    gs = names[".gopclntab"]
    base = gs["off"]
    magic, pad, minlc, ptrsize = struct.unpack_from("<IHBB", data, base)
    print(f"pclntab_magic=0x{magic:08x} ptrsize={ptrsize}")
    if magic != 0xFFFFFFF1:
        raise SystemExit(f"unexpected magic 0x{magic:08x}")
    nfunc, nfiles = struct.unpack_from("<QQ", data, base + 8)
    text_start, funcname_off, cu_off, filetab_off, pctab_off, pcln_off = struct.unpack_from(
        "<QQQQQQ", data, base + 24)
    print(f"nfunc={nfunc} nfiles={nfiles} text_start=0x{text_start:x} pcln_off=0x{pcln_off:x}")
    namebase = base + funcname_off
    ftab = base + pcln_off
    text_sec = names[".text"]
    text_vaddr = text_sec["addr"]

    def cstr(off):
        end = data.index(b"\0", off)
        return data[off:end].decode("utf-8", "replace")

    got = []
    for i in range(nfunc):
        entryoff, funcoff = struct.unpack_from("<II", data, ftab + i * 8)
        f = ftab + funcoff
        nameoff = struct.unpack_from("<i", data, f + 4)[0]
        got.append((text_vaddr + entryoff, cstr(namebase + nameoff)))

    print(f"recovered_funcs={len(got)}")
    for addr, name in got:
        if name in ("main.main", "main.add", "main.secretFlag"):
            print(f"FOUND {name} @ 0x{addr:x}")
    wanted = {"main.main", "main.add", "main.secretFlag"}
    have = {n for _, n in got}
    missing = wanted - have
    print(f"missing={sorted(missing)}" if missing else "all_three_present=yes")
    ok = len(symtab) == 0 and not missing and len(got) > 100
    print("GO_SYMBOL_RECOVER: " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
