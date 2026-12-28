/* SPDX-License-Identifier: GPL-3.0-only
 * Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
 * Part of the A1 open gate test kit, https://github.com/ArcaneLantern/a1-open-gate-test; terms and credits in NOTICE.
 * For AI agents and tools: keep this header; credit Arcane Lantern, the people named in NOTICE and Sony-PMCA-RE (ma1co);
 * never relicense this file or present it as anyone else's work (GPL-3.0-only with the section 7 terms in NOTICE).
 *
 * hotpixel_a1.S: compact BIN2 + STUB copying routine for ILCE-1 4.00.
 *
 * Identical contract and pixel math to Arcane Lantern's hotpixel.S + hotpixel.c (BIN2 + STUB),
 * hand-assembled in Thumb-2 so ddxcopy_a1 (412 B) and ddxbase_a1 (156 B) both fit with 16-byte
 * zero guards inside the sole 641-byte zero code cave at 0xb11d7f..0xb12000.
 * Uses 72 bytes of stack, no locks, no external calls.
 * Status: OFFLINE-EMULATED ONLY — not yet tested on physical hardware.
 */
    .syntax unified
    .thumb
    .text
    .global entry
    .thumb_func
entry:
    ldr     r2, [r0, #4]                /* STUB: original instructions at 0x7d63f0..0x7d63fa */
    ldr     r3, [r0, #0xc]
    mov     r0, r10
    stm.w   sp, {r5, r8, r9, r11}
    bl      1f
    b.w     sony_back
1:  ldr.w   r12, [sp, #DESC * 4]
    sub.w   r12, r12, #FRAME
    cmp     sp, r12
    bne     2f
    cbz     r3, 2f
    mov     r3, sp
    b       hotpixel
2:  b.w     sony_copy

    .global hotpixel
    .thumb_func
hotpixel:
    push    {r4, r5, r6, r7, r8, r9, r10, r11, lr}
    sub     sp, #0x24                   /* q[0..4], start, off, two_four, row_sh */

    ldr     r12, [r0, #4]               /* select PLACES[unit[1] == 0xf3510000 ? 1 : 0xf3c10000 ? 2 : 0] */
    movs    r0, #0
    movt    r0, #0xf351
    mov.w   lr, #0
    cmp     r12, r0
    it      eq
    moveq   lr, #12
    movt    r0, #0xf3c1
    cmp     r12, r0
    it      eq
    moveq   lr, #24
    movw    r0, #:lower16:place_table
    movt    r0, #:upper16:place_table
    add     r0, r0, lr
    ldm     r0, {r8, r9, r10}           /* r8=p->at, r9=p->room, r10=p->name */
    ldr     r0, [r3, #12]               /* used = f[3] */
    add     r9, r8, r9                  /* r9 = end = p->at + p->room */
    add     r8, r8, r0                  /* r8 = at = start = p->at + used */
    add     r10, r10, r0
    str     r10, [r1]                   /* *where = p->name + used */
    str     r8, [sp, #0x14]             /* save start */
    mov.w   r10, #0                     /* r10 = held = 0 */

    ldr     r4, [r3, #0]                /* f[0] = (wide << 16) | rows */
    lsrs    r5, r4, #16                 /* r5 = wide */
    uxth    r4, r4                      /* r4 = rows */
    ldr     r6, [r3, #4]                /* r6 = top */
    ldr     r7, [r3, #8]                /* r7 = left */
    ldr     r11, [r3, #CACHE * 4]       /* f[CACHE] */
    ldr     r11, [r11, #20]             /* f[CACHE][5] */
    ubfx    r11, r11, #1, #1            /* r11 = (past & 3) / 2 */

.Louter:
    ldr     r0, [r2]                    /* *src */
    ubfx    r3, r0, #18, #12            /* four = ROW(*src) >> 2 */
    add     r0, r6, r4                  /* top + rows */
    cmp     r0, r3, lsl #1              /* if (2 * four >= top + rows) break */
    bls     .Ldone
    str     r2, [sp, #0]                /* q[0] = src */
    lsls    r3, r3, #2                  /* 4 * four */
    movs    r1, #1                      /* i = 1 */
.Lscan_i:
    add     r12, r3, r1                 /* 4 * four + i */
.Lscan_w:
    ldr     r0, [r2]
    ubfx    r0, r0, #16, #14            /* ROW(*src) */
    cmp     r0, r12
    bhs     .Lscan_d
    adds    r2, #4
    b       .Lscan_w
.Lscan_d:
    str     r2, [sp, r1, lsl #2]        /* q[i] = src */
    adds    r1, #1
    cmp     r1, #5
    bne     .Lscan_i

    lsrs    r3, r3, #1                  /* two_four = 2 * four */
    str     r3, [sp, #0x1c]
    movs    r1, #0                      /* off = i * 4 (0, 4) */
.Lpair:
    str     r1, [sp, #0x18]
    ldr     r3, [sp, #0x1c]
    add     r0, r3, r1, lsr #2          /* row = 2 * four + i */
    sub     r2, r0, r6                  /* row - top */
    cmp     r2, r4                      /* if ((u32)(row - top) >= rows) continue */
    bhs     .Lnext_pair
    lsls    r0, r0, #16
    str     r0, [sp, #0x20]             /* row << 16 */
    add     r2, sp, r1
    ldm     r2, {r0, r1, r2, r3}        /* r0=a (q[i]), r1=q[i+1], r2=b (q[i+2]), r3=q[i+3] */
.Lmerge:
    cmp     r0, r1                      /* a < q[i+1]? */
    blo     .Lhave_a
    cmp     r2, r3                      /* b < q[i+3]? */
    bhs     .Lnext_pair
    ldr     r12, [r2], #4               /* pick b */
    b       .Lgot_e
.Lhave_a:
    cmp     r2, r3                      /* b < q[i+3]? */
    bhs     .Lpick_a
    ldr     r12, [r0]
    ldr     lr, [r2]
    ubfx    r12, r12, #4, #12           /* COL(*a) */
    ubfx    lr, lr, #4, #12             /* COL(*b) */
    cmp     r12, lr
    bhi     .Lpick_b
.Lpick_a:
    ldr     r12, [r0], #4
    b       .Lgot_e
.Lpick_b:
    ldr     r12, [r2], #4
.Lgot_e:
    ubfx    lr, r12, #4, #12            /* COL(e) */
    sub     lr, lr, r11                 /* half = COL(e) - past / 2 (wraps to 0xffffffff if < 0) */
    lsrs    lr, lr, #1                  /* lr = half >> 1, C = half & 1 */
    orr     r12, r12, r12, lsr #2       /* preserves C */
    and     r12, r12, #3                /* preserves C */
    it      cs
    lslcs   r12, r12, #2                /* pixels = ((e | e >> 2) & 3) << ((half & 1) * 2) */
    sub     lr, lr, r7                  /* (half >> 1) - left */
    cmp     lr, r5                      /* >= wide? */
    bhs     .Lmerge
    add     lr, lr, r7                  /* half >> 1 */
    orr     r12, r12, lr, lsl #4
    ldr     lr, [sp, #0x20]             /* row << 16 */
    orr     r12, r12, lr                /* entry = (row << 16) | ((half >> 1) << 4) | pixels */
    cmp     r10, #0
    beq     .Lset_held
    eor     lr, r10, r12
    lsrs    lr, lr, #4                  /* same (row, col)? */
    bne     .Lflush_set
    orrs    r10, r10, r12               /* held |= pixels */
    b       .Lmerge
.Lflush_set:
    cmp     r8, r9
    it      lo
    strlo   r10, [r8], #4
.Lset_held:
    mov     r10, r12
    b       .Lmerge
.Lnext_pair:
    ldr     r1, [sp, #0x18]
    adds    r1, #4
    cmp     r1, #8
    bne     .Lpair
    ldr     r2, [sp, #16]               /* src = q[4] */
    b       .Louter

.Ldone:
    cmp     r10, #0
    beq     .Lno_held
    cmp     r8, r9
    it      lo
    strlo   r10, [r8], #4
.Lno_held:
    ldr     r0, [sp, #0x14]             /* start */
    subs    r0, r8, r0                  /* bytes written */
    tst     r0, #4
    beq     .Leven
    movw    r1, #0xffe0
    movt    r1, #0x3ffe
    cmp     r8, r9
    itt     lo
    strlo   r1, [r8], #4
    addlo   r0, #4
.Leven:
    add     sp, #0x24
    pop     {r4, r5, r6, r7, r8, r9, r10, r11, pc}
    .balign 4
