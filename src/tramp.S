# 블러드 오멘 자막 모듈 트램펄린(2026-12-13) — 모듈 init() 이 각 훅 자리 원본 두 낱말을 확인하고 `j tr_*; nop` 을 심는다.
# 끝에서 옮긴 원래 두 명령을 실행하고 $at 로 원래 함수 셋째 명령에 돌아간다.
	.set noreorder
	.set noat
	.text

# 0x8005AC3C 음성 재생(a0 번호, a1 종류) — 원래: addiu sp,-0x80 / sw s0,0x60(sp)
	.globl tr_voice
tr_voice:
	addiu $sp, $sp, -40
	sw $ra, 16($sp)
	sw $a0, 20($sp)
	sw $a2, 28($sp)
	sw $a3, 32($sp)
	jal on_voice
	sw $a1, 24($sp)
	lw $a0, 20($sp)
	lw $a1, 24($sp)
	lw $a2, 28($sp)
	lw $a3, 32($sp)
	lw $ra, 16($sp)
	addiu $sp, $sp, 40
	addiu $sp, $sp, -0x80
	lui $at, 0x8005
	ori $at, $at, 0xac44
	jr $at
	sw $s0, 0x60($sp)

# 0x80054054 INV 이름 음성(a0 번호) — 원래: move a1,a0 / lui v0,0x51eb
	.globl tr_inv
tr_inv:
	addiu $sp, $sp, -40
	sw $ra, 16($sp)
	sw $a1, 24($sp)
	sw $a2, 28($sp)
	sw $a3, 32($sp)
	jal on_inv
	sw $a0, 20($sp)
	lw $a0, 20($sp)
	lw $a2, 28($sp)
	lw $a3, 32($sp)
	lw $ra, 16($sp)
	addiu $sp, $sp, 40
	move $a1, $a0
	lui $v0, 0x51eb
	lui $at, 0x8005
	ori $at, $at, 0x405c
	jr $at
	nop

# 0x8007EAF4 VSync(a0) — a0 >= 0 일 때만 on_vs. 원래: lui v0,0x8009 / lw v0,0x538c(v0)
	.globl tr_vs
tr_vs:
	addiu $sp, $sp, -40
	sw $ra, 16($sp)
	sw $a1, 24($sp)
	sw $a2, 28($sp)
	sw $a3, 32($sp)
	bltz $a0, 1f
	sw $a0, 20($sp)
	move $a0, $ra                 # on_vs(부른 자리) — 필드 주 루프 판정(jal 지연 슬롯에선 $ra 가 이미 새 값)
	jal on_vs
	nop
1:
	lw $a0, 20($sp)
	lw $a1, 24($sp)
	lw $a2, 28($sp)
	lw $a3, 32($sp)
	lw $ra, 16($sp)
	addiu $sp, $sp, 40
	lui $v0, 0x8009
	lw $v0, 0x538c($v0)
	lui $at, 0x8007
	ori $at, $at, 0xeafc
	jr $at
	nop

# 0x8007F6D8 DrawOTag — 게임이 부른 시각을 lastot 에 적고 원래로. 모듈은 orig_ot 를 직접 부름(안 적힘)
	.globl tr_ot
tr_ot:
	lui $t0, 0x8009
	lw $t1, 0x5384($t0)
	lui $t0, %hi(lastot)
	sw $t1, %lo(lastot)($t0)
	.globl orig_ot
orig_ot:
	lui $v0, 0x8009
	lbu $v0, 0x53e6($v0)
	lui $at, 0x8007
	ori $at, $at, 0xf6e0
	jr $at
	nop

# 0x8007F74C PutDrawEnv(a0) — 환경 포인터 기록. 원래: addiu sp,-0x20 / sw s2,0x18(sp)
	.globl tr_env
tr_env:
	lui $t0, %hi(env_ptr)
	sw $a0, %lo(env_ptr)($t0)
	addiu $sp, $sp, -0x20
	lui $at, 0x8007
	ori $at, $at, 0xf754
	jr $at
	sw $s2, 0x18($sp)

# 0x8007F924 PutDispEnv(a0) — 화면 버퍼 기록 + on_disp(a0)(인벤토리 넘김 화면: 막 보여 줄 버퍼에 자막). 원래: addiu sp,-0x28 / sw s0,0x10(sp)
	.globl tr_disp
tr_disp:
	lui $t0, %hi(disp_ptr)
	sw $a0, %lo(disp_ptr)($t0)
	addiu $sp, $sp, -40
	sw $ra, 16($sp)
	sw $a0, 20($sp)
	sw $a1, 24($sp)
	sw $a2, 28($sp)
	move $a1, $ra                 # on_disp(de, 부른 자리)
	jal on_disp
	sw $a3, 32($sp)
	lw $a0, 20($sp)
	lw $a1, 24($sp)
	lw $a2, 28($sp)
	lw $a3, 32($sp)
	lw $ra, 16($sp)
	addiu $sp, $sp, 40
	addiu $sp, $sp, -0x28
	lui $at, 0x8007
	ori $at, $at, 0xf92c
	jr $at
	sw $s0, 0x10($sp)

# 0x8001ABE4 패드 읽기(인벤토리 루프 맨 위) — on_pad 뒤 원래. 원래: lui v0,0x800a / lw v0,0x7bf4(v0)
	.globl tr_pad
tr_pad:
	addiu $sp, $sp, -40
	sw $ra, 16($sp)
	sw $a0, 20($sp)
	sw $a1, 24($sp)
	sw $a2, 28($sp)
	move $a0, $ra                 # on_pad(부른 자리)
	jal on_pad
	sw $a3, 32($sp)
	lw $a0, 20($sp)
	lw $a1, 24($sp)
	lw $a2, 28($sp)
	lw $a3, 32($sp)
	lw $ra, 16($sp)
	addiu $sp, $sp, 40
	lui $v0, 0x800a
	lw $v0, 0x7bf4($v0)
	lui $at, 0x8001
	ori $at, $at, 0xabec
	jr $at
	nop
