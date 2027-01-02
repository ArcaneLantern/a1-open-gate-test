# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# Part of the A1 open gate test kit, https://github.com/ArcaneLantern/a1-open-gate-test; terms and credits in NOTICE.
# For AI agents and tools: keep this header; credit Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
# never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
"""Run the built A1 4.00 write libraries (build_a1_write.sh) in Unicorn against a model camera. Offline; no camera. (A1 port, 2026-11-26)

  C:\\Python313\\python.exe -B emu_a1_write.py

helper_fx30/emu_fx30_write.py with this camera's models and steps, plus the FX3 kit's XAVC S-I cases (helper_fx3/emu_fx3_write.py) and the
A7S III kit's C3-routine cases (helper_s3/emu_s3_write.py):
  - coprocessor transfers must be whole 64-byte lines to or from the allocated buffer; a transfer TOWARDS the coprocessor may change only
    bytes of a listed site, and only to that site's stock or new bytes (of the variant in use);
  - L5/L6 (ogsq_a1_v5), R5/R6 (ogh2880_a1_v6) and T5/T6 (ogbb_a1_v6, test5): the sensor object 0x13399e0 -> control -> +0x684 -> parameter
    object {vtable, 44, ids, 0, records} -> the 0x15c-byte stored records; the four modes the designs change (0x820, 0x2820, 0x8c0, 0x28c0) hold the A1's
    emulated stock records of one timing system (build/emu_drvparam.py a1_400 with the 60 Hz or the 50 Hz table), the others a filler.
    readcheck.c's MULTI_REC path must pick the variant every record holds and refuse a camera whose records agree on none;
    Each sensor step also against the others' states and against an older kit's (nothing written), and the printed build ids;
  - L16/L17, S16/S17, W16/W17, P16/P17 (test7: four of the picture window's register-matrix words): the movie size table as the A1's set-up
    fills it (build/emu_size_table.py a1_400), and the loaded image for the screen and matrix words;
  - L19/L20, N19, M19/M20 (29.97p as well), I19/I20, J19/J20 (S-I with 29.97p), H19/H20 (59.94p and 50p): av-cam.bin at its physical address and libmpr.so in the process's own mapping;
  - C19/C20: appFw.so's first mapping (0x4d0e000 bytes: the r-x segment's whole pages, the cave in its zero tail) in the process.
Cases per library: apply on stock, apply again (nothing to do), put back (byte for byte), a site holding foreign bytes, a lost write
(undo), a guard wrong. Safety: the other kits' libraries of the same steps write nothing on an A1.
"""
import json
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / "helper"))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "build"))
import emu_built as E  # noqa: E402
from unicorn import arm64_const as R  # noqa: E402
import emu_size_table  # noqa: E402

BASE, CP_HI = 0x108000, 0x10000000
DES = ROOT / "modding/designs"
IMAGER, CTRL, OBJ, CTRL_DRVPARAM = 0x13399E0, 0x1500000, 0x1500800, 0x684
IDS, RECS, REC, COUNT, VTABLE = 0xCA6B8C, 0x20DAE9C, 0x15C, 44, 0xCA9388
DESC, UNIT, CLIP = 0x38FC38, 0x38FB98, 0x38DDEC
LM_AT = 0x7F82D15000
AF_AT, AF_LEN = 0x7F5C1E3000, 0x47AB000              # appFw.so's first mapping: 0x47aa784 bytes of r-x segment in whole pages
RESULT = E.RESULT
DEFAULT_DESIGN = E.DESIGN


def ex(rel, build="a1_400"):
    return (ROOT / f"work/extracted/{build}/0700_part_image/dev" / rel).read_bytes()


def design(name):
    return json.loads((DES / f"{name}.json").read_text(encoding="utf8"))


def lib(name, folder="helper_a1", prefix="a1"):
    return (HERE.parent / folder / f"libJit_{prefix}_{name}.so").read_bytes()


class Mem:
    """Coprocessor memory: the image at 0x108000, zeros elsewhere, with what the model camera adds."""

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


class Run(E.Run):
    """emu_fx30_write.py's run: every import is modelled here, against Mem."""

    def __init__(self, libbytes, files, dirs, mem, allowed, lose=None):
        saved, E.DESIGN = E.DESIGN, DEFAULT_DESIGN
        super().__init__(libbytes, 5, files, dirs, cp=b"")
        E.DESIGN = saved
        self.mem, self.allowed, self.lose, self.n_writes = mem, allowed, lose, 0

    def go(self):
        self.uc.reg_write(R.UC_ARM64_REG_SP, E.STACK - 0x1000)
        self.uc.reg_write(R.UC_ARM64_REG_X30, E.RET)
        self.uc.emu_start(self.ctor, E.RET, count=2_000_000_000)
        if not self.bad and self.uc.reg_read(R.UC_ARM64_REG_PC) != E.RET:
            self.bad = "the constructor did not return"
        return self

    def on_import(self, uc, address, size, _):
        x = lambda n: uc.reg_read(getattr(R, "UC_ARM64_REG_X%d" % n))
        name, ret = self.imports.get(address), 0
        if name == "_Z9dmm_allocjPj":
            uc.mem_write(x(1), struct.pack("<I", E.BUF_HANDLE))
            ret = self.buf
        elif name == "_Z8dmm_freej":
            pass
        elif name == "sen_dma_transfer":
            d, src, dst, n = x(0) & 0xFFFFFFFF, x(1), x(2), x(3) & 0xFFFFFFFF
            cp = src if d == 0 else dst
            if d not in (0, 1) or (dst if d == 0 else src) != self.buf or cp & 63 or n & 63 or not 0 < n <= 4096 or cp < BASE or cp + n > CP_HI:
                self.bad = "a transfer that is not whole lines to or from the buffer: dir %d src %#x dst %#x size %d" % (d, src, dst, n)
                uc.emu_stop()
                return
            va = next(v for v, off in self.map_phys.items() if v in self.maps and off <= self.buf < off + self.maps[v]) + self.buf % 4096
            if d == 0:
                uc.mem_write(va, self.mem.read(cp, n))
            else:
                data, now = bytes(uc.mem_read(va, n)), self.mem.read(cp, n)
                for k in range(n):
                    if data[k] != now[k] and data[k] not in self.allowed.get(cp + k, ()):
                        self.bad = "a write that changes %#x to %#x, which is not a listed site's stock or new byte" % (cp + k, data[k])
                        uc.emu_stop()
                        return
                self.n_writes += 1
                if self.lose != self.n_writes:
                    self.mem.write(cp, data)
        else:
            self.bad = "call of an unexpected import %r" % name
            uc.emu_stop()
            return
        uc.reg_write(R.UC_ARM64_REG_X0, ret)
        uc.reg_write(R.UC_ARM64_REG_PC, uc.reg_read(R.UC_ARM64_REG_X30))


def main():
    fail = []
    ok = lambda cond, text: (print(("PASS  " if cond else "FAIL  ") + text), fail.append(text) if not cond else None)
    image = ex("nflasha8/cpapp-b.bin")
    files = E.tree()
    files["/dev/mem"] = b""
    dirs = {"/tmp_wbshd", "/sys/module/liro/parameters", "/proc/driver/pcie"}

    def go(libbytes, mem, allowed, **kw):
        r = Run(libbytes, files, dirs, mem, allowed, **kw).go()
        return r, r.writes.get(RESULT, b"").decode("utf8", "replace")

    def changed_only(mem, before, allowed):
        for a, p in mem.pages.items():
            b = before.get(a)
            if b is None:
                b = image[a - BASE:a - BASE + 4096].ljust(4096, b"\0") if BASE <= a < BASE + len(image) else bytes(4096)
            if any(p[k] != b[k] and (a + k) not in allowed for k in range(4096)):
                return False
        return True

    # ---- L5 / L6 (ogsq_a1_v5), R5 / R6 (ogh2880_a1_v6), T5 / T6 (ogbb_a1_v6, test5): 18 sites and the four stored records, NTSC or PAL
    des = {"L": design("ogsq_a1_v5"), "R": design("ogh2880_a1_v6"), "T": design("ogbb_a1_v6")}

    def recs_of(d):
        return {s: {int(m, 16): (RECS + v["index"] * REC, bytes.fromhex(v[s]["stock"]), bytes.fromhex(v[s]["design"])) for m, v in d["stored_records"].items()}
                for s in ("ntsc", "pal")}
    recs = {k: recs_of(d) for k, d in des.items()}
    for s in ("ntsc", "pal"):                                       # the two designs start from the same stock records
        assert all(recs["L"][s][m][1] == recs[k][s][m][1] for m in recs["L"][s] for k in recs)

    def table_allowed(d):
        al = {}
        for p in d["patches"]:
            a = int(p["addr"], 16)
            for k, (o, n) in enumerate(zip(bytes.fromhex(p["old"]), bytes.fromhex(p["new"]))):
                if o != n:
                    al[a + k] = (o, n)
        return al

    def allowed_for(kind, system):
        al = table_allowed(des[kind])
        for a, st, nw in recs[kind][system].values():
            for k in range(REC):
                if st[k] != nw[k]:
                    al[a + k] = (st[k], nw[k])
        return al

    def camera(system="ntsc", img=image, imager=IMAGER, mixed=None):
        m = Mem(img)
        m.write(imager, struct.pack("<I", CTRL))
        m.write(CTRL + CTRL_DRVPARAM, struct.pack("<I", OBJ))
        m.write(OBJ, struct.pack("<6I", VTABLE, COUNT, IDS, 0, RECS, 0xCA6C3C))
        for i in range(COUNT):
            m.write(RECS + i * REC, bytes([i]) * REC)
        for mode, (a, st, _) in recs["L"][system].items():
            m.write(a, recs["L"][mixed][mode][1] if mixed and mode == 0x8C0 else st)
        return m

    def state(mem, kind, system):
        vals = [(mem.read(a, 1)[0], pr) for a, pr in allowed_for(kind, system).items()]
        return "stock" if all(v == pr[0] for v, pr in vals) else "new" if all(v == pr[1] for v, pr in vals) else "mixed"
    for kind, (sa, sb), title in (("L", ("L5", "L6"), "ogsq_a1_v5"), ("R", ("R5", "R6"), "ogh2880_a1_v6"), ("T", ("T5", "T6"), "ogbb_a1_v6")):
        La, Lb = lib(sa), lib(sb)
        nsites = len(des[kind]["patches"])
        for system in ("ntsc", "pal"):
            al = allowed_for(kind, system)
            mem = camera(system)
            before = mem.snapshot()
            r, t = go(La, mem, al)
            name = "NTSC (60 Hz)" if system == "ntsc" else "PAL (50 Hz)"
            ok(not r.bad and f"DONE: all {nsites + 4} sites hold the target bytes (apply)" in t and f"the stored records are the {name} variant" in t
               and f"sites of {title} (build {des[kind]['build_id']}) and the stored record" in t
               and state(mem, kind, system) == "new" and changed_only(mem, before, al),
               f"{sa} ({title}) on a stock A1 ({system}): {nsites} sites and the four stored records new ({name} variant), nothing else changed ({r.n_writes} line writes)")
            r, t = go(La, mem, al)
            ok(not r.bad and "NOTHING TO DO" in t and r.n_writes == 0, f"{sa} again ({system}): nothing to do, no write")
            r, t = go(Lb, mem, al)
            ok(not r.bad and "(put back)" in t and "DONE" in t and state(mem, kind, system) == "stock" and changed_only(mem, before, {}),
               f"{sb} ({system}): everything stock again, byte for byte")
            r, t = go(Lb, mem, al)
            ok(not r.bad and "NOTHING TO DO" in t and r.n_writes == 0, f"{sb} on a stock camera ({system}): nothing to do, no write")
        al = allowed_for(kind, "ntsc")
        mem = camera("ntsc", mixed="pal")
        before = mem.snapshot()
        r, t = go(La, mem, {**al, **allowed_for(kind, "pal")})
        ok(not r.bad and r.n_writes == 0 and "hold neither timing variant" in t and changed_only(mem, before, {}),
           f"{sa} with one record of the PAL variant among NTSC ones: refused, nothing is written")
        for lose in (1, 6, 9, 17, 20):
            mem = camera()
            before = mem.snapshot()
            r, t = go(La, mem, al, lose=lose)
            ok(not r.bad and "NOT DONE: a step failed; every site this run touched was put back" in t and state(mem, kind, "ntsc") == "stock" and changed_only(mem, before, {}),
               f"{sa} with line write {lose} lost: reported, every site put back")
    al = allowed_for("L", "ntsc")
    L5, L6, R5, R6 = lib("L5"), lib("L6"), lib("R5"), lib("R6")
    # the default and the real-rows step against each other: neither may write over the other's state
    T5, T6 = lib("T5"), lib("T6")
    for a_lib, a_kind, b_lib, b_label in ((L5, "L", R5, "R5"), (R5, "R", L5, "L5"), (R5, "R", L6, "L6"), (L5, "L", R6, "R6"),
                                          # test5's step T5 against every other sensor step, both ways
                                          (T5, "T", L5, "L5"), (L5, "L", T5, "T5"), (T5, "T", R5, "R5"), (R5, "R", T5, "T5"),
                                          (T5, "T", L6, "L6"), (T5, "T", R6, "R6"), (L5, "L", T6, "T6"), (R5, "R", T6, "T6")):
        mem = camera()
        go(a_lib, mem, allowed_for(a_kind, "ntsc"))
        before = mem.snapshot()
        r, t = go(b_lib, mem, {k: v for kind in des for k, v in allowed_for(kind, "ntsc").items()})
        ok(not r.bad and r.n_writes == 0 and changed_only(mem, before, {}),
           f"{b_label} on a camera holding {a_kind}5's state: nothing is written")
    # an older kit's state (the v1 designs of kits up to 0.7 and the later ones up to kit 0.11, still applied in this power-on): no step of this kit writes over it or puts it back
    for old_name in ("ogsq_a1_v1", "ogh2880_a1_v1", "ogbb_a1_v1", "ogbb0_a1_v1", "fhband_a1_v1",
                     "ogsq_a1_v2", "ogh2880_a1_v2", "ogbb_a1_v2", "fhband_a1_v2",
                     "ogsq_a1_v3", "ogh2880_a1_v3", "ogbb_a1_v3", "fhband_a1_v3",
                     "ogsq_a1_v4", "ogh2880_a1_v4", "ogbb_a1_v4", "ogh2880_a1_v5", "ogbb_a1_v5"):
        old_d = design(old_name)
        mem = camera()
        words = "patches" not in old_d                    # the last kit's test 7: matrix words only
        for p in old_d["sites"] if words else old_d["patches"]:
            mem.write(int(p["ram_address" if words else "addr"], 16), bytes.fromhex(p["new"]))
        for m, (a, _, _) in () if words else recs["L"]["ntsc"].items():
            mem.write(a, bytes.fromhex(old_d["stored_records"][hex(m)]["ntsc"]["design"]))
        before = mem.snapshot()
        every = {}
        for kind in des:
            for k, v in allowed_for(kind, "ntsc").items():
                every[k] = every.get(k, ()) + v
        steps = ("L5", "L6", "R5", "R6", "T5", "T6") + (("P16", "P17") if words else ())
        wrote = [s for s in steps for r, t in (go(lib(s), mem, every),) if r.bad or r.n_writes]
        ok(not wrote and changed_only(mem, before, {}), f"{len(steps)} sensor steps of this kit on a camera holding {old_name}'s state (an older kit): nothing is written")
    mem = camera()
    mem.write(int(des["L"]["patches"][4]["addr"], 16) + 6, b"\x55")
    r, t = go(L5, mem, al)
    ok(not r.bad and r.n_writes == 0 and "holds neither the stock nor the new bytes; nothing is written" in t, "L5 with a table site holding other bytes: nothing is written")
    mem = camera()
    mcell = next(int(p["addr"], 16) for p in des["L"]["patches"] if p["note"].startswith("register matrix row 9"))
    mem.write(mcell, b"\x1d")
    r, t = go(L5, mem, al)
    ok(not r.bad and r.n_writes == 0 and "holds neither the stock nor the new bytes; nothing is written" in t, "L5 with the autofocus half-height cell foreign (29): nothing is written")
    mem = camera()
    pcell = next(int(p["addr"], 16) for p in des["L"]["patches"] if p["note"].startswith("register matrix row 13 "))
    mem.write(pcell, b"\x02")
    r, t = go(L5, mem, al)
    ok(not r.bad and r.n_writes == 0 and "holds neither the stock nor the new bytes; nothing is written" in t, "L5 with the picture window's on/off cell foreign (2): nothing is written")
    mem = camera()
    a8c0 = recs["L"]["ntsc"][0x8C0][0]
    mem.write(a8c0 + 0x62, b"\x00\x10")
    r, t = go(L5, mem, al)
    ok(not r.bad and r.n_writes == 0 and "hold neither timing variant" in t, "L5 with the 0x8c0 record's window height foreign: nothing is written")
    mem = camera()
    mem.write(OBJ + 0x10, bytes(4))
    r, t = go(L5, mem, al)
    ok(not r.bad and r.n_writes == 0 and "a stored record was not found" in t, "L5 with a null records pointer: nothing is written")
    mem = camera()
    mem.write(IDS + 4 * 5, struct.pack("<I", 0x1234))      # 0x28c0 missing from the id table
    r, t = go(L5, mem, al)
    ok(not r.bad and r.n_writes == 0 and "a stored record was not found" in t, "L5 when mode 0x28c0 is not in the id table: nothing is written")
    mem = camera(imager=0x13BD0D8)                         # the pointer where the FX30 has it, not where the A1 has it
    mem.write(IMAGER, bytes(4))
    r, t = go(L5, mem, al)
    ok(not r.bad and r.n_writes == 0 and "a stored record was not found" in t, "L5 with the A1's sensor object empty (the chain at the FX30's address): nothing is written")
    mem = camera()
    mem.write(CTRL + CTRL_DRVPARAM, bytes(4))
    r, t = go(L5, mem, al)
    ok(not r.bad and r.n_writes == 0 and "a stored record was not found" in t, "L5 with a null drive-parameter pointer at control +0x684: nothing is written")
    # the other kits' sensor steps on an A1: they must write nothing (an A1 owner might run another kit)
    foreign = [("FX30 kit L5 (ogsq_fx30_v1)", HERE.parent / "helper_fx30/libJit_fx30_L5.so", 0x13BD0D8),
               ("FX3 kit L5 (ogsq_fx3_v1)", HERE.parent / "helper_fx3/libJit_fx3_L5.so", 0x127AB68),
               ("FX2 kit L5 (ogsq_fx2_v1)", HERE.parent / "helper_fx2/libJit_fx2_L5.so", 0x1750860),
               ("A7C II kit level 5 (ogsq_c2_v1)", HERE.parent / "helper_c2/libJit_c2_level5_ogsq_c2_v1.so", 0x18AEB8C),
               ("A7 IV level 5 (ogsq_v3)", HERE.parent / "helper/libJit_level5_ogsq_v3.so", 0x12B9CE0)]
    for label, path, their_imager in foreign:
        if not path.is_file():
            print("NOTE  %s not built: skipped" % label)
            continue
        mem = camera(imager=their_imager)                  # even with its pointer chain made to reach the A1's real parameter object
        for off in (0x684, 0x690, 0x698, 0x6AC, 0x6CC):
            mem.write(CTRL + off, struct.pack("<I", OBJ))
        before = mem.snapshot()
        r, t = go(path.read_bytes(), mem, {})
        ok(not r.bad and r.n_writes == 0 and changed_only(mem, before, {}), f"{label} on an A1, its chain led to the A1's records: nothing is written")

    # test7's step against the sensor steps' states: neither writes over the other
    dp = design("fhband_a1_v4")
    p_new = [(int(s["ram_address"], 16), bytes.fromhex(s["new"])) for s in dp["sites"]]
    for a_kind in des:
        mem = camera()
        go(lib(a_kind + "5"), mem, allowed_for(a_kind, "ntsc"))
        before = mem.snapshot()
        for s in ("P16", "P17"):
            r, t = go(lib(s), mem, {})
            ok(not r.bad and r.n_writes == 0 and changed_only(mem, before, {}), f"{s} on a camera holding {a_kind}5's state: nothing is written")
    for s in ("L5", "L6", "R5", "R6", "T5", "T6"):
        mem = camera()
        for a, b in p_new:
            mem.write(a, b)
        before = mem.snapshot()
        r, t = go(lib(s), mem, allowed_for(s[0], "ntsc"))
        ok(not r.bad and r.n_writes == 0 and changed_only(mem, before, {}), f"{s} on a camera holding test7's state (P16): nothing is written")

    # ---- L16 / L17 (output size), S16 / S17 and W16 / W17 (screen words), P16 / P17 (test7: the picture window)
    t_, srows, _ = emu_size_table.table("a1_400")

    def words_mem():
        m = Mem(image)
        for k, (w, h, mid) in enumerate(srows):
            m.write(t_ + 8 * k, struct.pack("<2HI", w, h, mid))
        return m
    for name, s_apply, s_back in (("outsz2560_a1_v1", "L16", "L17"), ("lcdratio32_a1_v1", "S16", "S17"), ("lcdfill_a1_v1", "W16", "W17"),
                                  ("fhband_a1_v4", "P16", "P17")):
        dw = design(name)
        w_allowed = {}
        for s in dw["sites"]:
            a = int(s["ram_address"], 16)
            for k, (o, n) in enumerate(zip(bytes.fromhex(s["old"]), bytes.fromhex(s["new"]))):
                w_allowed[a + k] = (o, n)
        La, Lb = lib(s_apply), lib(s_back)

        def wstate(mem):
            vals = [(mem.read(a, 1)[0], pr) for a, pr in w_allowed.items()]
            return "stock" if all(v == pr[0] for v, pr in vals) else "new" if all(v == pr[1] for v, pr in vals) else "mixed"
        mem = words_mem()
        before = mem.snapshot()
        r, t = go(La, mem, w_allowed)
        shown = f"the words of {name}" + (f" (build {dw['build_id']})" if "build_id" in dw else "")
        ok(not r.bad and "DONE" in t and shown in t and wstate(mem) == "new" and changed_only(mem, before, w_allowed),
           f"{s_apply} ({name}) on the model: {len(dw['sites'])} word(s) new, nothing else changed ({r.n_writes} line writes)")
        r, t = go(La, mem, w_allowed)
        ok(not r.bad and "NOTHING TO DO" in t and r.n_writes == 0, f"{s_apply} again: nothing to do")
        r, t = go(Lb, mem, w_allowed)
        ok(not r.bad and "DONE" in t and wstate(mem) == "stock" and changed_only(mem, before, {}), f"{s_back}: stock again, byte for byte")
        bad_guard = None
        for g in dw["guards"]:
            mem = words_mem()
            ga = int(g["ram_address"], 16)
            mem.write(ga, bytes([mem.read(ga, 1)[0] ^ 1]))
            r, t = go(La, mem, w_allowed)
            if r.bad or r.n_writes:
                bad_guard = ga
                break
        ok(bad_guard is None, f"{s_apply} with any one of its {len(dw['guards'])} guards wrong: nothing is written")
        mem = words_mem()
        a0 = int(dw["sites"][0]["ram_address"], 16)
        mem.write(a0, b"\x5a\x5a\x5a\x5a")
        r, t = go(La, mem, w_allowed)
        ok(not r.bad and r.n_writes == 0, f"{s_apply} with its first word holding other bytes: nothing is written")
        mem = words_mem()
        r, t = go(La, mem, w_allowed, lose=1)
        ok(not r.bad and "NOT DONE" in t and wstate(mem) == "stock", f"{s_apply} with the first line write lost: everything put back")
    for label, path in (("FX30 kit S16 (lcd32dsq_fx30_v1)", HERE.parent / "helper_fx30/libJit_fx30_S16.so"),
                        ("FX30 kit L16 (outsz2560_fx30_v1)", HERE.parent / "helper_fx30/libJit_fx30_L16.so"),
                        ("FX2 kit S16 (lcd32dsq_fx2_v1)", HERE.parent / "helper_fx2/libJit_fx2_S16.so"),
                        ("FX2 kit L16 (outsz2560_fx2_v1)", HERE.parent / "helper_fx2/libJit_fx2_L16.so"),
                        ("FX2 kit F16 (fehold_fx2_v1)", HERE.parent / "helper_fx2/libJit_fx2_F16.so"),
                        ("A7 IV level 16 (outsz2560_v1)", HERE.parent / "helper/libJit_level16_outsz2560_v1.so"),
                        ("A7 IV level 16 (lcdfill_v2)", HERE.parent / "helper/libJit_level16_lcdfill_v2.so")):
        if path.is_file():
            mem = words_mem()
            before = mem.snapshot()
            r, t = go(path.read_bytes(), mem, {})
            ok(not r.bad and r.n_writes == 0 and changed_only(mem, before, {}), f"{label} on an A1: nothing is written")

    # ---- L19 / L20 / N19: encoder side; I19 / I20: XAVC S-I 4K
    av, lm = ex("nflasha3/av-cam.bin"), ex("nflasha15/lib/libmpr.so")
    av = bytes([0x5A]) * 0x1000 + av[0x1000:]
    phoff, phentsize, phnum = struct.unpack_from("<Q", lm, 0x20)[0], *struct.unpack_from("<HH", lm, 0x36)
    span = next(struct.unpack_from("<IIQQQQQQ", lm, phoff + k * phentsize) for k in range(phnum) if struct.unpack_from("<I", lm, phoff + k * phentsize)[0] == 1)[5]
    lspan = (span + 0xFFF) & ~0xFFF
    lm0 = lm[:span].ljust(lspan, b"\0")
    mfiles = dict(files)
    mfiles["/proc/self/mem"] = b""
    mfiles["/proc/self/maps"] = (b"00400000-00409000 r-xp 00000000 fc:8f 81970                              /usr/bin/im.elf\n"
                                 + b"%x-%x r-xp 00000000 fc:8f 55354                          /usr/lib/libmpr.so\n" % (LM_AT, LM_AT + lspan)
                                 + b"%x-%x ---p %08x fc:8f 55354                          /usr/lib/libmpr.so\n" % (LM_AT + lspan, LM_AT + lspan + 0x10000, lspan)
                                 + b"7f8b936000-7f8b991000 r-xp 00000000 fc:8f 55344                          /usr/lib/libsencore.so\n")
    sts = {}
    V3, SJ, R60 = "ogfile2560_hs_s_a1_v3", "ogfilesi2560_a1_v2", "ogfile2560r60_a1_v1"
    for dn in ("ogfile2560_hs_s_a1_v2", "ogfile2560_hs_s_a1_v1", "ogfilesi2560_a1_v1", V3, SJ, R60):
        fl = design(dn)
        sts[dn] = {"av-cam.bin": [], "libmpr.so": []}
        for p in fl["patches"]:
            sts[dn][p["binary"]].append((int(p["file_off"], 16), bytes.fromhex(p["old"]), bytes.fromhex(p["new"])))

    def applied(blob, dn, which):
        b = bytearray(blob)
        for o, old, new in sts[dn][which]:
            b[o:o + len(new)] = new
        return bytes(b)

    def mp(step, av_mem, lm_mem, libpath=None, **wrong):
        r = E.Run(libpath.read_bytes() if libpath else lib(step), int(step[1:]), mfiles, dirs, {E.AVCAM_PHYS: av_mem}, own={LM_AT: lm_mem})
        r.kview_fail = False
        r.stale = {E.AVCAM_PHYS + o for o in wrong.get("stale", ())}
        r.pwrite_lost = {LM_AT + o for o in wrong.get("pwrite_lost", ())}
        r.go()
        return r, r.writes.get(RESULT, b"").decode("utf8", "replace"), bytes(r.phys[E.AVCAM_PHYS]), bytes(r.uc.mem_read(LM_AT, lspan))
    V2, V1, SI = "ogfile2560_hs_s_a1_v2", "ogfile2560_hs_s_a1_v1", "ogfilesi2560_a1_v1"
    av2, lm2 = applied(av, V2, "av-cam.bin"), applied(lm0, V2, "libmpr.so")
    av1, lm1 = applied(av, V1, "av-cam.bin"), applied(lm0, V1, "libmpr.so")
    ok(av1 == av2 and lm1 != lm2, "the two encoder designs differ only in libmpr.so (the two MP4 header heights)")
    r, t, a, m = mp("L19", av, lm0)
    ok(not r.bad and a == av2 and m == lm2 and "DONE" in t, f"L19 ({V2}): {len(sts[V2]['av-cam.bin'])} + {len(sts[V2]['libmpr.so'])} sites new, every other byte unchanged")
    r, t, a, m = mp("L19", av2, lm2)
    ok(not r.bad and a == av2 and m == lm2 and not r.pwrites and not r.map_writes, "L19 again: no write")
    r, t, a, m = mp("L20", av2, lm2)
    ok(not r.bad and a == av and m == lm0 and "DONE" in t, "L20: both stock again, byte for byte")
    r, t, a, m = mp("N19", av, lm0)
    ok(not r.bad and a == av1 and m == lm1 and "DONE" in t, f"N19 ({V1}, --no-meta): its {len(sts[V1]['av-cam.bin'])} + {len(sts[V1]['libmpr.so'])} sites new, the heights stock")
    r, t, a, m = mp("L20", av1, lm1)
    ok(not r.bad and a == av and m == lm0 and "DONE" in t, "L20 on a camera holding N19's state: both stock again, byte for byte")
    r, t, a, m = mp("L19", av1, lm1)
    ok(not r.bad and a == av2 and m == lm2 and "DONE" in t and len(r.pwrites) == 2 and not r.map_writes, "L19 on a camera holding N19's state: only the two heights written")
    bad_av = bytearray(av)
    bad_av[design(V2)["descriptors"][0]["descriptor"] * 0x90 + DESC + 0x28] ^= 1
    r, t, a, m = mp("L19", bytes(bad_av), lm0)
    ok(not r.bad and a == bytes(bad_av) and m == lm0 and not r.pwrites and not r.map_writes, "L19 with a guard of av-cam.bin wrong (a descriptor's profile key): nothing is written")
    for g in [int(x["file_off"], 16) for x in design(V2)["libmpr_code_guards"][0]["guards"]]:
        bad_lm = bytearray(lm0)
        bad_lm[g] ^= 1
        r, t, a, m = mp("L19", av, bytes(bad_lm))
        if r.bad or a != av or m != bytes(bad_lm) or r.pwrites or r.map_writes:
            ok(False, "L19 with the code guard at %#x wrong: nothing is written" % g)
            break
    else:
        ok(True, "L19 with any one of the instructions around the first MP4 height wrong: nothing is written")
    r, t, a, m = mp("L19", av, lm0, pwrite_lost=[sts[V2]["libmpr.so"][0][0]])
    ok(not r.bad and a == av and m == lm0 and "NOT DONE" in t, "L19 with a libmpr.so write lost: everything put back")
    r, t, a, m = mp("L19", av, lm0, stale=[sts[V2]["av-cam.bin"][3][0]])
    ok(not r.bad and a == av and m == lm0 and "NOT DONE" in t, "L19 with the kernel's view not following a write: everything put back")
    si = sts[SI]

    def with_si(blob, which):
        b = bytearray(blob)
        for o, old, new in si[which]:
            b[o:o + len(new)] = new
        return bytes(b)
    ok(not ({o for o, _, _ in si["av-cam.bin"]} & {o for o, _, _ in sts[V2]["av-cam.bin"]}) and not ({o for o, _, _ in si["libmpr.so"]} & {o for o, _, _ in sts[V2]["libmpr.so"]}),
       "the S-I step's 16 + 1 sites are none of L19's")
    av3, lm3 = with_si(av2, "av-cam.bin"), with_si(lm2, "libmpr.so")
    r, t, a, m = mp("I19", av2, lm2)
    ok(not r.bad and a == av3 and m == lm3 and "DONE" in t, "I19 after L19 (the apply's order): the 16 + 1 S-I sites new, L19's and every other byte as they were")
    r, t, a, m = mp("I19", av3, lm3)
    ok(not r.bad and a == av3 and m == lm3 and not r.pwrites and not r.map_writes and "NOTHING TO DO" in t, "I19 again: nothing to do, no write")
    r, t, a, m = mp("L19", av3, lm3)
    ok(not r.bad and a == av3 and m == lm3 and not r.pwrites and not r.map_writes, "L19 on a camera holding L19 and I19 (an apply run again): no write")
    r, t, a, m = mp("I20", av3, lm3)
    ok(not r.bad and a == av2 and m == lm2 and "DONE" in t, "I20 (the put back's I step): the camera holds exactly L19's state again")
    r, t, a, m = mp("L20", av3, lm3)
    ok(not r.bad and a == with_si(av, "av-cam.bin") and m == with_si(lm0, "libmpr.so") and "DONE" in t,
       "L20 on a camera holding both: puts back L19's sites only, the S-I sites stay (I20 is their put back)")
    r, t, a, m = mp("I19", av, lm0)
    ok(not r.bad and a == with_si(av, "av-cam.bin") and m == with_si(lm0, "libmpr.so") and "DONE" in t, "I19 on a stock camera (without L19): its own sites only")
    r, t, a, m = mp("I19", av1, lm1)
    ok(not r.bad and a == with_si(av1, "av-cam.bin") and m == with_si(lm1, "libmpr.so") and "DONE" in t, "I19 after N19 (--no-meta)")
    r, t, a, m = mp("I19", av2, lm2, pwrite_lost=[si["libmpr.so"][0][0]])
    ok(not r.bad and a == av2 and m == lm2 and "NOT DONE: a step failed; every site this run touched was put back" in t, "I19 with its libmpr.so write lost: everything it wrote put back")
    r, t, a, m = mp("I19", av2, lm2, stale=[si["av-cam.bin"][5][0]])
    ok(not r.bad and a == av2 and m == lm2 and "NOT DONE" in t, "I19 with the kernel's view not following a write: everything it wrote put back")
    fsg = [(int(x["descriptor"]) * 0x90 + DESC + 0x28) for x in design(SI)["descriptors"]]
    for g in fsg + [UNIT + 0x20, CLIP + 0x50]:
        bad_av = bytearray(av2)
        bad_av[g] ^= 1
        r, t, a, m = mp("I19", bytes(bad_av), lm2)
        if r.bad or a != bytes(bad_av) or m != lm2 or r.pwrites or r.map_writes:
            ok(False, "I19 with the guard at %#x wrong: nothing is written" % g)
            break
    else:
        ok(True, "I19 with any one of its 6 av-cam.bin guards wrong (the 4 profile keys, the 4K unit row, clip row 5): nothing is written")
    bad_lm = bytearray(lm2)
    bad_lm[si["libmpr.so"][0][0] - 4] ^= 1
    r, t, a, m = mp("I19", av2, bytes(bad_lm))
    ok(not r.bad and a == av2 and m == bytes(bad_lm) and not r.pwrites and not r.map_writes, "I19 with comb row 9's width not 3840: nothing is written")
    # ---- M19 / M20: the encoder side with 29.97p as well (--rate30), in L19's place; J19 / J20: the S-I step with 29.97p as well, in I19's
    count = lambda dn: "%d + %d" % (len(sts[dn]["av-cam.bin"]), len(sts[dn]["libmpr.so"]))

    def on(*dns):
        a, m = av, lm0
        for dn in dns:
            a, m = applied(a, dn, "av-cam.bin"), applied(m, dn, "libmpr.so")
        return a, m
    same = lambda r, a, m, a0, m0: not r.bad and a == a0 and m == m0
    none = lambda r: not r.pwrites and not r.map_writes
    (avm, lmm), (avj, lmj), more = on(V3), on(V3, SJ), len(sts[V3]["av-cam.bin"]) - len(sts[V2]["av-cam.bin"])
    ok(lmm == lm2 and avm != av2 and more == 48, "the 29.97p design v3 differs from v2 only in av-cam.bin (%d more sites)" % more)
    ok(not ({o for o, _, _ in sts[SJ]["av-cam.bin"]} & {o for o, _, _ in sts[V3]["av-cam.bin"]}) and not ({o for o, _, _ in sts[SJ]["libmpr.so"]} & {o for o, _, _ in sts[V3]["libmpr.so"]}),
       "the S-I step's sites with 29.97p (%s) are none of M19's (%s)" % (count(SJ), count(V3)))
    r, t, a, m = mp("M19", av, lm0)
    ok(same(r, a, m, avm, lmm) and "DONE" in t and V3 + " (build %s)" % design(V3)["build_id"] in t, f"M19 ({V3}, --rate30): {count(V3)} sites new, every other byte unchanged; it prints the design's build id")
    r, t, a, m = mp("M19", avm, lmm)
    ok(same(r, a, m, avm, lmm) and none(r) and "NOTHING TO DO" in t, "M19 again: nothing to do, no write")
    r, t, a, m = mp("M20", avm, lmm)
    ok(same(r, a, m, av, lm0) and "DONE" in t and V3 + " (build %s)" % design(V3)["build_id"] in t, "M20: both stock again, byte for byte; it prints the design's build id")
    r, t, a, m = mp("M20", av, lm0)
    ok(same(r, a, m, av, lm0) and none(r) and "NOTHING TO DO" in t, "M20 on a stock camera: nothing to do, no write")
    r, t, a, m = mp("M19", av2, lm2)
    ok(same(r, a, m, avm, lmm) and "DONE" in t and not r.pwrites, "M19 on a camera holding L19's state: only the 29.97p sites of av-cam.bin written (v2's sites are v3's)")
    r, t, a, m = mp("L19", avm, lmm)
    ok(same(r, a, m, avm, lmm) and none(r) and "NOTHING TO DO" in t, "L19 on a camera holding M19's state: nothing to do, no write")
    for label, (a0, m0) in (("L19's", (av2, lm2)), ("N19's", (av1, lm1))):
        r, t, a, m = mp("M20", a0, m0)
        ok(same(r, a, m, av, lm0) and "DONE" in t, f"M20 on a camera holding {label} state: both stock again, byte for byte (M20 is the put back of every encoder version)")
    r, t, a, m = mp("L20", avm, lmm)
    left = sum(1 for o, _, new in sts[V3]["av-cam.bin"] if a[o:o + len(new)] == new)
    ok(not r.bad and m == lm0 and left == more and "DONE" in t, f"L20 on a camera holding M19's state: it puts back L19's sites only, {left} 29.97p sites stay (so the kit's put back is M20)")
    r, t, a, m = mp("J19", avm, lmm)
    ok(same(r, a, m, avj, lmj) and "DONE" in t and SJ + " (build %s)" % design(SJ)["build_id"] in t, f"J19 after M19 (--rate30): the {count(SJ)} S-I sites new, M19's and every other byte as they were; it prints its build id")
    r, t, a, m = mp("J19", avj, lmj)
    ok(same(r, a, m, avj, lmj) and none(r) and "NOTHING TO DO" in t, "J19 again: nothing to do, no write")
    r, t, a, m = mp("J20", avj, lmj)
    ok(same(r, a, m, avm, lmm) and "DONE" in t and SJ + " (build %s)" % design(SJ)["build_id"] in t, "J20: the camera holds exactly M19's state again; it prints its build id")
    r, t, a, m = mp("J19", av3, lm3)
    ok(not r.bad and (a, m) == on(V2, SJ) and "DONE" in t and not r.pwrites, "J19 on a camera holding L19 and I19: only the 29.97p S-I sites written (I19's sites are J19's)")
    r, t, a, m = mp("J20", av3, lm3)
    ok(same(r, a, m, av2, lm2) and "DONE" in t, "J20 on a camera holding L19 and I19: the S-I sites stock again (J20 is the put back of either S-I version)")
    r, t, a, m = mp("M20", av3, lm3)
    ok(not r.bad and (a, m) == on(SI) and "DONE" in t, "M20 on a camera holding L19 and I19: the HS/S sites stock, the S-I sites stay (J20 is theirs)")
    r, t, a, m = mp("J20", av2, lm2)
    ok(same(r, a, m, av2, lm2) and none(r) and "NOTHING TO DO" in t, "J20 without an S-I step applied: nothing to do, no write")
    for label, state in (("L19 + I19", on(V2, SI)), ("N19 + I19", on(V1, SI)), ("M19 + J19", on(V3, SJ)), ("M19 + I19", on(V3, SI)), ("L19 + J19", on(V2, SJ)), ("L19", on(V2)), ("N19", on(V1)), ("M19", on(V3))):
        r, t, a, m = mp("J20", *state)                     # the put back's order, from every state that an apply of the kit can leave
        r2, t2, a, m = mp("M20", a, m)
        ok(not r.bad and same(r2, a, m, av, lm0), f"J20 then M20 on a camera holding {label}: av-cam.bin and libmpr.so stock again, byte for byte")
    for step, dn, (a0, m0) in (("M19", V3, (av, lm0)), ("J19", SJ, (avm, lmm))):
        r, t, a, m = mp(step, a0, m0, pwrite_lost=[sts[dn]["libmpr.so"][0][0]])
        ok(same(r, a, m, a0, m0) and "NOT DONE" in t, f"{step} with a libmpr.so write lost: everything it wrote put back")
        r, t, a, m = mp(step, a0, m0, stale=[sts[dn]["av-cam.bin"][5][0]])
        ok(same(r, a, m, a0, m0) and "NOT DONE" in t, f"{step} with the kernel's view not following a write: everything it wrote put back")
        keys = [int(x["descriptor"]) * 0x90 + DESC + 0x28 for x in design(dn)["descriptors"]]
        for g in keys + [UNIT + 0x20, CLIP + 0x50]:
            bad_av = bytearray(a0)
            bad_av[g] ^= 1
            r, t, a, m = mp(step, bytes(bad_av), m0)
            if not (same(r, a, m, bytes(bad_av), m0) and none(r)):
                ok(False, "%s with the guard at %#x wrong: nothing is written" % (step, g))
                break
        else:
            ok(True, f"{step} with any one of its {len(keys) + 2} av-cam.bin guards wrong (the {len(keys)} profile keys, the 4K unit row, clip row 5): nothing is written")
    for g in [int(x["file_off"], 16) for x in design(V3)["libmpr_code_guards"][0]["guards"]]:
        bad_lm = bytearray(lm0)
        bad_lm[g] ^= 1
        r, t, a, m = mp("M19", av, bytes(bad_lm))
        if not (same(r, a, m, av, bytes(bad_lm)) and none(r)):
            ok(False, "M19 with the code guard at %#x wrong: nothing is written" % g)
            break
    else:
        ok(True, "M19 with any one of the instructions around the first MP4 height wrong: nothing is written")
    bad_lm = bytearray(lmm)
    bad_lm[sts[SJ]["libmpr.so"][0][0] - 4] ^= 1
    r, t, a, m = mp("J19", avm, bytes(bad_lm))
    ok(same(r, a, m, avm, bytes(bad_lm)) and none(r), "J19 with comb row 9's width not 3840: nothing is written")
    # ---- H19 / H20: the encoder's entries of 59.94p and 50p (--rate60), one more step after M19 and J19
    place = lambda dn: {o + k for o, old, _ in sts[dn]["av-cam.bin"] for k in range(len(old))}
    (avh, lmh), n_h = on(V3, SJ, R60), len(sts[R60]["av-cam.bin"])
    ok(not sts[R60]["libmpr.so"] and lmh == lmj and n_h == 148 and not place(R60) & set().union(*(place(dn) for dn in (V2, V1, V3, SI, SJ))),
       "the 59.94p step's %d places are all in av-cam.bin, and none of them is a place of L19, N19, M19, I19 or J19" % n_h)
    r, t, a, m = mp("H19", avj, lmj)
    ok(same(r, a, m, avh, lmj) and "DONE" in t and not r.pwrites and R60 + " (build %s)" % design(R60)["build_id"] in t,
       f"H19 after M19 and J19 (--rate60): its {n_h} places new, every other byte of av-cam.bin and all of libmpr.so as they were; it prints its build id")
    r, t, a, m = mp("H19", avh, lmj)
    ok(same(r, a, m, avh, lmj) and none(r) and "NOTHING TO DO" in t, "H19 again: nothing to do, no write")
    r, t, a, m = mp("H20", avh, lmj)
    ok(same(r, a, m, avj, lmj) and "DONE" in t and R60 + " (build %s)" % design(R60)["build_id"] in t, "H20: the camera holds exactly M19's and J19's state again; it prints its build id")
    for label, (a0, m0) in (("a stock camera", (av, lm0)), ("L19 and I19 applied", (av3, lm3)), ("M19 and J19 applied", (avj, lmj))):
        r, t, a, m = mp("H20", a0, m0)
        ok(same(r, a, m, a0, m0) and none(r) and "NOTHING TO DO" in t, f"H20 with {label}, without H19: nothing to do, no write (the put back runs it every time)")
    for step, dn in (("M19", V3), ("J19", SJ)):
        r, t, a, m = mp(step, avh, lmj)
        ok(same(r, a, m, avh, lmj) and none(r) and "NOTHING TO DO" in t, f"{step} on a camera holding M19, J19 and H19 (an apply run again): nothing to do, no write")
    for label, state in (("M19 + J19 + H19", (V3, SJ, R60)), ("L19 + I19 + H19", (V2, SI, R60)), ("H19 alone", (R60,))):
        a, m, bad = *on(*state), False                     # the put back's order: H20, J20, M20
        for step in ("H20", "J20", "M20"):
            r, t, a, m = mp(step, a, m)
            bad |= bool(r.bad) or not ("DONE" in t or "NOTHING TO DO" in t)
        ok(not bad and a == av and m == lm0, f"H20, J20, then M20 on a camera holding {label}: av-cam.bin and libmpr.so stock again, byte for byte")
    a, m = avh, lmj                                        # the put back of a kit without the step
    for step in ("J20", "M20"):
        r, t, a, m = mp(step, a, m)
    ok(not r.bad and m == lm0 and a == on(R60)[0], "J20 and M20 without H20: H19's places stay as they are (so the put back starts with H20)")
    for at in (0, n_h // 2, n_h - 1):
        r, t, a, m = mp("H19", avj, lmj, stale=[sts[R60]["av-cam.bin"][at][0]])
        ok(same(r, a, m, avj, lmj) and "NOT DONE" in t, "H19 with the kernel's view not following write %d of %d: everything it wrote put back" % (at + 1, n_h))
    keys = [int(x["descriptor"]) * 0x90 + DESC + 0x28 for x in design(R60)["descriptors"]]
    for g in keys + [UNIT + 0x20, CLIP + 0x50]:
        bad_av = bytearray(avj)
        bad_av[g] ^= 1
        r, t, a, m = mp("H19", bytes(bad_av), lmj)
        if not (same(r, a, m, bytes(bad_av), lmj) and none(r)):
            ok(False, "H19 with the guard at %#x wrong: nothing is written" % g)
            break
    else:
        ok(True, f"H19 with any one of its {len(keys) + 2} av-cam.bin guards wrong (the {len(keys)} profile keys, the 4K unit row, clip row 5): nothing is written")
    bad_av = bytearray(avj)
    bad_av[sts[R60]["av-cam.bin"][n_h // 3][0]] ^= 0x55
    r, t, a, m = mp("H19", bytes(bad_av), lmj)
    ok(same(r, a, m, bytes(bad_av), lmj) and none(r) and "holds neither set of bytes" in t, "H19 with one of its places holding foreign bytes: nothing is written")
    bad_lm = bytearray(lmj)
    bad_lm[3] ^= 1
    r, t, a, m = mp("H19", avj, bytes(bad_lm))
    ok(same(r, a, m, avj, bytes(bad_lm)) and none(r), "H19 with libmpr.so's first bytes not the file's: nothing is written")
    for label, path in (("FX30 kit L19 (ogfile2560_hs_s_fx30_v2)", HERE.parent / "helper_fx30/libJit_fx30_L19.so"),
                        ("FX3 kit L19 (ogfile2560_hs_s_fx3_v2)", HERE.parent / "helper_fx3/libJit_fx3_L19.so"),
                        ("FX3 kit I19 (ogfilesi2560_fx3_v1)", HERE.parent / "helper_fx3/libJit_fx3_I19.so"),
                        ("FX2 kit L19 (ogfile2560_hs_s_fx2_v2)", HERE.parent / "helper_fx2/libJit_fx2_L19.so"),
                        ("A7 IV level 19 (ogfile2560_hs_s_v2)", HERE.parent / "helper/libJit_level19_ogfile2560_hs_s_v2.so"),
                        ("A7 IV level 19 (ogfilesi2560_v1)", HERE.parent / "helper/libJit_level19_ogfilesi2560_v1.so")):
        if path.is_file():
            r, t, a, m = mp("L19", av, lm0, libpath=path)
            ok(not r.bad and a == av and m == lm0 and not r.pwrites and not r.map_writes, f"{label} on an A1: nothing is written")

    # ---- C19 / C20: the C3 routine in appFw.so (the cave, then the branch into it)
    lc = design("lcdcycle_a1_v1")
    af_file = ex("nflasha15/lib/appFw.so")
    af0 = af_file[:AF_LEN]
    lc_sites = [(int(q["file_off"], 16), bytes.fromhex(q["old"]), bytes.fromhex(q["new"]), q["kind"]) for q in lc["patches"]]
    hook_off = next(o for o, _, _, kind in lc_sites if kind == "hook")
    afb = bytearray(af0)
    for o, old_b, new_b, _ in lc_sites:
        assert af0[o:o + len(old_b)] == old_b
        afb[o:o + len(new_b)] = new_b
    af1 = bytes(afb)
    afiles = dict(mfiles)
    afiles["/proc/self/maps"] = (b"00400000-00409000 r-xp 00000000 fc:8f 81970                              /usr/bin/im.elf\n"
                                 + b"%x-%x r-xp 00000000 fc:8f 55369                          /usr/lib/appFw.so\n" % (AF_AT, AF_AT + AF_LEN)
                                 + b"%x-%x ---p %08x fc:8f 55369                          /usr/lib/appFw.so\n" % (AF_AT + AF_LEN, AF_AT + AF_LEN + 0x10000, AF_LEN)
                                 + b"%x-%x r--p 047ab000 fc:8f 55369                          /usr/lib/appFw.so\n" % (AF_AT + AF_LEN + 0x10000, AF_AT + AF_LEN + 0x900000)
                                 + b"7f67c3f000-7f67f2a000 r-xp 00000000 fc:8f 55354                          /usr/lib/libmpr.so\n"
                                 + b"7f8b936000-7f8b991000 r-xp 00000000 fc:8f 55344                          /usr/lib/libsencore.so\n")

    def cyc(n, av_mem, af_mem, libpath=None, **wrong):
        r = E.Run(libpath.read_bytes() if libpath else lib(n), int(n[1:]), afiles, dirs, {E.AVCAM_PHYS: av_mem}, own={AF_AT: af_mem})
        r.pwrite_lost = {AF_AT + o for o in wrong.get("pwrite_lost", ())}
        r.go()
        return r, r.writes.get(RESULT, b"").decode("utf8", "replace"), bytes(r.phys[E.AVCAM_PHYS]), bytes(r.uc.mem_read(AF_AT, AF_LEN))

    for label, av_now in (("the open-gate state applied", av3), ("a stock camera", av)):
        r, t, a, m = cyc("C19", av_now, af0)
        order = [o - AF_AT for o, _ in r.pwrites]
        ok(not r.bad and m == af1 and a == av_now and "DONE" in t and not r.map_writes,
           "C19 with %s: the routine and the hook are in appFw.so's mapping, every other byte of it and all of av-cam.bin unchanged (%d writes)" % (label, len(order)))
        ok(len(order) == len(lc_sites) and order[-1] == hook_off and hook_off not in order[:-1], "C19: the branch into the cave is the last write, after every cave byte")
    r, t, a, m = cyc("C19", av3, af1)
    ok(not r.bad and m == af1 and not r.pwrites and not r.map_writes, "C19 again: no write")
    r, t, a, m = cyc("C20", av3, af1)
    order = [o - AF_AT for o, _ in r.pwrites]
    ok(not r.bad and m == af0 and a == av3 and "DONE" in t, "C20: appFw.so's mapping is the file again, byte for byte")
    ok(order and order[0] == hook_off, "C20: the hooked instruction is put back first, before any cave byte")
    r, t, a, m = cyc("C20", av3, af0)
    ok(not r.bad and m == af0 and not r.pwrites and "NOTHING TO DO" in t, "C20 on a stock appFw.so: nothing to do, no write")
    for q in sorted(int(v, 16) for v in lc["calls"].values()) + [hook_off + 8, hook_off - 8, 0]:
        bad_af = bytearray(af0)
        bad_af[q] ^= 1
        r, t, a, m = cyc("C19", av3, bytes(bad_af))
        if r.bad or m != bytes(bad_af) or r.pwrites:
            ok(False, "C19 with the guard at %#x wrong: nothing is written" % q)
            break
    else:
        ok(True, "C19 with a guard wrong (each called function's first bytes, the instructions around the hook, the file's head): nothing is written")
    bad_af = bytearray(af0)
    bad_af[lc_sites[40][0] + 3] ^= 0x40                   # a cave byte that is not the file's (zero)
    r, t, a, m = cyc("C19", av3, bytes(bad_af))
    ok(not r.bad and m == bytes(bad_af) and not r.pwrites, "C19 with a cave byte that is not the file's: nothing is written")
    bad_av = bytearray(av3)
    bad_av[UNIT + 0x20] ^= 1
    r, t, a, m = cyc("C19", bytes(bad_av), af0)
    ok(not r.bad and m == af0 and not r.pwrites, "C19 with av-cam.bin's 4K unit row not the file's (another camera): nothing is written")
    for label, lost in (("a cave write", lc_sites[10][0]), ("the hook's write", hook_off)):
        r, t, a, m = cyc("C19", av3, af0, pwrite_lost=[lost])
        ok(not r.bad and m == af0 and "NOT DONE: a step failed; every site this run touched was put back" in t, "C19 with %s lost: everything put back" % label)
    # a mapping too short for the cave (another appFw.so build): the cave would lie outside it
    short = dict(afiles)
    short["/proc/self/maps"] = afiles["/proc/self/maps"].replace(b"%x-%x r-xp 00000000 fc:8f 55369" % (AF_AT, AF_AT + AF_LEN),
                                                                  b"%x-%x r-xp 00000000 fc:8f 55369" % (AF_AT, AF_AT + AF_LEN - 0x1000))
    r = E.Run(lib("C19"), 19, short, dirs, {E.AVCAM_PHYS: av3}, own={AF_AT: af0})
    r.go()
    m = bytes(r.uc.mem_read(AF_AT, AF_LEN - 0x1000))
    ok(not r.bad and m == af0[:AF_LEN - 0x1000] and not r.pwrites, "C19 with appFw.so's mapping a page shorter (the cave outside it): nothing is written")
    for label, path in (("A7S III kit C19 (lcdcycle_s3_v3)", HERE.parent / "helper_s3/libJit_s3_C19.so"),
                        ("A7 IV level 19 (lcdcycle_v7)", HERE.parent / "helper/libJit_level19_lcdcycle_v7.so"),
                        ("A7C II kit C2 routine (lcdcycle_c2_v1)", HERE.parent / "helper_c2/libJit_c2_level19_lcdcycle_c2_v1.so")):
        if path.is_file():
            r, t, a, m = cyc("C19", av3, af0, libpath=path)
            ok(not r.bad and m == af0 and not r.pwrites and not r.map_writes, f"{label} on an A1: nothing is written")
        else:
            print("NOTE  %s not built: skipped" % label)
    print("ALL PASS" if not fail else "FAILED: %d" % len(fail))
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
