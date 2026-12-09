# Recovering function names from a stripped Go binary (no plugins, 60 lines of Python)

`go build -ldflags="-s -w"` removes ELF `.symtab` and DWARF — but a Go program still carries `.gopclntab`, because the runtime needs it for stack unwinding and panics. That table holds **function names and entry offsets**.

This repo is the reproducible lab: a tiny Go target, a stdlib-only parser, and the exact output.

## Result

```
== stripped: symtab=0 dynsym=0 size=1515680
nfunc=1798 nfiles=246 pcln_off=0x55bb8
recovered_funcs=1798
FOUND main.secretFlag @ 0x499e40
FOUND main.add @ 0x499e60
FOUND main.main @ 0x499ec0
== disasm at main.secretFlag(0x499e40): 32 insns
GO_SYMBOL_RECOVER: PASS
```

- Target: x86-64 Linux ELF, Go 1.27.4, `-s -w`.
- `readelf -s` on the stripped binary: **0 symbols**; the parser still recovers **1798/1798** function names.
- Cross-check: the same parser on the unstripped `go_plain` returns identical names and addresses — so the data really comes from `.gopclntab`, not a leftover symbol table.

## The two layouts that matter

`.gopclntab` header (Go 1.20+), little-endian:

| field | type |
|---|---|
| magic | u32 (`0xFFFFFFF1`) |
| pad, minLC, ptrSize | 2+1+1 bytes |
| nfunc, nfiles | u64 |
| textStart | u64 |
| funcnameOffset, cuOffset, filetabOffset, pctabOffset, pclnOffset | u64 ×5 |

`functab` sits at `pclntab + pclnOffset`, one 8-byte record per function:

```
{ entryoff u32, funcoff u32 }
```

- `entryoff` is relative to the **`.text` section start** → `vaddr = .text.sh_addr + entryoff`.
- `funcoff` is relative to the **functab base** → `_func` record.
- `_func + 4` is `nameoff int32`, relative to `funcnametab` base (`pclntab + funcnameOffset`).

## Mistakes that cost me an hour

1. **Using `textStart` from the header.** In this build it is `0`, so `textStart + entryoff` yields a file offset; `objdump --start-address` then decodes 0 instructions. Use `.text.sh_addr`.
2. **Inlining silently eats your target.** The first build had `add`/`secretFlag` inlined into `main`; pclntab only listed `main.main`. Add `//go:noinline`, rebuild, and all three appear. If a parser “fails” on one function but recovers thousands, check inlining before blaming the parser.

## Why defenders should care

- “Stripped Go is not reversible” is false. Function boundaries, names, and (with more work) file/line tables survive.
- Malware written in Go is commonly built `-s -w`; pclntab still leaks package paths (`main.*`, `internal/...`) and call structure — high-value triage features.
- Counter-tooling like `garble` rewrites or wipes pclntab names; a parser returning garbage or 0 functions is itself a *signal* that garble was used.

## Reproduce

```bash
go build -ldflags="-s -w" -o go_stripped main.go   # Go 1.27.4
readelf -s go_stripped | head                       # 0 symbols
python3 recover.py ./go_stripped
```

`recover.py` uses only the Python standard library.

## Limits

- Function names + entry only; `pcfile`/`pcln` line tables (varint pcvalue) not parsed.
- x86-64 Linux ELF only; Mach-O/PE locate the section differently (`__gopclntab` / `.rdata`).
- Go 1.18/1.19 headers lack `nfiles`; version branch needed.
- Not yet tested against a garble-obfuscated sample.

License: MIT.
