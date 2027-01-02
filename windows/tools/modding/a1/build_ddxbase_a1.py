#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Copyright (C) 2026 Maximapple (contributor; see NOTICE)
# Part of the A1 open gate test kit, https://github.com/ArcaneLantern/a1-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
"""Build the standalone RAM-only ILCE-1 4.00 hot/dead-pixel fix steps (ddxbase_a1_v1).

Based on Arcane Lantern's hotpixel builder (build_hotpixel.py) and Maximapple's ddxbase step
(redirect.S). Emits the four ordered coprocessor RAM word designs (cave before commit on apply;
commit undone before cave on putback), the combined summary design ddxbase_a1_v1.json, and the
four helper/expected_words_*.h headers consumed by helper/readcheck.c (levels 16/17).

  python3 -B build_ddxbase_a1.py --firmware DIR
  A1_FW_DIR=DIR python3 -B build_ddxbase_a1.py

DIR may point directly to cpapp-b.bin or to any extracted firmware folder containing it.
Needs ziglang (python -m ziglang), capstone, and pyelftools. Optional env var AL_ZIG_PYTHON
selects the Python interpreter that has ziglang installed.

Status: OFFLINE-EMULATED ONLY — not yet tested on physical hardware.
"""
import argparse
import hashlib
import json
import os
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

from capstone import CS_ARCH_ARM, CS_MODE_THUMB, Cs
from elftools.elf.elffile import ELFFile

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1]
DESIGNS = TOOLS / "modding" / "designs"
HEADERS = TOOLS / "camera_tests" / "CT6_memory_read_check" / "helper"

BASE = 0x108000
CAVE_LO, CAVE_HI = 0xB11D7F, 0xB12000
FRAME = 0x50
PLACES = (0xFF080000, 0x30000, 0, 0xFF0B0000, 0x30000, 0x30000, 0xFF000000, 0x20000, 0)
FLAGS = [
    "-target", "thumb-freestanding-eabi", "-mcpu=cortex_a9", "-Os",
    "-ffreestanding", "-fno-unwind-tables", "-fno-asynchronous-unwind-tables",
    "-fno-stack-protector", "-fomit-frame-pointer", "-fno-sanitize=all",
    "-Wall", "-Wextra", "-Werror",
]
CFG = dict(
    model="ILCE-1",
    fw="4.00",
    build="a1_400",
    form="BIN2",
    copy=0x6E49FA,
    load=0x7D626E,
    places=0xBFB7F0,
    copy_at=0xB11D90,
    copy_site=0x7D63F0,
    copy_back=0x7D63FE,
    desc=7,
    cache=6,
    base_at=0xB11F4C,
    base_call=0x7D6CA0,
    base_lookup=0x7D6DD6,
    base_next=0x7D6CA6,
    normal_rows=2460,
)
MD = Cs(CS_ARCH_ARM, CS_MODE_THUMB)


class BuildRefused(Exception):
    pass


def need(ok, why):
    if not ok:
        raise BuildRefused(why)


def find_cpapp(firmware):
    p = Path(firmware)
    if p.is_file():
        return p
    hits = sorted(p.rglob("cpapp-b.bin"))
    need(len(hits) > 0, "no cpapp-b.bin found under %s" % p)
    # Prefer an a1_400 match when given a multi-body firmware root.
    a1_hits = [h for h in hits if "a1_400" in h.parts or ("ILCE-1" in h.parts and "4.00" in h.parts)]
    if a1_hits:
        return a1_hits[0]
    need(len(hits) == 1, "multiple cpapp-b.bin files found; pass the ILCE-1 4.00 path directly")
    return hits[0]


def branch(at, to, link):
    d = to - (at + 4)
    need(d % 2 == 0 and -(1 << 24) <= d < (1 << 24), "branch out of range: %#x -> %#x" % (at, to))
    s, i1, i2 = (d >> 24) & 1, (d >> 23) & 1, (d >> 22) & 1
    return struct.pack(
        "<HH",
        0xF000 | (s << 10) | ((d >> 12) & 0x3FF),
        (0xD000 if link else 0x9000) | ((1 ^ i1 ^ s) << 13) | ((1 ^ i2 ^ s) << 11) | ((d >> 1) & 0x7FF),
    )


def zig(*cmd):
    py = os.environ.get("AL_ZIG_PYTHON", sys.executable)
    r = subprocess.run([py, "-m", "ziglang", *map(str, cmd)], capture_output=True, text=True)
    need(r.returncode == 0, "zig %s failed:\n%s" % (cmd[0], r.stderr[-3000:]))


def link(sources, defs, at, syms, first):
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        objs = []
        for s in sources:
            zig("cc", *FLAGS, *["-D%s" % d for d in defs], "-c", HERE / s, "-o", td / (s + ".o"))
            objs.append(td / (s + ".o"))
        ld_lines = ["%s = %#x;\n" % kv for kv in syms.items()]
        ld_lines.append(
            "SECTIONS { . = %#x; .text : { %s } /DISCARD/ : { *(.comment) *(.note*) *(.ARM*) } }\nENTRY(%s)\n"
            % (at, " ".join('"*%s.o"(.text .text.*)' % s for s in sources), first)
        )
        (td / "link.ld").write_text("".join(ld_lines), encoding="ascii")
        zig("ld.lld", "-m", "armelf", "-static", "-O1", "-T", td / "link.ld", *objs, "-o", td / "out.elf")
        with open(td / "out.elf", "rb") as f:
            e = ELFFile(f)
            t = e.get_section_by_name(".text")
            need(t["sh_addr"] == at, "linked code not at %#x" % at)
            extra = [s.name for s in e.iter_sections() if (s["sh_flags"] & 2) and s.name != ".text" and s["sh_size"]]
            need(not extra, "unexpected allocated sections: %s" % extra)
            sym = {x.name: x["st_value"] & ~1 for x in e.get_section_by_name(".symtab").iter_symbols()}
            need(sym[first] == at, "%s is not first" % first)
            return t.data().ljust(-(-t["sh_size"] // 4) * 4, b"\0"), sym


def hold(text, at, ways_out, name):
    seen, stores = 0, []
    for i in MD.disasm(text, at):
        seen += i.size
        m = i.mnemonic.replace(".w", "")
        need(not m.startswith(("svc", "bkpt", "udf", "mcr", "mrc", "cps", "v", "msr", "mrs", "ldrex", "strex")),
             "%s: disallowed instruction %s" % (name, m))
        if (m.startswith("b") and not m.startswith(("bic", "bfi", "bfc"))) or m.startswith("cb"):
            if m == "bx":
                need(i.op_str == "lr", "%s: unexpected bx %s" % (name, i.op_str))
                continue
            to = int(i.op_str.split("#")[-1], 16)
            need(at <= to < at + len(text) or (to, m in ("bl", "blx")) in ways_out,
                 "%s: unexpected branch %#x -> %#x" % (name, i.address, to))
        if m.startswith("st"):
            stores.append(i.op_str)
    need(len(text) - seen < 4, "%s: undecoded trailing bytes (%d of %d)" % (name, seen, len(text)))
    return stores


def header_text(step, what, sites, guards):
    hx = lambda v: ", ".join("0x%02x" % c for c in v)
    return (
        "/* Generated by modding/a1/build_ddxbase_a1.py (ILCE-1, firmware 4.00): %s Do not edit. */\n" % what
        + "/* Words of the coprocessor's program (cpapp-b.bin 4.00): %d site(s), %d guard(s). */\n" % (len(sites), len(guards))
        + '#define WORDS_DESIGN "%s"\n' % step
        + "struct ram_word { u32 address; u8 stock[4]; u8 changed[4]; };\n"
        + "static const struct ram_word ram_words[] = {\n"
        + "".join("    { %#x, { %s }, { %s } },\n" % (a, hx(o), hx(n)) for a, o, n in sites)
        + "};\n"
        + "/* bytes beside the sites that must be as listed before anything is written */\n"
        + "struct ram_guard { u32 address; u32 len; u8 bytes[16]; };\n"
        + "static const struct ram_guard ram_guards[] = {\n"
        + "".join("    { %#x, %d, { %s } },\n" % (a, len(v), hx(v.ljust(16, b"\0"))) for a, v in guards)
        + "};\n"
    )


def cut(text, at):
    return [(at + k, bytes(4), text[k:k + 4]) for k in range(0, len(text), 4)]


def design_json(step, title, sha, sites, guards, note):
    return {
        "design": step,
        "build": CFG["build"],
        "camera": "ILCE-1 (A1), firmware 4.00",
        "title": title,
        "kind": "ram_words",
        "artifact": "cpapp-b.bin 4.00 (ILCE-1), RAM only: no flash write",
        "artifact_sha256": sha,
        "generated_by": "windows/tools/modding/a1/build_ddxbase_a1.py",
        "status": "OFFLINE-EMULATED ONLY — not yet tested on physical hardware",
        "summary": {
            "sites": len(sites),
            "bytes": 4 * len(sites),
            "guards": len(guards),
            "note": note,
        },
        "sites": [
            {"ram_address": hex(a), "old": o.hex(), "new": n.hex()}
            for a, o, n in sites
        ],
        "guards": [
            {"ram_address": hex(a), "bytes": v.hex()}
            for a, v in guards
        ],
        "restore": "put back commit before cave (G17 -> F17 -> E17 -> D17), or cold boot (battery out for 10 seconds)",
    }


def build(firmware):
    cp_path = find_cpapp(firmware)
    d = cp_path.read_bytes()
    sha = hashlib.sha256(d).hexdigest()
    at = lambda a, n: d[a - BASE:a - BASE + n]

    # Verify Sony's functions, hardware table, and hook sites in cpapp-b.bin.
    copy_ins = [(i.mnemonic, i.op_str) for i in MD.disasm(at(CFG["copy"], 0x96), CFG["copy"])]
    need(
        copy_ins[:4] == [("push", "{r4, r5, r6, r7, lr}"), ("add", "r7, sp, #0xc"), ("push.w", "{r8, sb, fp}"), ("ldr", "r6, [r0, #4]")]
        and copy_ins[-1] == ("pop", "{r4, r5, r6, r7, pc}")
        and ("movw", "r6, #%#x" % (CFG["places"] & 0xFFFF)) in copy_ins
        and ("movt", "r6, #%#x" % (CFG["places"] >> 16)) in copy_ins,
        "Sony copy routine mismatch at %#x" % CFG["copy"],
    )
    load_ins = [(i.mnemonic, i.op_str) for i in MD.disasm(at(CFG["load"], 12), CFG["load"])]
    need(
        load_ins[:4] == [("push", "{r4, r5, r6, r7, lr}"), ("add", "r7, sp, #0xc"), ("push.w", "{r8, sb, sl, fp}"), ("sub", "sp, #0x2c")],
        "Sony load routine mismatch at %#x" % CFG["load"],
    )
    need(struct.unpack("<9I", at(CFG["places"], 36)) == PLACES, "hardware place table mismatch")

    calls = [a for a in range(BASE, BASE + len(d) - 4, 2) if (d[a - BASE + 1] & 0xF8) == 0xF0 and at(a, 4) == branch(a, CFG["copy"], True)]
    need(len(calls) == 1 and CFG["load"] < calls[0] < CFG["load"] + 0x240, "unexpected copy call sites: %s" % [hex(x) for x in calls])
    call = calls[0]
    need(
        CFG["copy_back"] == call + 4
        and [(i.mnemonic, i.op_str) for i in MD.disasm(at(CFG["copy_site"], call - CFG["copy_site"]), CFG["copy_site"])]
        == [("ldr", "r2, [r0, #4]"), ("ldr", "r3, [r0, #0xc]"), ("mov", "r0, sl"), ("stm.w", "sp, {r5, r8, sb, fp}")],
        "copy stub prologue mismatch at %#x" % CFG["copy_site"],
    )

    copy_text, copy_sym = link(
        ["hotpixel_a1.S"],
        [CFG["form"], "STUB", "PLACE_TABLE=%#xu" % CFG["places"], "CACHE=%d" % CFG["cache"], "DESC=%d" % CFG["desc"], "FRAME=%#x" % FRAME],
        CFG["copy_at"],
        {"sony_copy": CFG["copy"], "sony_back": CFG["copy_back"], "place_table": CFG["places"]},
        "entry",
    )
    stores = hold(copy_text, CFG["copy_at"], {(CFG["copy"], False), (CFG["copy_back"], False)}, "hotpixel_a1")
    need(len(copy_text) == 412, "expected 412-byte ddxcopy routine, got %d" % len(copy_text))
    need(CAVE_LO <= CFG["copy_at"] - 16 and CFG["copy_at"] + len(copy_text) + 16 <= CAVE_HI, "ddxcopy cave outside 0xb11d7f..0xb12000")
    need(not any(at(CFG["copy_at"] - 16, 16 + len(copy_text) + 16)), "ddxcopy cave or 16-byte guards not zero")

    base_text, base_sym = link(
        ["redirect.S"],
        ["NORMAL_ROWS=%d" % CFG["normal_rows"], "A1"],
        CFG["base_at"],
        {"sony_lookup": CFG["base_lookup"], "sony_load": CFG["load"], "sony_next": CFG["base_next"]},
        "redirect",
    )
    hold(base_text, CFG["base_at"], {(CFG["base_lookup"], True), (CFG["load"], True), (CFG["base_next"], False)}, "redirect")
    need(len(base_text) == 156, "expected 156-byte ddxbase routine, got %d" % len(base_text))
    need(CAVE_LO <= CFG["base_at"] - 16 and CFG["base_at"] + len(base_text) + 16 <= CAVE_HI, "ddxbase cave outside 0xb11d7f..0xb12000")
    need(not any(at(CFG["base_at"] - 16, 16 + len(base_text) + 16)), "ddxbase cave or 16-byte guards not zero")
    need(CFG["copy_at"] + len(copy_text) + 16 <= CFG["base_at"] - 16, "zero guard gap missing between ddxcopy and ddxbase caves")

    was_base = b"\x2b\x46" + branch(CFG["base_call"] + 2, CFG["load"], True)
    need(at(CFG["base_call"], len(was_base)) == was_base and CFG["base_next"] == CFG["base_call"] + len(was_base), "ddxbase hook bytes mismatch")

    steps = [
        (
            "ddxcopy_a1_cave_v1",
            "D16",
            "D17",
            "Compact Thumb-2 BIN2+STUB defect-list copying routine in the 0xb11d7f..0xb12000 code cave (412 B at 0xb11d90).",
            cut(copy_text, CFG["copy_at"]),
            [
                (CFG["copy_at"] - 16, bytes(16)),
                (CFG["copy_at"] + len(copy_text), bytes(16)),
                (CFG["copy"], at(CFG["copy"], 16)),
                (CFG["places"], at(CFG["places"], 16)),
                (CFG["copy_site"] - 16, at(CFG["copy_site"] - 16, 16)),
            ],
            "Apply BEFORE ddxbase_a1_commit_v1 / ddxcopy_a1_commit_v1; put back AFTER ddxcopy_a1_commit_v1.",
        ),
        (
            "ddxcopy_a1_commit_v1",
            "E16",
            "E17",
            "Branch at 0x7d63f0 sending Sony's copy call through ddxcopy_a1_cave_v1 (0xb11d90).",
            [(CFG["copy_site"], at(CFG["copy_site"], 4), branch(CFG["copy_site"], CFG["copy_at"], False))],
            [
                (CFG["copy_site"] - 16, at(CFG["copy_site"] - 16, 16)),
                (CFG["copy_site"] + 4, at(CFG["copy_site"] + 4, 16)),
            ],
            "Apply AFTER ddxcopy_a1_cave_v1; put back BEFORE ddxcopy_a1_cave_v1.",
        ),
        (
            "ddxbase_a1_cave_v1",
            "F16",
            "F17",
            "Maximapple's ddxbase redirect routine (NORMAL_ROWS=2460, modes 0x820/0x2820/0x8c0/0x28c0) in the 0xb11d7f..0xb12000 code cave (156 B at 0xb11f4c).",
            cut(base_text, CFG["base_at"]),
            [
                (CFG["base_at"] - 16, bytes(16)),
                (CFG["base_at"] + len(base_text), bytes(16)),
                (CFG["base_call"] - 16, at(CFG["base_call"] - 16, 16)),
            ],
            "Apply AFTER ddxcopy_a1_commit_v1 and BEFORE ddxbase_a1_commit_v1; put back AFTER ddxbase_a1_commit_v1.",
        ),
        (
            "ddxbase_a1_commit_v1",
            "G16",
            "G17",
            "Branch at 0x7d6ca0 sending Sony's defect-list load through ddxbase_a1_cave_v1 (0xb11f4c).",
            [(CFG["base_call"], at(CFG["base_call"], 4), branch(CFG["base_call"], CFG["base_at"], False))],
            [
                (CFG["base_call"] - 16, at(CFG["base_call"] - 16, 16)),
                (CFG["base_call"] + 4, at(CFG["base_call"] + 4, 16)),
            ],
            "Apply LAST (after ddxbase_a1_cave_v1); put back FIRST (before ddxbase_a1_cave_v1).",
        ),
    ]

    DESIGNS.mkdir(parents=True, exist_ok=True)
    HEADERS.mkdir(parents=True, exist_ok=True)
    for step, _ap, _pb, what, sites, guards, note in steps:
        (DESIGNS / ("%s.json" % step)).write_text(
            json.dumps(design_json(step, what, sha, sites, guards, note), indent=1) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        (HEADERS / ("expected_words_%s.h" % step)).write_text(
            header_text(step, what, sites, guards),
            encoding="ascii",
            newline="\n",
        )

    combined = {
        "design": "ddxbase_a1_v1",
        "build": CFG["build"],
        "camera": "ILCE-1 (A1), firmware 4.00",
        "title": "Optional RAM-only hot/dead-pixel fix for A1 4K 3:2 Open Gate (ddxbase + compact BIN2 ddxcopy)",
        "kind": "ordered_ram_words_bundle",
        "artifact": "cpapp-b.bin 4.00 (ILCE-1), RAM only: no flash write",
        "artifact_sha256": sha,
        "generated_by": "windows/tools/modding/a1/build_ddxbase_a1.py",
        "status": "OFFLINE-EMULATED ONLY — not yet tested on physical hardware",
        "cave_range": [hex(CAVE_LO), hex(CAVE_HI)],
        "normal_rows_threshold": CFG["normal_rows"],
        "modes": ["0x820", "0x2820", "0x8c0", "0x28c0"],
        "apply_order": [
            {"step": "D16", "design": "ddxcopy_a1_cave_v1"},
            {"step": "E16", "design": "ddxcopy_a1_commit_v1"},
            {"step": "F16", "design": "ddxbase_a1_cave_v1"},
            {"step": "G16", "design": "ddxbase_a1_commit_v1"},
        ],
        "putback_order": [
            {"step": "G17", "design": "ddxbase_a1_commit_v1"},
            {"step": "F17", "design": "ddxbase_a1_cave_v1"},
            {"step": "E17", "design": "ddxcopy_a1_commit_v1"},
            {"step": "D17", "design": "ddxcopy_a1_cave_v1"},
        ],
        "hooks": [
            ["ddxcopy_a1_cave_v1", "ddxcopy_a1_commit_v1"],
            ["ddxbase_a1_cave_v1", "ddxbase_a1_commit_v1"],
        ],
        "recovery": "Run hotpixel_putback (G17 -> F17 -> E17 -> D17), or cold boot (battery out for 10 seconds) to return the camera to stock.",
        "notes": [
            "Stock 4K heights 2430, 2446, and 2460 are left untouched; open gate heights 2880, 2892, and 2906 are redirected to the full-sensor 0x8000 list.",
            "8K modes 0x280 and 0x2c0 are excluded by the mode filter even at height 4860.",
            "ogsq_a1_v5 reads mode 0x14 (2x2 binning, code=4), so ddxcopy_a1 (BIN2) is required alongside ddxbase_a1.",
            "Both routines share the sole 641-byte zero code cave 0xb11d7f..0xb12000 with 16-byte zero guards on every boundary (32 zero bytes between the two caves).",
            "Stores in hotpixel_a1.S: " + "; ".join(sorted(set(stores))),
        ],
    }
    (DESIGNS / "ddxbase_a1_v1.json").write_text(
        json.dumps(combined, indent=1) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(
        "ddxbase_a1_v1 built from %s (sha256 %s...): ddxcopy %d B at %#x (entry %#x, hotpixel %#x, hook %#x); ddxbase %d B at %#x (entry %#x, hook %#x)"
        % (
            cp_path.name,
            sha[:16],
            len(copy_text),
            CFG["copy_at"],
            copy_sym["entry"],
            copy_sym["hotpixel"],
            CFG["copy_site"],
            len(base_text),
            CFG["base_at"],
            base_sym["redirect"],
            CFG["base_call"],
        )
    )


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--firmware", default=os.environ.get("A1_FW_DIR"), help="ILCE-1 4.00 firmware dir or cpapp-b.bin path (or set A1_FW_DIR)")
    a = ap.parse_args()
    if not a.firmware:
        ap.error("--firmware DIR (or A1_FW_DIR env var) is required")
    try:
        build(a.firmware)
    except BuildRefused as ex:
        sys.exit("REFUSED: %s" % ex)


if __name__ == "__main__":
    main()
