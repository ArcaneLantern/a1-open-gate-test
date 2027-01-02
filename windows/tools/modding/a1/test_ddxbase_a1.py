#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Copyright (C) 2026 Maximapple (contributor; see NOTICE)
# Part of the A1 open gate test kit, https://github.com/ArcaneLantern/a1-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
"""Offline Unicorn verifier for standalone RAM-only ILCE-1 4.00 hot/dead-pixel fix (ddxbase_a1_v1).

  python3 -B test_ddxbase_a1.py --firmware DIR
  A1_FW_DIR=DIR python3 -B test_ddxbase_a1.py

Checks:
  1. Zero byte overlap across all existing coprocessor ranges in windows/tools/modding/designs/*.json
     (ogsq_a1_v5, outsz2560_a1_v1, lcdratio32_a1_v1, lcdfill_a1_v1, ogh2880_a1_v5, ogbb_a1_v5, fhband_a1_v4).
  2. ARM Thumb-2 Unicorn emulation against real ILCE-1 4.00 cpapp-b.bin:
     - Stock heights 2430, 2446, 2460 left completely untouched on all 4 modes (0x820, 0x2820, 0x8c0, 0x28c0).
     - Open gate heights 2880, 2892, 2906 redirected and matching Sony's converter chain
       (unpack=0x317a24, convert=0x316c08, cut=0x317910, code=4, 2x2 binning) on all 4 modes,
       both halves, both lists, flips, edge cases, missing stores, and oversized lists.
     - 8K modes 0x280, 0x2c0 left untouched even at height 4860.
     - ddxbase alone fails (proving ddxcopy BIN2 is required); ddxcopy alone changes nothing.
     - Double-apply refusal, wrong-byte refusal, and clean putback restoration on the design JSONs.
  3. AArch64 Unicorn emulation of libJit_a1_{D,E,F,G}{16,17}.so (when present):
     - Cave-before-commit apply (D16 -> E16 -> F16 -> G16) matching design JSONs byte-for-byte.
     - Double-apply refusal (NOTHING TO DO, 0 writes).
     - Wrong-guard refusal (every guard flipped once -> 0 writes).
     - Wrong-byte refusal (first site corrupted -> 0 writes).
     - Lost-write undo (lose=1 -> NOT DONE, stock restored byte-for-byte).
     - Commit-before-cave putback (G17 -> F17 -> E17 -> D17) restoring stock byte-for-byte.

Status: OFFLINE-EMULATED ONLY — not yet tested on physical hardware.
"""
import argparse
import hashlib
import json
import os
import random
import struct
import sys
from pathlib import Path

from capstone import CS_ARCH_ARM, CS_MODE_THUMB, Cs
from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_HOOK_MEM_UNMAPPED, UC_MODE_THUMB, Uc, UcError
from unicorn import arm64_const as A64
from unicorn import arm_const as A32

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[1]
DESIGNS = TOOLS / "modding" / "designs"
CT6 = TOOLS / "camera_tests" / "CT6_memory_read_check"
HELPER_A1 = CT6 / "helper_a1"

BASE = 0x108000
CAVE_LO, CAVE_HI = 0xB11D7F, 0xB12000
COPY, LOAD, PLACES_AT = 0x6E49FA, 0x7D626E, 0xBFB7F0
COPY_AT, COPY_SITE = 0xB11D90, 0x7D63F0
BASE_AT, BASE_CALL, BASE_LOOKUP, BASE_NEXT = 0xB11F4C, 0x7D6CA0, 0x7D6DD6, 0x7D6CA6
LOADER_CALLS = dict(unit=0x6E4A90, origin=0x6E4AF4, lengths=0x6E4AAC, fast=0x252410)
SONY_CHAIN = (0x317A24, 0x316C08, 0x317910)
TABLES = (0x12F5FAC, 0x12F809C, 0x12F5C8C, 0x1562D37, 0x150F788)
SENSOR_SIZE = (8640, 5824)
OG_MODES = {m: ((10, 2208), (2176, 2176)) for m in (0x820, 0x2820, 0x8C0, 0x28C0)}
EIGHT_K_MODES = {0x280: ((0, 4320), (4320, 4320)), 0x2C0: ((0, 4320), (4320, 4320))}
OTHER_MODES = {0x880: ((10, 2208), (2176, 2176))}
STOCK_HEIGHTS = (2430, 2446, 2460)
OG_HEIGHTS = (2880, 2892, 2906)
NORMAL_Y0 = 222
TALL_Y0 = 2

R = [getattr(A32, "UC_ARM_REG_R%d" % i) for i in range(13)]
SP, LR, PC = A32.UC_ARM_REG_SP, A32.UC_ARM_REG_LR, A32.UC_ARM_REG_PC
STOP, STACK, WORK, POOL, HWMEM = 0x20001000, 0x20080000, 0x20090000, 0x20100000, 0xFF000000
END, ROOM = 0x3FFEFFE0, (0x30000, 0x30000, 0x20000)
UNITS = (0xF3500000, 0xF3510000, 0xF3C10000)
SPOT = (0xFF080000, 0xFF0B0000, 0xFF000000)
NAME = (0, 0x30000, 0)
GARBAGE = random.Random(5).randbytes(0x400)
MD = Cs(CS_ARCH_ARM, CS_MODE_THUMB)

DDX_BUNDLE = ("ddxcopy_a1_cave_v1", "ddxcopy_a1_commit_v1", "ddxbase_a1_cave_v1", "ddxbase_a1_commit_v1")
LIB_STEPS = (
    ("ddxcopy_a1_cave_v1", "D16", "D17"),
    ("ddxcopy_a1_commit_v1", "E16", "E17"),
    ("ddxbase_a1_cave_v1", "F16", "F17"),
    ("ddxbase_a1_commit_v1", "G16", "G17"),
)


class Wrong(Exception):
    pass


def need(ok, why):
    if not ok:
        raise Wrong(why)


def find_cpapp(firmware):
    p = Path(firmware)
    if p.is_file():
        return p
    hits = sorted(p.rglob("cpapp-b.bin"))
    need(len(hits) > 0, "no cpapp-b.bin found under %s" % p)
    a1_hits = [h for h in hits if "a1_400" in h.parts or ("ILCE-1" in h.parts and "4.00" in h.parts)]
    if a1_hits:
        return a1_hits[0]
    need(len(hits) == 1, "multiple cpapp-b.bin files found; pass the ILCE-1 4.00 path directly")
    return hits[0]


def load_design(name):
    return json.loads((DESIGNS / ("%s.json" % name)).read_text(encoding="utf-8"))


def sites_of(name):
    d = load_design(name)
    return [(int(s["ram_address"], 16), bytes.fromhex(s["old"]), bytes.fromhex(s["new"])) for s in d["sites"]]


def check_overlaps_and_layout():
    bundle = load_design("ddxbase_a1_v1")
    need([x["design"] for x in bundle["apply_order"]] == list(DDX_BUNDLE), "apply_order mismatch")
    need([x["design"] for x in bundle["putback_order"]] == list(reversed(DDX_BUNDLE)), "putback_order mismatch")

    ddx_ranges = []
    for name in DDX_BUNDLE:
        for a, o, _ in sites_of(name):
            ddx_ranges.append((name, a, a + len(o)))
    # Confirm cave boundaries and 16-byte zero guards inside 0xb11d7f..0xb12000.
    copy_d = load_design("ddxcopy_a1_cave_v1")
    base_d = load_design("ddxbase_a1_cave_v1")
    need(int(copy_d["sites"][0]["ram_address"], 16) == COPY_AT and len(copy_d["sites"]) == 103, "ddxcopy cave layout mismatch")
    need(int(base_d["sites"][0]["ram_address"], 16) == BASE_AT and len(base_d["sites"]) == 39, "ddxbase cave layout mismatch")
    need(CAVE_LO <= COPY_AT - 16 and BASE_AT + 156 + 16 <= CAVE_HI, "cave guards outside 0xb11d7f..0xb12000")
    for dn, z_addr in (("ddxcopy_a1_cave_v1", COPY_AT - 16), ("ddxcopy_a1_cave_v1", COPY_AT + 412),
                       ("ddxbase_a1_cave_v1", BASE_AT - 16), ("ddxbase_a1_cave_v1", BASE_AT + 156)):
        gs = {int(g["ram_address"], 16): bytes.fromhex(g["bytes"]) for g in load_design(dn)["guards"]}
        need(gs.get(z_addr) == bytes(16), "%s missing 16 B zero guard at %#x" % (dn, z_addr))

    skip = set(DDX_BUNDLE) | {"ddxbase_a1_v1"}
    checked_designs, checked_ranges = 0, 0
    for jf in sorted(DESIGNS.glob("*.json")):
        if jf.stem in skip:
            continue
        d = json.loads(jf.read_text(encoding="utf-8"))
        rs = []
        for k in ("sites", "patches"):
            for item in d.get(k, []):
                if item.get("binary") in ("av-cam.bin", "libmpr.so", "appFw.so"):
                    continue
                addr_s = item.get("ram_address") or item.get("addr")
                if addr_s:
                    a = int(addr_s, 16)
                    rs.append((a, a + len(bytes.fromhex(item["old"]))))
        for item in d.get("guards", []):
            addr_s = item.get("ram_address") or item.get("addr")
            if addr_s:
                a = int(addr_s, 16)
                rs.append((a, a + len(bytes.fromhex(item["bytes"]))))
        checked_designs += 1
        checked_ranges += len(rs)
        for a, b in rs:
            for dn, x, y in ddx_ranges:
                need(not (a < y and x < b), "overlap between %s [%#x..%#x) and %s [%#x..%#x)" % (jf.name, a, b, dn, x, y))
    print("PASS  overlap check: %d upstream designs, %d coprocessor ranges, 0 byte overlaps" % (checked_designs, checked_ranges))
    return checked_designs, checked_ranges


def pack(px):
    g = {}
    for x, y in px:
        g[(y << 16) | ((x >> 2) << 4)] = g.get((y << 16) | ((x >> 2) << 4), 0) | (1 << (x & 3))
    e = [k | g[k] for k in sorted(g)]
    return e + [END] * (2 - len(e) % 2)


def pixels(entries):
    return [((e >> 4 & 0xFFF) * 4 + b, e >> 16 & 0x3FFF) for e in entries for b in range(4) if (e >> b) & 1]


def bin2_rule(px):
    return {(X >> 2 << 1 | (X & 1), Y >> 2 << 1 | (Y & 1)) for X, Y in px}


def in_window(px, x0, y0, w, h):
    return {(x - x0, y - y0) for x, y in bin2_rule(px) if x0 <= x < x0 + w and y0 <= y < y0 + h}


def apply_words(buf, word_list):
    out = bytearray(buf)
    for a, old, new in word_list:
        need(out[a - BASE:a - BASE + 4] == old, "old-value guard failed at %#x (got %s, want %s)" % (a, out[a - BASE:a - BASE + 4].hex(), old.hex()))
        out[a - BASE:a - BASE + 4] = new
    return bytes(out)


def putback_words(buf, word_list):
    out = bytearray(buf)
    for a, old, new in word_list:
        need(out[a - BASE:a - BASE + 4] == new, "putback guard failed at %#x (got %s, want %s)" % (a, out[a - BASE:a - BASE + 4].hex(), new.hex()))
        out[a - BASE:a - BASE + 4] = old
    return bytes(out)


def check_guard_and_putback(stock_img):
    all_apply = [w for name in DDX_BUNDLE for w in sites_of(name)]
    all_putback = [w for name in reversed(DDX_BUNDLE) for w in sites_of(name)]
    patched = apply_words(stock_img, all_apply)
    # Double-apply must fail on old-value guard.
    refused = False
    try:
        apply_words(patched, all_apply)
    except Wrong:
        refused = True
    need(refused, "double-apply was not refused by old-value guard")
    # Wrong byte at each site must fail.
    bad = bytearray(stock_img)
    bad[BASE_CALL - BASE] ^= 0xFF
    refused = False
    try:
        apply_words(bytes(bad), all_apply)
    except Wrong:
        refused = True
    need(refused, "wrong-byte state at hook was not refused")
    # Clean putback must restore stock byte-for-byte.
    restored = putback_words(patched, all_putback)
    need(restored == stock_img, "putback did not restore exact stock cpapp-b.bin bytes")
    print("PASS  design guard checks: double-apply refused, wrong-byte refused, ordered putback exact")


class CameraARM:
    def __init__(self, image_bytes):
        self.d = bytes(image_bytes)
        self.u = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        u = self.u
        for a, n in ((0, 0x2400000), (0x20000000, 0x400000), (0xF3500000, 0x800000), (HWMEM, 0x100000)):
            u.mem_map(a, n)
        u.mem_write(BASE, self.d)
        u.reg_write(A32.UC_ARM_REG_C1_C0_2, u.reg_read(A32.UC_ARM_REG_C1_C0_2) | (0xF << 20))
        u.reg_write(A32.UC_ARM_REG_FPEXC, 0x40000000)
        u.hook_add(UC_HOOK_MEM_UNMAPPED, self.fault)
        self.log, self.origin, self.sent, self.where, self.fast = [], None, None, None, None
        self.calls, away = {}, set()
        for i in MD.disasm(self.d[LOAD - BASE:LOAD - BASE + 0x2C0], LOAD):
            if i.mnemonic in ("bl", "blx") and i.op_str.startswith("#"):
                self.calls[i.address] = int(i.op_str[1:], 16)
            elif i.mnemonic == "b.w" and not (LOAD <= int(i.op_str[1:], 16) < LOAD + 0x2C0) and int(i.op_str[1:], 16) != COPY_AT:
                away.add(int(i.op_str[1:], 16))
            if i.mnemonic == "pop" and "pc" in i.op_str and i.address > LOAD + 0x180:
                break
        self.copy_at = [a for a, t in self.calls.items() if t == COPY or t == COPY_AT]
        u.hook_add(UC_HOOK_CODE, self.step, begin=LOAD, end=LOAD + 0x2C0)
        for t in away:
            u.hook_add(UC_HOOK_CODE, self.left, begin=t, end=t)

    def fault(self, u, kind, a, n, v, _):
        self.log.append(("fault", hex(a), hex(u.reg_read(PC))))
        return False

    def r32(self, a, n):
        return struct.unpack("<%dI" % n, bytes(self.u.mem_read(a, 4 * n)))

    def step(self, u, a, n, _):
        t = self.calls.get(a)
        if t is None or a in self.copy_at or t == LOADER_CALLS["unit"]:
            return
        r = [u.reg_read(x) for x in R[:4]]
        if t == LOADER_CALLS["origin"]:
            self.origin = (r[2], r[1])
        elif t == LOADER_CALLS["lengths"]:
            self.where, self.sent = self.r32(r[1], 2), self.r32(r[2], 2)
        elif t == LOADER_CALLS["fast"]:
            self.fast = (self.r32(r[1], 2), self.r32(r[2], 2))
        self.log.append((hex(t), *(hex(x) for x in r[:2])))
        u.reg_write(R[0], 0)
        u.reg_write(PC, (a + 4) | 1)

    def left(self, u, a, n, _):
        self.log.append(("at the end", hex(a), hex(u.reg_read(R[0]))))
        u.reg_write(R[0], 0)
        u.reg_write(PC, u.reg_read(LR))

    def call(self, fn, *args, count=2000000000, sp=STACK):
        u = self.u
        for r, v in zip(R, args):
            u.reg_write(r, v & 0xFFFFFFFF)
        u.reg_write(SP, sp)
        u.reg_write(LR, STOP | 1)
        u.emu_start(fn | 1, STOP, count=count)
        need((u.reg_read(PC) & ~1) == STOP, "%#x did not return" % fn)
        return u.reg_read(R[0])

    def sony_right(self, entries, x0, y0, w, h):
        unpack, convert, cut = SONY_CHAIN
        u = self.u
        at = [POOL + 0x20000 + k * 0xB0000 for k in range(4)]
        for i, (kind, count) in enumerate(((1, len(entries)), (2, 0), (2, 0), (2, 0))):
            u.mem_write(WORK + 0x40 * i, struct.pack("<8I", 0, 0xB0000 - 0x100, at[i], 0, (0xB0000 - 0x100) // 4, kind, count, 0))
        u.mem_write(at[0], struct.pack("<%dI" % len(entries), *entries))
        need(self.call(unpack, WORK, WORK + 0x40) == 0, "Sony unpack failed")
        u.mem_write(WORK + 0x200, struct.pack("<4Ihh", WORK + 0x40, WORK + 0x80, WORK + 0xC0, 4, 0, 0))
        need(self.call(convert, WORK + 0x200) == 0, "Sony convert (code=4) failed")
        u.mem_write(WORK + 0x240, struct.pack("<4H", x0, y0, x0 + w, y0 + h))
        need(self.call(cut, WORK + 0x80, WORK + 0xC0, WORK + 0x240) == 0, "Sony cut failed")
        k = self.r32(WORK + 0xC0 + 0x18, 1)[0]
        return list(struct.iter_unpack("<HH", bytes(u.mem_read(at[3], 4 * k))))

    def store(self, entries, lack=()):
        u, (t1, t2, on, off, ver) = self.u, TABLES
        u.mem_write(on, struct.pack("<I", 1))
        u.mem_write(off, b"\0")
        u.mem_write(ver, b"\x07")
        pool = POOL
        for t, which in ((t1, 4), (t2, 5)):
            u.mem_write(t, bytes(0x20F0))
            u.mem_write(t + 8, struct.pack("<I", pool))
            u.mem_write(t + 0x10, struct.pack("<II", len(entries), len(entries)))
            k = 0
            for i, e in enumerate(entries):
                data = struct.pack("<%dI" % len(e[which]), *e[which])
                x, y, w, h = e[3]
                u.mem_write(t + 0x18 + 8 * i, struct.pack("<IBxH", 0x7777 if (which - 4, i) in lack else e[0], e[1], i))
                u.mem_write(t + 0x978 + 8 * i, struct.pack("<II", k, len(data)))
                u.mem_write(t + 0x12D8 + 12 * i, struct.pack("<BBHHHHBB", e[2], 0, x, y, w, h, 1, 0))
                u.mem_write(pool + k, data)
                k += len(data)
            pool += 0x100000

    def load(self, mode, key, unit, window, switches=(1, 0, 1, 0)):
        u = self.u
        u.mem_write(HWMEM, bytes(0x100000))
        sp = STACK - 0x100
        desc, rect, keyp, cache, hw, sw = sp + 0x18, sp + 0xC, WORK + 0x300, WORK + 0x340, WORK + 0x3C0, WORK + 0x400
        x, y, w, h = window
        u.mem_write(sp - 0x400, GARBAGE + bytes(0x40))
        u.mem_write(rect, struct.pack("<HHii", h, w, y, x))
        u.mem_write(keyp, struct.pack("<IB", mode, key) + bytes(3))
        u.mem_write(cache, struct.pack("<I", 0xFFFF) + bytes(0x3C))
        u.mem_write(hw, struct.pack("<4I", 0, UNITS[unit], WORK + 0x440, WORK + 0x480))
        u.mem_write(sw, struct.pack("<4I", *switches))
        self.log, self.origin, self.sent, self.where, self.fast = [], None, None, None, None
        self.call(BASE_LOOKUP, desc, keyp, sw, sp=sp)
        u.mem_write(sp - 0x400, b"\xff" * 0x400)
        fp = sp + 0x80
        u.mem_write(fp + 0xC, struct.pack("<I", sw))
        kept = {4: 0x44444444, 5: rect, 6: keyp, 7: fp, 8: hw, 9: sw, 10: 0xAAAAAAAA, 11: desc}
        for r, v in {0: cache, 1: hw, 2: desc, 3: 0x33333333, 12: 0xCCCCCCCC, **kept}.items():
            u.reg_write(R[r], v)
        u.reg_write(SP, sp)
        u.reg_write(LR, 0x1111)
        try:
            u.emu_start(BASE_CALL | 1, BASE_NEXT, count=20000000)
        except UcError as ex:
            raise Wrong("%s at %#x, %s" % (ex, u.reg_read(PC), self.log[-3:]))
        need((u.reg_read(PC) & ~1) == BASE_NEXT, "did not return to %#x" % BASE_NEXT)
        need(u.reg_read(SP) == sp and all(u.reg_read(R[r]) == v for r, v in kept.items()), "callee-saved register or sp changed")
        need(not any(l[0] == "fault" for l in self.log), "memory fault: %s" % self.log[-2:])
        return dict(
            memory=bytes(u.mem_read(HWMEM, 0x100000)),
            origin=self.origin,
            sent=self.sent,
            where=self.where,
            fast=self.fast,
            log=list(self.log),
            cache=bytes(u.mem_read(cache, 0x18)),
            desc=self.r32(desc, 8),
        )


def got(r, unit):
    need(r["sent"] and r["origin"] is not None, "no list sent")
    out, used = [], 0
    for n, at in zip(r["sent"], r["where"]):
        need((at == NAME[unit] + used or not n) and n % 8 == 0 and used + n <= ROOM[unit], "bad list name/length")
        e = list(struct.unpack_from("<%dI" % (n // 4), r["memory"], SPOT[unit] - HWMEM + used))
        if e and e[-1] == END:
            e.pop()
        need(all(a < b and (a >> 4) != (b >> 4) for a, b in zip(e, e[1:])) and all((x & 15) and not (x >> 30) for x in e), "bad list order")
        out.append([(x - r["origin"][0] * 4, y - r["origin"][1]) for x, y in pixels(e)])
        used += n
    lo = SPOT[unit] - HWMEM
    need(not any(r["memory"][:lo]) and not any(r["memory"][lo + used:]), "wrote outside list room")
    return out


def hard(rng, x0, y0, w, h):
    X = lambda x: (x >> 1 << 2) + (x & 1)
    edge = [x for c in (x0, x0 + w) for x in range(c - 6, c + 6)] + [rng.randrange(x0, x0 + w) for _ in range(6)]
    rows = [y for c in (y0, y0 + h) for y in range(c - 3, c + 3)] + [rng.randrange(y0, y0 + h) for _ in range(6)]
    px = set()
    for y in rows:
        for x in edge:
            if x >= 0 and y >= 0:
                for dx in (0, 2):
                    for dy in (0, 2):
                        if rng.random() < 0.6:
                            px.add((X(x) + dx, X(y) + dy))
    for _ in range(40):
        a, b = rng.randrange(0, SENSOR_SIZE[0] - 40), rng.randrange(0, SENSOR_SIZE[1] - 8)
        px |= {(a + i, b + j) for i in range(rng.choice((4, 8, 13))) for j in range(rng.choice((1, 2, 4, 5)))}
    return {(x, y) for x, y in px if x < SENSOR_SIZE[0] and y < SENSOR_SIZE[1]}


def sprinkle(rng, n):
    return {(rng.randrange(SENSOR_SIZE[0]), rng.randrange(SENSOR_SIZE[1])) for _ in range(n)}


def verify_arm(stock_img):
    rng = random.Random(0xA1400)
    patched = apply_words(stock_img, [w for name in DDX_BUNDLE for w in sites_of(name)])
    base_only = apply_words(stock_img, [w for name in ("ddxbase_a1_cave_v1", "ddxbase_a1_commit_v1") for w in sites_of(name)])
    copy_only = apply_words(stock_img, [w for name in ("ddxcopy_a1_cave_v1", "ddxcopy_a1_commit_v1") for w in sites_of(name)])

    cam, stock = CameraARM(patched), CameraARM(stock_img)
    og_checks, stock_checks, k8_checks, big_checks = 0, 0, 0, 0

    # 1. Open gate heights 2880, 2892, 2906 on all 4 modes, both halves, Sony-matching (code=4).
    for mode, halves in OG_MODES.items():
        for h in OG_HEIGHTS:
            for half, (x0, w) in enumerate(halves):
                lists = [hard(rng, x0, TALL_Y0, w, h) | sprinkle(rng, 25), hard(rng, x0, TALL_Y0, w, h) | sprinkle(rng, 25)]
                full = [pack(p) for p in lists]
                small = [pack(in_window(p, x0, NORMAL_Y0, w, 2460)) for p in lists]
                flip = rng.choice((0, 0x20, 0x40, 0x60))
                cam.store([(mode, 1 + half | flip, 0, (x0, NORMAL_Y0, w, 2460), *small), (0x8000, 0x10 | flip, 2, (0, 0, 0, 0), *full)])
                r = cam.load(mode, 1 + half | flip, half, (x0, TALL_Y0, w, h))
                for a, p, e in zip(got(r, half), lists, full):
                    want = in_window(p, x0, TALL_Y0, w, h)
                    sony = cam.sony_right(e, x0, TALL_Y0, w, h)
                    need(set(sony) == want and len(sony) == len(want), "Python rule != Sony converter")
                    need(len(a) == len(set(a)) and set(a) == want, "OG mode %#x h=%d half=%d mismatch" % (mode, h, half + 1))
                    og_checks += 1
        # Missing store cases + third unit + boundary shifts on 2906.
        for half, (x0, w) in enumerate(halves):
            lists = [hard(rng, x0, TALL_Y0, w, 2906), hard(rng, x0, TALL_Y0, w, 2906)]
            full = [pack(p) for p in lists]
            small = [pack(in_window(p, x0, NORMAL_Y0, w, 2460)) for p in lists]
            for lack in (((0, 1),), ((1, 1),), ((0, 0),), ((1, 0),)):
                cam.store([(mode, 1 + half, 0, (x0, NORMAL_Y0, w, 2460), *small), (0x8000, 0x10, 2, (0, 0, 0, 0), *full)], lack)
                r = cam.load(mode, 1 + half, half, (x0, TALL_Y0, w, 2906))
                for k, (a, p, e) in enumerate(zip(got(r, half), lists, full)):
                    if (k, 1) in lack:
                        need(not a, "expected empty missing list")
                    else:
                        need(set(a) == set(cam.sony_right(e, x0, TALL_Y0, w, 2906)), "lack %s mismatch" % (lack,))
                    og_checks += 1
            for k in range(4):
                dx, dy = (k % 4 - 2) * 2, k % 5
                unit = 2 if k == 3 else half
                cam.store([(mode, 1 + half, 0, (x0, NORMAL_Y0, w, 2460), *small), (0x8000, 0x10, 2, (0, 0, 0, 0), *full)])
                r = cam.load(mode, 1 + half, unit, (x0 + dx, TALL_Y0 + dy, w - 8, 2906 - 9 - k))
                for a, e in zip(got(r, unit), full):
                    need(set(a) == set(cam.sony_right(e, x0 + dx, TALL_Y0 + dy, w - 8, 2906 - 9 - k)), "shifted window mismatch")
                    og_checks += 1

    # 2. Stock heights 2430, 2446, 2460 untouched on all 4 modes (+ other mode 0x880).
    for mode, halves in {**OG_MODES, **OTHER_MODES}.items():
        for h in STOCK_HEIGHTS:
            for unit, (x0, w) in enumerate(halves):
                p = [hard(rng, x0, NORMAL_Y0, w, h) | sprinkle(rng, 100) for _ in range(2)]
                own = [pack({(x - x0, y - NORMAL_Y0) for x, y in q if x0 <= x < x0 + w and NORMAL_Y0 <= y < NORMAL_Y0 + h}) for q in p]
                full = [pack(q) for q in p]
                store = [(0x8000, 0x10, 2, (0, 0, 0, 0), *full), (mode, 1 + unit, 0, (x0, NORMAL_Y0, w, h), *own)]
                stock.store(store)
                cam.store(store)
                a = stock.load(mode, 1 + unit, unit, (x0, NORMAL_Y0, w, h))
                b = cam.load(mode, 1 + unit, unit, (x0, NORMAL_Y0, w, h))
                need(a == b, "stock mode %#x h=%d unit=%d changed!" % (mode, h, unit))
                stock_checks += 1

    # 3. 8K modes 0x280, 0x2c0 untouched even at height 4860.
    for mode, halves in EIGHT_K_MODES.items():
        for h in (2460, 4860):
            for unit, (x0, w) in enumerate(halves):
                p = [sprinkle(rng, 120) for _ in range(2)]
                own = [pack({(x - x0, y - 0) for x, y in q if x0 <= x < x0 + w and 0 <= y < 2460}) for q in p]
                full = [pack(q) for q in p]
                store = [(0x8000, 0x10, 2, (0, 0, 0, 0), *full), (mode, 1 + unit, 0, (x0, 0, w, 2460), *own)]
                stock.store(store)
                cam.store(store)
                a = stock.load(mode, 1 + unit, unit, (x0, 0, w, h))
                b = cam.load(mode, 1 + unit, unit, (x0, 0, w, h))
                need(a == b, "8K mode %#x h=%d unit=%d changed!" % (mode, h, unit))
                k8_checks += 1

    # 4. Oversized lists stay within hardware room.
    x0, w = OG_MODES[0x820][0]
    rows = range(TALL_Y0 * 2, (TALL_Y0 + 2906) * 2, 16)
    big = {(x + rng.randrange(2) + rng.randrange(2) * 2, y) for y in rows for x in range((x0 + 6) * 2 // 4 * 4, x0 * 2 + 1200, 8)}
    for lists in ((big, big), (set(sorted(big)[:40001]), big)):
        full = [pack(p) for p in lists]
        cam.store([(0x820, 1, 0, (x0, NORMAL_Y0, w, 2460), [END] * 2, [END] * 2), (0x8000, 0x10, 2, (0, 0, 0, 0), *full)])
        r = cam.load(0x820, 1, 0, (x0, TALL_Y0, w, 2906))
        a = got(r, 0)
        need(sum(r["sent"]) <= ROOM[0], "oversized list exceeded hardware room")
        for l, p in zip(a, lists):
            need(set(l) <= in_window(p, x0, TALL_Y0, w, 2906), "oversized list emitted wrong pixel")
        big_checks += 1

    # 5. Control: ddxbase alone fails; ddxcopy alone leaves stock untouched.
    only_b = CameraARM(base_only)
    x0, w = OG_MODES[0x820][0]
    lists = [hard(rng, x0, TALL_Y0, w, 2880), hard(rng, x0, TALL_Y0, w, 2880)]
    full = [pack(p) for p in lists]
    small = [pack(in_window(p, x0, NORMAL_Y0, w, 2460)) for p in lists]
    only_b.store([(0x820, 1, 0, (x0, NORMAL_Y0, w, 2460), *small), (0x8000, 0x10, 2, (0, 0, 0, 0), *full)])
    rb = only_b.load(0x820, 1, 0, (x0, TALL_Y0, w, 2880))
    ab = got(rb, 0)[0]
    wb = in_window(lists[0], x0, TALL_Y0, w, 2880)
    need(set(ab) != wb, "expected ddxbase alone to mismatch on 2x2 binned A1")
    only_c = CameraARM(copy_only)
    only_c.store([(0x820, 1, 0, (x0, NORMAL_Y0, w, 2460), *small), (0x8000, 0x10, 2, (0, 0, 0, 0), *full)])
    stock.store([(0x820, 1, 0, (x0, NORMAL_Y0, w, 2460), *small), (0x8000, 0x10, 2, (0, 0, 0, 0), *full)])
    need(only_c.load(0x820, 1, 0, (x0, NORMAL_Y0, w, 2460)) == stock.load(0x820, 1, 0, (x0, NORMAL_Y0, w, 2460)), "ddxcopy alone changed stock output")

    print(
        "PASS  ARM Thumb-2 cpapp-b.bin: OG %d checks (4 modes x heights 2880/2892/2906 + shifts/missing), stock %d checks (2430/2446/2460 + 0x880), 8K %d checks (0x280/0x2c0 up to 4860), oversized %d checks, 0 failed; ddxbase-alone mismatch confirmed (%d extra, %d missing of %d)"
        % (og_checks, stock_checks, k8_checks, big_checks, len(set(ab) - wb), len(wb - set(ab)), len(wb))
    )
    return og_checks, stock_checks, k8_checks, big_checks


class _CPMem:
    """Coprocessor memory model: cpapp-b.bin at 0x108000, zeros elsewhere."""

    def __init__(self, image):
        self.pages, self.image = {}, image

    def page(self, a):
        a &= ~0xFFF
        if a not in self.pages:
            p = bytearray(4096)
            if BASE <= a < BASE + len(self.image):
                chunk = self.image[a - BASE:a - BASE + 4096]
                p[:len(chunk)] = chunk
            self.pages[a] = p
        return self.pages[a]

    def read(self, a, n):
        return bytes(self.page(a + k)[(a + k) & 0xFFF] for k in range(n))

    def write(self, a, data):
        for k, v in enumerate(data):
            self.page(a + k)[(a + k) & 0xFFF] = v

    def snapshot(self):
        return {a: bytes(p) for a, p in self.pages.items()}


class _AArch64LibRun:
    """Self-contained AArch64 Unicorn runner for readcheck.c level 16/17 shared libraries."""

    LOAD_BASE = 0x40000000
    STUB_BASE = 0x50000000
    STACK_TOP = 0x60080000
    RET_ADDR = 0x60100000
    DMA_PHYS = 0x410000000
    DMA_VA = 0x70000000
    MMAP_NEXT = 0x71000000
    RESULT_PATH = "/tmp_wbshd/readcheck_result.txt"

    def __init__(self, libbytes, mem, allowed, lose=None):
        self.mem, self.allowed, self.lose = mem, allowed, lose
        self.bad, self.n_writes = None, 0
        self.writes, self.fds, self.next_fd = {}, {}, 10
        self.mmap_next = self.MMAP_NEXT
        self.maps = {}
        from unicorn import UC_ARCH_ARM64, UC_HOOK_INTR, UC_MODE_ARM
        self.uc = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        u = self.uc
        u.mem_map(self.LOAD_BASE, 0x200000)
        u.mem_map(self.STUB_BASE, 0x10000)
        u.mem_map(self.STACK_TOP - 0x40000, 0x40000)
        u.mem_map(self.RET_ADDR, 0x10000)
        u.mem_map(self.DMA_VA, 0x10000)
        u.mem_write(self.RET_ADDR, b"\x00\x00\x00\x14")

        # Parse ELF64 program headers and dynamic section with stdlib struct only.
        e_phoff = struct.unpack_from("<Q", libbytes, 0x20)[0]
        e_phentsize, e_phnum = struct.unpack_from("<HH", libbytes, 0x36)
        dyn_vaddr, max_end = None, 0
        for i in range(e_phnum):
            p_type, _p_flags, p_off, p_vaddr, _p_paddr, p_filesz, p_memsz, _p_align = struct.unpack_from(
                "<IIQQQQQQ", libbytes, e_phoff + i * e_phentsize
            )
            if p_type == 1:
                u.mem_write(self.LOAD_BASE + p_vaddr, libbytes[p_off:p_off + p_filesz])
                max_end = max(max_end, p_vaddr + p_memsz)
            elif p_type == 2:
                dyn_vaddr = p_vaddr
        need(dyn_vaddr is not None and max_end < 0x180000, "unexpected ELF64 layout")
        tags = {}
        off = self.LOAD_BASE + dyn_vaddr
        while True:
            d_tag, d_val = struct.unpack("<qQ", bytes(u.mem_read(off, 16)))
            off += 16
            if d_tag == 0:
                break
            tags[d_tag] = d_val
        # DT_STRTAB=5, DT_SYMTAB=6, DT_RELA=7, DT_RELASZ=8, DT_JMPREL=23, DT_PLTRELSZ=2, DT_INIT_ARRAY=25
        strtab = self.LOAD_BASE + tags[5]
        symtab = self.LOAD_BASE + tags[6]
        self.imports = {}
        stub_i = 0

        def sym_name(idx):
            st_name = struct.unpack("<I", bytes(u.mem_read(symtab + idx * 24, 4)))[0]
            end = st_name
            raw = bytearray()
            while True:
                b = u.mem_read(strtab + end, 1)[0]
                if b == 0:
                    break
                raw.append(b)
                end += 1
            return raw.decode("ascii")

        def sym_stub(idx):
            nonlocal stub_i
            name = sym_name(idx)
            for addr, existing in self.imports.items():
                if existing == name:
                    return addr
            addr = self.STUB_BASE + stub_i * 16
            stub_i += 1
            u.mem_write(addr, b"\xc0\x03\x5f\xd6")  # ret
            self.imports[addr] = name
            return addr

        def apply_rela(table_off, table_sz):
            for r in range(0, table_sz, 24):
                r_off, r_info, r_add = struct.unpack("<QQq", bytes(u.mem_read(self.LOAD_BASE + table_off + r, 24)))
                r_type, r_sym = r_info & 0xFFFFFFFF, r_info >> 32
                where = self.LOAD_BASE + r_off
                if r_type == 1027:  # R_AARCH64_RELATIVE
                    u.mem_write(where, struct.pack("<Q", self.LOAD_BASE + r_add))
                elif r_type in (1025, 1026):  # GLOB_DAT / JUMP_SLOT
                    st_val = struct.unpack("<Q", bytes(u.mem_read(symtab + r_sym * 24 + 8, 8)))[0]
                    target = (self.LOAD_BASE + st_val) if st_val else sym_stub(r_sym)
                    u.mem_write(where, struct.pack("<Q", target + r_add))
                else:
                    raise Wrong("unsupported relocation type %d" % r_type)

        if 7 in tags and 8 in tags:
            apply_rela(tags[7], tags[8])
        if 23 in tags and 2 in tags:
            apply_rela(tags[23], tags[2])
        self.ctor = struct.unpack("<Q", bytes(u.mem_read(self.LOAD_BASE + tags[25], 8)))[0]
        u.hook_add(UC_HOOK_CODE, self._on_import, begin=self.STUB_BASE, end=self.STUB_BASE + 0x1000)
        u.hook_add(UC_HOOK_INTR, self._on_svc)

    def _cstr(self, va):
        out = bytearray()
        while True:
            b = self.uc.mem_read(va, 1)[0]
            if b == 0:
                return out.decode("utf-8", "replace")
            out.append(b)
            va += 1

    def _on_import(self, uc, address, _size, _data):
        x = lambda n: uc.reg_read(getattr(A64, "UC_ARM64_REG_X%d" % n))
        name, ret = self.imports.get(address), 0
        if name == "_Z9dmm_allocjPj":
            uc.mem_write(x(1), struct.pack("<I", 0x1234))
            ret = self.DMA_PHYS
        elif name == "_Z8dmm_freej":
            pass
        elif name == "sen_dma_transfer":
            d, src, dst, n = x(0) & 0xFFFFFFFF, x(1), x(2), x(3) & 0xFFFFFFFF
            cp = src if d == 0 else dst
            if d not in (0, 1) or (dst if d == 0 else src) != self.DMA_PHYS or (cp & 63) or (n & 63) or not (0 < n <= 4096) or cp < BASE or cp + n > 0x10000000:
                self.bad = "invalid DMA transfer: dir=%d src=%#x dst=%#x n=%d" % (d, src, dst, n)
                uc.emu_stop()
                return
            if d == 0:
                uc.mem_write(self.DMA_VA, self.mem.read(cp, n))
            else:
                data, now = bytes(uc.mem_read(self.DMA_VA, n)), self.mem.read(cp, n)
                for k in range(n):
                    if data[k] != now[k] and data[k] not in self.allowed.get(cp + k, ()):
                        self.bad = "disallowed write at %#x: %#x" % (cp + k, data[k])
                        uc.emu_stop()
                        return
                self.n_writes += 1
                if self.lose != self.n_writes:
                    self.mem.write(cp, data)
        else:
            self.bad = "unexpected import %r" % name
            uc.emu_stop()
            return
        uc.reg_write(A64.UC_ARM64_REG_X0, ret)
        uc.reg_write(A64.UC_ARM64_REG_PC, uc.reg_read(A64.UC_ARM64_REG_X30))

    def _on_svc(self, uc, _intno, _data):
        nr = uc.reg_read(A64.UC_ARM64_REG_X8)
        x = lambda n: uc.reg_read(getattr(A64, "UC_ARM64_REG_X%d" % n))
        ret = 0
        if nr == 56:  # openat
            path, flags = self._cstr(x(1)), x(2)
            if path == self.RESULT_PATH and (flags & 3) == 1:
                fd = self.next_fd
                self.next_fd += 1
                self.fds[fd] = ("write", path)
                self.writes[path] = bytearray()
                ret = fd
            elif path == "/dev/mem":
                fd = self.next_fd
                self.next_fd += 1
                self.fds[fd] = ("devmem", path)
                ret = fd
            elif path in ("/sys/module/liro/parameters", "/proc/driver/pcie"):
                fd = self.next_fd
                self.next_fd += 1
                self.fds[fd] = ("dir", path)
                ret = fd
            else:
                ret = -2
        elif nr == 57:  # close
            self.fds.pop(x(0), None)
        elif nr == 61:  # getdents64
            ret = 0
        elif nr == 63:  # read
            ret = 0
        elif nr == 64:  # write
            fd, buf, count = x(0), x(1), x(2)
            info = self.fds.get(fd)
            if info and info[0] == "write":
                self.writes[info[1]].extend(bytes(uc.mem_read(buf, count)))
                ret = count
            else:
                ret = -9
        elif nr == 175:  # geteuid
            ret = 0
        elif nr == 222:  # mmap
            length, off = x(1), x(5)
            if off != self.DMA_PHYS:
                ret = -1
            else:
                va = self.DMA_VA
                self.maps[va] = length
                ret = va
        elif nr == 215:  # munmap
            self.maps.pop(x(0), None)
        else:
            self.bad = "unexpected syscall %d" % nr
            uc.emu_stop()
            return
        uc.reg_write(A64.UC_ARM64_REG_X0, ret & 0xFFFFFFFFFFFFFFFF)

    def go(self):
        self.uc.reg_write(A64.UC_ARM64_REG_SP, self.STACK_TOP - 0x1000)
        self.uc.reg_write(A64.UC_ARM64_REG_X30, self.RET_ADDR)
        self.uc.emu_start(self.ctor, self.RET_ADDR, count=2000000000)
        if not self.bad and self.uc.reg_read(A64.UC_ARM64_REG_PC) != self.RET_ADDR:
            self.bad = "constructor did not return"
        return self


def verify_libs(stock_img):
    need_libs = [HELPER_A1 / ("libJit_a1_%s.so" % s) for _, ap, pb in LIB_STEPS for s in (ap, pb)]
    if not all(p.is_file() for p in need_libs):
        print("SKIP  AArch64 library emulation (build_ddxbase_a1.sh has not built all 8 .so files)")
        return 0
    sys.path.insert(0, str(CT6))
    import a1_run  # noqa: E402

    checks = 0
    for _, ap, pb in LIB_STEPS:
        for step in (ap, pb):
            fname, pin, _ = a1_run.WRITE_STEPS[step]
            got_sha = hashlib.sha256((HELPER_A1 / fname).read_bytes()).hexdigest()
            need(got_sha == pin, "pin mismatch for %s" % step)
            checks += 1

    def go(libbytes, mem, allowed, lose=None):
        r = _AArch64LibRun(libbytes, mem, allowed, lose=lose).go()
        return r, bytes(r.writes.get(_AArch64LibRun.RESULT_PATH, b"")).decode("utf-8", "replace")

    def changed_only(mem, before, allowed):
        for a, p in mem.pages.items():
            b = before.get(a)
            if b is None:
                b = stock_img[a - BASE:a - BASE + 4096].ljust(4096, b"\0") if BASE <= a < BASE + len(stock_img) else bytes(4096)
            if any(p[k] != b[k] and (a + k) not in allowed for k in range(4096)):
                return False
        return True

    # Full ordered apply: D16 -> E16 -> F16 -> G16.
    mem = _CPMem(stock_img)
    before = mem.snapshot()
    for dname, ap, _ in LIB_STEPS:
        step_allowed = {a + k: (ob, nb) for a, o, n in sites_of(dname) for k, (ob, nb) in enumerate(zip(o, n))}
        before_step = mem.snapshot()
        r, t = go((HELPER_A1 / ("libJit_a1_%s.so" % ap)).read_bytes(), mem, step_allowed)
        need(not r.bad and "DONE:" in t and changed_only(mem, before_step, step_allowed), "%s apply failed: %s" % (ap, r.bad or t[-200:]))
        if ap == "E16":
            need(all(mem.read(a, 4) == n for a, _, n in sites_of("ddxcopy_a1_cave_v1")), "E16 ran without ddxcopy cave")
        if ap == "G16":
            need(all(mem.read(a, 4) == n for a, _, n in sites_of("ddxbase_a1_cave_v1")), "G16 ran without ddxbase cave")
        checks += 1
        r2, t2 = go((HELPER_A1 / ("libJit_a1_%s.so" % ap)).read_bytes(), mem, step_allowed)
        need(not r2.bad and "NOTHING TO DO" in t2 and r2.n_writes == 0, "%s double-apply did not report NOTHING TO DO" % ap)
        checks += 1

    # Full ordered putback: G17 -> F17 -> E17 -> D17.
    for dname, _, pb in reversed(LIB_STEPS):
        step_allowed = {a + k: (ob, nb) for a, o, n in sites_of(dname) for k, (ob, nb) in enumerate(zip(o, n))}
        before_step = mem.snapshot()
        r, t = go((HELPER_A1 / ("libJit_a1_%s.so" % pb)).read_bytes(), mem, step_allowed)
        need(not r.bad and "DONE:" in t and changed_only(mem, before_step, step_allowed), "%s putback failed: %s" % (pb, r.bad or t[-200:]))
        if pb == "F17":
            need(all(mem.read(a, 4) == o for a, o, _ in sites_of("ddxbase_a1_commit_v1")), "F17 ran before ddxbase commit undone")
        if pb == "D17":
            need(all(mem.read(a, 4) == o for a, o, _ in sites_of("ddxcopy_a1_commit_v1")), "D17 ran before ddxcopy commit undone")
        checks += 1
    need(changed_only(mem, before, {}), "putback did not restore exact stock image")
    checks += 1

    # Wrong-guard, wrong-byte, and lost-write undo on each step.
    for dname, ap, _pb in LIB_STEPS:
        d = load_design(dname)
        step_allowed = {a + k: (ob, nb) for a, o, n in sites_of(dname) for k, (ob, nb) in enumerate(zip(o, n))}
        lb = (HELPER_A1 / ("libJit_a1_%s.so" % ap)).read_bytes()
        for g in d["guards"]:
            m = _CPMem(stock_img)
            ga = int(g["ram_address"], 16)
            m.write(ga, bytes([m.read(ga, 1)[0] ^ 1]))
            r, _ = go(lb, m, step_allowed)
            need(not r.bad and r.n_writes == 0, "%s wrote with wrong guard at %#x" % (ap, ga))
            checks += 1
        m = _CPMem(stock_img)
        a0 = int(d["sites"][0]["ram_address"], 16)
        m.write(a0, b"\x5a\x5a\x5a\x5a")
        r, _ = go(lb, m, step_allowed)
        need(not r.bad and r.n_writes == 0, "%s wrote over foreign byte at %#x" % (ap, a0))
        checks += 1
        m = _CPMem(stock_img)
        mb = m.snapshot()
        r, t = go(lb, m, step_allowed, lose=1)
        need(not r.bad and "NOT DONE" in t and changed_only(m, mb, {}), "%s lost-write undo failed" % ap)
        checks += 1

    print("PASS  AArch64 libJit_a1_{D,E,F,G}{16,17}.so: %d checks, 0 failed (apply/putback order, pins, guards, undo)" % checks)
    return checks


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--firmware", default=os.environ.get("A1_FW_DIR"), help="ILCE-1 4.00 firmware dir or cpapp-b.bin path (or set A1_FW_DIR)")
    a = ap.parse_args()
    if not a.firmware:
        ap.error("--firmware DIR (or A1_FW_DIR env var) is required")
    cp_path = find_cpapp(a.firmware)
    stock_img = cp_path.read_bytes()
    need(hashlib.sha256(stock_img).hexdigest() == load_design("ddxbase_a1_v1")["artifact_sha256"], "cpapp-b.bin SHA-256 mismatch")
    check_overlaps_and_layout()
    check_guard_and_putback(stock_img)
    verify_arm(stock_img)
    verify_libs(stock_img)
    print("ALL OFFLINE CHECKS PASSED (OFFLINE-EMULATED ONLY — not yet tested on physical hardware)")


if __name__ == "__main__":
    try:
        main()
    except Wrong as ex:
        sys.exit("FAIL: %s" % ex)
