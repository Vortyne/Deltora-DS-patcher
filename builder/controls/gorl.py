"""Gorl keeps moving after his fight on a 3DS (TWiLight Menu++), and the scene after it gets his handle.

Part of the controls namespace (see __init__.py): names from every part are shared.

The freeze fix itself is in overlay 0, so make_rom writes it (gorl_freeze_fix): see GORL_FREEZE_*.
Every frame Gorl's task (FUN_021f7bcc) runs FUN_021f0a30, which latches his +0x9A4 for good when
Lief is gone: not in the object list, not in the active-object array (0x021E8F4C, FUN_02087800), or
out of HP. Once latched it sets his +0x10 bit 5, so his +0x60 says "paused" every frame from then
on: his animation is stopped (FUN_02076db8(model, 0)) and his motions are never applied, so he
stands frozen in whatever frame he was in, through the kneel and the collapse of the scene after
the fight. The active-object array is emptied and refilled every frame by the main thread
(FUN_0202a654 -> FUN_020a418c), while Gorl's task runs on the object manager's thread, which
outranks it. On a 3DS the object manager can wake in the middle of that refill, find no Lief, and
latch. Now the array check only skips that frame; a Lief who is really gone or out of HP still
stops him, as before."""

GORL_FREEZE_SITE = 0x021F0A64       # FUN_021f0a30: Lief not in the active-object array
GORL_FREEZE_OLD = "bne 0x021F0A80"  # -> latch +0x9A4
GORL_FREEZE_NEW = "bne 0x021F0A88"  # -> leave +0x9A4 as it is


HANDLE_SITE = 0x02045124        # sb_GetSpawnObjectHandle, after FUN_020a35fc: r0 the slot's object id, r4 the script
HANDLE_OLD = """
    mov r1, r0
    ldr r0, [pc, #0x34]
    bl 0x020A5578
    cmp r0, #0
    beq 0x0204514C
"""
HANDLE_NEW = """
    mov r1, r0
    mov r0, r4
    bl 0x02028F98
    mov r0, #1
    pop {r4, pc}
"""
# The fight script (2455) takes Gorl's handle straight after AreaSpawn spawns him. The spawn
# records his id in its slot at once, but the command answered 0 unless he was already in the
# live object list; on a 3DS (TWiLight Menu++) he wasn't yet, so every command of the scene after
# the fight went to handle 0, and MobMotionDirect and MobMotionDirectLoop called through a null
# object (the red scene's freeze). Now the command answers the slot's id, which every later lookup
# finds once he is in the list.


def install_gorl_fix(out, home):
    """Make GetSpawnObjectHandle answer the spawn slot's id (home: an address's offset in out).
    The freeze fix is in overlay 0: make_rom's gorl_freeze_fix."""
    h = home(HANDLE_SITE)
    old = entext.asm(HANDLE_OLD, HANDLE_SITE)
    assert out[h:h + len(old)] == old, "sb_GetSpawnObjectHandle isn't the original"
    new = entext.asm(HANDLE_NEW, HANDLE_SITE)
    assert len(new) == len(old)
    out[h:h + len(new)] = new
