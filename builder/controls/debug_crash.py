"""A crash screen in every build: when the game crashes or freezes, players can photograph it for a bug report.

Part of the controls namespace (see __init__.py): names from every part are shared.

When the game crashes or stops, the top screen turns black with 17 rows of hex words, 3 a row:
  rows 1-2   (yellow) what happened, see below
  rows 3-7   (white)  r0-r12, sp, lr
  rows 8-17  (cyan)   30 words of the stack, from sp up (zeros if sp isn't in main RAM or DTCM)
Row 1 starts with DEAD00xx:
  DEAD0017 data/prefetch abort, DEAD001B undefined instruction (the SDK's handler, OS_InitException):
           then the pc (+8 for an abort, +4 for undefined), the cpsr, and the SDK's saved word.
  DEAD0002 the game's halt (OS_Terminate, FUN_020082dc): then the address of the call to it, and the cpsr.
  DEAD0003 the main loop stopped for 10 seconds (its frame count, MAIN_FRAMES, unchanged), seen from
           the vertical blank: then the frame count, the current thread, the main thread's saved
           pc + 4 and cpsr, and the IRQ stack's word at +0x18 (lr_irq if the main thread was
           spinning). The registers are the main thread's saved ones; the stack is its saved sp's,
           or the IRQ stack's when the main thread is the one running.
The code sits in the ITCM's free tail as a fourth autoload block, the ITCM arena starting after it,
so main RAM and its heap are laid out exactly as without it. It found the draw lists' freeze
(sprite_lists.py) on a DS that melonDS never showed."""

DBG_CODE = 0x01FFFB00           # the ITCM autoload's end: the ITCM arena's start
DBG_ROOM = 0x500                # to the ITCM's end
ITCM_ARENA_LO = 0x02007484      # OS_GetInitArenaLo's ITCM value, 0x01FFFB00
HALT = 0x020082DC               # OS_Terminate: push {r3, lr}
VBLANK_FN = 0x0202A994          # the game's vertical blank callback: push {r3, lr}
MAIN_FRAMES = 0x020C97BC        # the main loop's frame count (+0x18 of 0x020C97A4)
EXC_VECTOR = 0x027FFD9C         # the BIOS's debug exception vector
SDK_EXC_HANDLER = 0x0200784C    # the SDK's handler: saves a context, calls the user handler
SDK_USER_HANDLER = 0x020C5FC8   # its user handler (+4 its argument, +8 a debugger's handler)
CURRENT_THREAD = 0x020C5D48     # the running thread's OSThread
MAIN_THREAD = 0x020C5E14        # the launcher thread's OSThread: +0 cpsr, +4 r0-r12, +0x38 sp, +0x3C lr, +0x40 pc + 4
WATCH_FRAMES = 600              # vertical blanks with no main loop frame

FONT = ("111101101101111", "010110010010111", "111001111100111", "111001111001111",
        "101101111001001", "111100111001111", "111100111101111", "111001001001001",
        "111101111101111", "111101111001111", "010101111101101", "110101110101110",
        "011100100100011", "110101101101110", "111100111100111", "111100110100100")


def debug_src():
    font = ", ".join(f"{int(g, 2):#x}" for g in FONT)
    return f"""
    b dbg_vblank
    b dbg_halt

dbg_vblank:                 @ for VBLANK_FN's push {{r3, lr}}, in the IRQ
    ldr r12, ={EXC_VECTOR:#x}
    ldr r0, ={SDK_EXC_HANDLER:#x}
    str r0, [r12]
    ldr r12, ={SDK_USER_HANDLER:#x}
    ldr r0, =dbg_exc
    str r0, [r12]
    mov r0, #0
    str r0, [r12, #8]
    ldr r12, =dbg_data
    ldr r0, ={MAIN_FRAMES:#x}
    ldr r0, [r0]
    cmp r0, #0
    beq dbg_vb_on           @ the main loop hasn't started
    ldr r1, [r12]
    str r0, [r12]
    cmp r0, r1
    movne r1, #0
    ldreq r1, [r12, #4]
    addeq r1, r1, #1
    str r1, [r12, #4]
    cmp r1, #{WATCH_FRAMES}
    bhs dbg_watch
dbg_vb_on:
    push {{r3, lr}}
    b {VBLANK_FN + 4:#x}

dbg_watch:                  @ r0 the frame count
    sub sp, sp, #24
    str r0, [sp, #4]
    ldr r1, =0xDEAD0003
    str r1, [sp]
    ldr r1, ={CURRENT_THREAD:#x}
    ldr r2, [r1]
    str r2, [sp, #8]
    ldr r3, ={MAIN_THREAD:#x}
    ldr r1, [r3, #0x40]
    str r1, [sp, #12]
    ldr r1, [r3]
    str r1, [sp, #16]
    ldr r1, [sp, #{24 + 0x18}]
    str r1, [sp, #20]
    mov r0, sp
    add r1, r3, #4
    cmp r2, r3
    addeq r2, sp, #24
    ldrne r2, [r3, #0x38]
    b dbg_show

dbg_halt:                   @ for HALT's push {{r3, lr}}
    sub sp, sp, #84         @ 6 words, then r0-r12, sp, lr
    str r0, [sp, #24]
    add r0, sp, #28
    stm r0, {{r1, r2, r3, r4, r5, r6, r7, r8, r9, r10, r11, r12}}
    add r0, sp, #84
    str r0, [sp, #76]
    str lr, [sp, #80]
    ldr r0, =0xDEAD0002
    str r0, [sp]
    sub r0, lr, #4
    str r0, [sp, #4]
    mrs r0, cpsr
    str r0, [sp, #8]
    mov r0, #0
    str r0, [sp, #12]
    str r0, [sp, #16]
    str r0, [sp, #20]
    mov r0, sp
    add r1, sp, #24
    add r2, sp, #84
    b dbg_show

dbg_exc:                    @ the SDK's user handler: r0 its context
    mov r4, r0
    sub sp, sp, #24
    ldr r1, [r4, #0x74]
    and r1, r1, #0x1F
    ldr r0, =0xDEAD0000
    orr r0, r0, r1
    str r0, [sp]
    ldr r0, [r4, #0x40]
    str r0, [sp, #4]
    ldr r0, [r4]
    str r0, [sp, #8]
    ldr r0, [r4, #0x64]
    str r0, [sp, #12]
    mov r0, #0
    str r0, [sp, #16]
    str r0, [sp, #20]
    mov r0, sp
    add r1, r4, #4
    ldr r2, [r4, #0x38]
    b dbg_show

dbg_show:                   @ r0 6 words, r1 15, r2 the stack: shown on the top screen, never returns
    mrs r3, cpsr
    orr r3, r3, #0xC0
    msr cpsr_c, r3
    mov r4, r0
    mov r5, r1
    mov r6, r2
    mov r12, #0x04000000
    mov r0, #0
    str r0, [r12, #0x208]   @ IME
    str r0, [r12, #0x6C]    @ master brightness
    str r0, [r12, #0x64]    @ capture
    mov r0, #0x80
    strb r0, [r12, #0x240]  @ VRAM A: LCDC
    mov r0, #0x20000
    str r0, [r12]           @ engine A: VRAM display, bank A
    add r1, r12, #0x300
    ldrh r0, [r1, #4]
    orr r0, r0, #0x8000     @ engine A on the top screen
    orr r0, r0, #3          @ LCDs and engine A on
    strh r0, [r1, #4]
    mov r0, #0x06800000
    add r1, r0, #0x18000
    mov r2, #0
dbg_clear:
    str r2, [r0], #4
    cmp r0, r1
    blo dbg_clear
    mov r7, #0              @ the word
    mov r9, #8              @ its x
    mov r10, #2             @ its y
dbg_word:
    ldr r11, =0x7FFF        @ white
    cmp r7, #6
    sublo r11, r11, #0x7C00 @ yellow
    cmp r7, #21
    subhs r11, r11, #0x1F   @ cyan
    cmp r7, #6
    ldrlo r8, [r4, r7, lsl #2]
    blo dbg_got
    cmp r7, #21
    sublo r0, r7, #6
    ldrlo r8, [r5, r0, lsl #2]
    blo dbg_got
    sub r0, r7, #21
    mov r8, #0
    lsr r1, r6, #24
    cmp r1, #2
    bne dbg_got
    tst r6, #3
    ldreq r8, [r6, r0, lsl #2]
dbg_got:
    mov r3, #28
dbg_digit:
    lsr r0, r8, r3
    and r0, r0, #0xF
    ldr r1, =dbg_font
    add r1, r1, r0, lsl #1
    ldrh r0, [r1]
    rsb r2, r3, #28
    add r2, r9, r2, lsl #1  @ the digit's x
    mov r12, #0
dbg_row:
    mov lr, #0
dbg_col:
    tst r0, #0x4000
    beq dbg_off
    add r1, r10, r12, lsl #1
    add r1, r2, r1, lsl #8
    add r1, r1, lr, lsl #1
    add r1, r1, r1
    add r1, r1, #0x06800000
    strh r11, [r1]
    strh r11, [r1, #2]
    add r1, r1, #512
    strh r11, [r1]
    strh r11, [r1, #2]
dbg_off:
    lsl r0, r0, #1
    add lr, lr, #1
    cmp lr, #3
    blo dbg_col
    add r12, r12, #1
    cmp r12, #5
    blo dbg_row
    subs r3, r3, #4
    bpl dbg_digit
    add r9, r9, #80
    cmp r9, #240
    movhs r9, #8
    addhs r10, r10, #11
    add r7, r7, #1
    cmp r7, #51
    blo dbg_word
dbg_hang:                   @ two words: the build's check takes a branch to itself for an assembler slip
    mov r0, r0
    b dbg_hang

.ltorg
dbg_data:                   @ the last frame count, vertical blanks since it changed
.word 0, 0
dbg_font:
.short {font}
.align 2
"""


def install_debug_crash(out):
    """Add the crash screen to a built ARM9 (bytearray): a fourth autoload block at DBG_CODE."""
    blob = entext.asm(debug_src(), DBG_CODE)
    check_branches(blob, DBG_CODE)
    assert len(blob) <= DBG_ROOM and len(blob) % 4 == 0, len(blob)
    blob = blob.ljust((len(blob) + 31) & ~31, bytes(1))
    p = out.find(bytes.fromhex("21 06 c0 de de c0 06 21"))
    lst, lst_end = struct.unpack_from("<II", out, p - 0x1C)
    assert lst_end - RAM == len(out)
    table = bytes(out[lst - RAM:lst_end - RAM])
    new = bytearray(out[:lst - RAM]) + blob + table + struct.pack("<III", DBG_CODE, len(blob), 0)
    struct.pack_into("<II", new, p - 0x1C, lst + len(blob), lst + len(blob) + len(table) + 12)
    assert struct.unpack_from("<I", new, ITCM_ARENA_LO - RAM)[0] == DBG_CODE
    struct.pack_into("<I", new, ITCM_ARENA_LO - RAM, DBG_CODE + len(blob))
    for site, dest in ((VBLANK_FN, DBG_CODE), (HALT, DBG_CODE + 4)):
        assert new[site - RAM:site - RAM + 4] == entext.asm("push {r3, lr}", 0), hex(site)
        new[site - RAM:site - RAM + 4] = entext.asm(f"b {dest:#x}", site)
    print("crash screen", len(blob), "bytes at", hex(DBG_CODE))
    return bytes(new)
