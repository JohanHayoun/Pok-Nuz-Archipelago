@ Safari Ball action guard for Connected without Turn-Over (LeafGreen Rev1).
@ Installed at 0x08f3f000. The Safari action table entry (ROM 0x252c90) points to
@ nz_safari_shiny (Shiny Clause on) or nz_safari_refuse (off).
@ Refusal = the Turn-Over profile's verified refusal sequence (candidate_safari, entry 0x0902fc58),
@ with its 7-byte vanilla battle script copied here. No Safari Ball is consumed.
.syntax unified
.cpu arm7tdmi
.thumb
.text
.global nz_safari_shiny
.thumb_func
nz_safari_shiny:
 push {r4,lr}
 mov r4,sp
 mov r3,sp
 movs r2,#7
 bics r3,r2
 mov sp,r3
 movs r0,#0              @ ordinary flags: run the certified shiny check
 ldr r1,=0x08f0003c      @ nz_shiny_option of the Shiny Clause guard
 ldrb r1,[r1]
 ldr r2,=0x02024040      @ enemy party slot 0
 ldr r3,=0x08f00055      @ nz_capture_allowed (Shiny Clause guard, SHA checked at patch time)
 bl call_r3
 mov sp,r4
 pop {r4}
 pop {r3}
 mov lr,r3
 cmp r0,#0
 beq nz_safari_refuse
 ldr r0,=0x08016c9d      @ vanilla Safari Ball throw
 bx r0
.thumb_func
call_r3:
 bx r3
.global nz_safari_refuse
.thumb_func
nz_safari_refuse:
 ldr r2,=0x02023d7f
 ldr r1,=0x02023bf2
 ldr r0,=0x02023bf6
 ldrb r0,[r0]
 adds r0,r0,r1
 ldrb r0,[r0]
 strb r0,[r2]
 movs r1,#0
 ldr r0,=0x02022988
 strh r1,[r0]
 strh r1,[r0,#2]
 ldr r1,=0x02023d88
 ldr r0,=nz_safari_script
 str r0,[r1]
 ldr r1,=0x02023bf7
 movs r0,#10
 strb r0,[r1]
 bx lr
.ltorg
.global nz_safari_script
nz_safari_script:
 .byte 0x10,0xe5,0x00,0x12,0x18,0x00,0xf6
.align 2
