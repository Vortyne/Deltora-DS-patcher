"""The draw lists' two holes, which froze real hardware after the bag menu closed.

Part of the controls namespace (see __init__.py): names from every part are shared.

Every sprite drawn joins one of four sorted lists (by its layer, +0x6C), which the render walks
and then empties; the lists, their lock and the render are at DRAW_LISTS. A drawn object keeps
+0x54, where the link to it was, and +0x58, the next one.
1. Freeing an object (FUN_0204a4a8) unlinked it with *[+0x54] = [+0x58]. But the render empties the
   lists without clearing those, so an object freed while not in a list wrote its stale next into
   a list's head: the sprites after it were lost (the field's sprites didn't come back after the
   bag closed) and later walks ran through freed objects. Whether a render came between an
   object's last draw and its free depends on the threads' timing, so melonDS never showed it; a
   DS froze in the insert's walk, which went round a loop (the crash screen, 2026-11-28).
   Now the object is taken out of whichever list really holds it, if any.
2. The insert (FUN_0204a994) skips an object already in its list by comparing each next link, so
   the head itself was never compared: drawing the head again linked it after itself, a loop.
   Now a head drawn again is skipped like any other object already there."""

SPRITE_FIX, SPRITE_FIX_ROOM = 0x02216760, 0x180    # the 25th kilobyte's free space
DRAW_LISTS = 0x021D6840         # the lists' owner: its lock (OS mutex at +4), the four heads at +0x18C
LIST_LOCK, LIST_UNLOCK = 0x02019718, 0x02019970    # (DRAW_LISTS)
UNLINK_SITE = 0x0204A4B8        # FUN_0204a4a8, the lock held, r4 the object: ldr r1, [r4, #0x54] and 3 more
INSERT_SITE = 0x0204A9A4        # FUN_0204a994, the lock held, r5 the object: mov r0, #0 (then str r0, [r5, #0x58])


def sprite_fix_src():
    return f"""
    b sprite_unlink
    b sprite_insert

sprite_unlink:              @ r4 the object being freed: out of its list, if it is in one
    ldr r0, ={DRAW_LISTS + 0x18C:#x}
    mov r3, #0
unlink_list:
    add r1, r0, r3, lsl #2  @ the link to look at
    mov r12, #0x400         @ a bounded walk, whatever state the list is in
unlink_walk:
    ldr r2, [r1]
    cmp r2, #0x02000000
    blo unlink_next
    cmp r2, #0x02400000
    bhs unlink_next
    cmp r2, r4
    beq unlink_found
    add r1, r2, #0x58
    subs r12, r12, #1
    bne unlink_walk
unlink_next:
    add r3, r3, #1
    cmp r3, #4
    blo unlink_list
    b unlink_end
unlink_found:
    ldr r2, [r4, #0x58]
    str r2, [r1]
unlink_end:
    mov r0, #0
    str r0, [r4, #0x54]
    str r0, [r4, #0x58]
    bx lr

sprite_insert:              @ r5 the object: already its list's head, it is skipped
    ldrh r1, [r5, #0x6C]
    cmp r1, #4
    bhs insert_on
    ldr r0, ={DRAW_LISTS + 0x18C:#x}
    ldr r0, [r0, r1, lsl #2]
    cmp r0, r5
    beq insert_skip
insert_on:
    mov r0, #0
    bx lr
insert_skip:                @ as the insert's own skip: unlock, return 0 from it
    ldr r0, ={DRAW_LISTS:#x}
    bl {LIST_UNLOCK:#x}
    mov r0, #0
    pop {{r3, r4, r5, pc}}

.ltorg
"""


def install_sprite_fix(out, home):
    """Write the fix at SPRITE_FIX (home: an address's offset in out) and hook its two sites."""
    blob = entext.asm(sprite_fix_src(), SPRITE_FIX)
    check_branches(blob, SPRITE_FIX)
    assert len(blob) <= SPRITE_FIX_ROOM, len(blob)
    assert not any(out[home(SPRITE_FIX):home(SPRITE_FIX) + SPRITE_FIX_ROOM]), "SPRITE_FIX's room is in use"
    out[home(SPRITE_FIX):home(SPRITE_FIX) + len(blob)] = blob
    u = UNLINK_SITE - RAM
    assert out[u:u + 16] == entext.asm("ldr r1, [r4, #0x54]\ncmp r1, #0\nldrne r0, [r4, #0x58]\nstrne r0, [r1]", 0)
    out[u:u + 16] = entext.asm(f"bl {SPRITE_FIX:#x}", UNLINK_SITE) + entext.asm("mov r0, r0", 0) * 3
    i = INSERT_SITE - RAM
    assert out[i:i + 8] == entext.asm("mov r0, #0\nstr r0, [r5, #0x58]", 0)
    out[i:i + 4] = entext.asm(f"bl {SPRITE_FIX + 4:#x}", INSERT_SITE)
    print("sprite list fix", len(blob), "bytes at", hex(SPRITE_FIX))
