/* 블러드 오멘(PS1 USA) 음성 자막 모듈 — 0x801F6C00 에 부팅 때 한 번 적재(실행 파일 상주부 T_BOOT: PILL 초기화 뒤 읽고 init() 부름).
 * init(): 훅 자리마다 원본 두 낱말을 확인하고 `j tr_*; nop` 을 심은 뒤 FlushCache(A0:44). 트램펄린은 src/tramp.S.
 *   0x8005AC3C 음성 재생 → on_voice(id, kind)   kind 1 = AV####.FAG, 2 = DES##.FAG (0 = SONG 무시)
 *   0x80054054 INV 이름 음성 → on_inv(n)
 *   0x8007EAF4 VSync(a0 ≥ 0) → on_vs()           게임 화면: 프레임 끝·화면 넘김 직전에 마지막 PutDrawEnv 버퍼 위에
 *   0x8001ABE4 패드 읽기 → on_pad()               인벤토리(DrawOTag 안 쓰는 화면): 루프 맨 위(그 회 그리기 끝난 뒤)
 *   0x8007F6D8 DrawOTag → lastot 시각 기록(게임 화면 판정) · 0x8007F74C PutDrawEnv → env_ptr · 0x8007F924 PutDispEnv → disp_ptr
 * 자막 덩이 = PILL.BIG 안 그 음성 파일 바로 뒤(tools/build.py relayout_pill) — 게임 CD 대기열(0x80059638, 칸 1개)로 비동기 요청:
 *   음성 펌프가 첫 조각을 받은 뒤·칸이 빌 때, 프레임마다 0x80059410 로 진행, 칸 빼앗김·4초 넘음이면 다시(최대 6번). 머리 'KSC1'+키 확인.
 * 그림 = 4bpp 줄 조각(160×16, 3줄) 을 VRAM (896,0)~(935,95) 에 LoadImage(게임 화면에선 디버그 글꼴 칸 — 평소 안 쓰임), 팔레트 (896,96).
 *   인벤토리는 그 자리를 빌렸다 돌려줌(on_pad 설명).
 * 빌드: tools/build_mod.py (zig clang -mcpu=mips1 → ld.lld → 평판 바이너리).
 */
typedef unsigned int u32;
typedef unsigned short u16;
typedef unsigned char u8;
typedef int s32;

#define REG(a) (*(volatile s32 *)(a))
#define VCOUNT REG(0x80095384)
#define V_ID REG(0x800A7EB4)
#define V_KIND REG(0x800A7D64)
#define V_STOP REG(0x800A7E3C)
#define V_PEND REG(0x800A7E30)       /* 1 = 소리 켜기 대기(버퍼 채우는 중) → 0x8005B76C SpuSetKey ON 뒤 0 */
#define Q_CUR REG(0x800A7C68)
#define Q_SLOT(i, o) REG(0x800B57B8 + (i) * 28 + (o))   /* 게임 CD 대기열 칸: +4 버퍼, +0xC 상태(0 = 빔/끝) */
#define PUMP_ST REG(0x800A7E1C)        /* 음성 펌프 상태: 0 요청할 차례, 1 기다림, 2~6 받은 뒤 */
#define V_STREAM REG(0x800A7E28)
#define V_MORE REG(0x800A7E24)
#define GPUSTAT (*(volatile u32 *)0x1F801814)

typedef struct { short x, y, w, h; } RECT;

#define q_poll ((void (*)(void))0x80059410)
#define q_req ((s32 (*)(s32, void *, s32, s32))0x80059638)
#define load_image ((void (*)(RECT *, void *))0x8007F39C)
#define store_image ((void (*)(RECT *, void *))0x8007F400)
#define draw_sync ((s32 (*)(s32))0x8007F174)
#define flush_cache ((void (*)(void))0x80083264)

#define TEX_X 896
#define TEX_Y 0
#define CLUT_ID (((u32)(TEX_Y + 96) << 6) | ((u32)TEX_X >> 4))
#define STRIDE 80                 /* 4bpp 160 화소 = 80 B */
#define MAXL 3
#define CHUNK_MAX (3 * 2048)

typedef struct { u16 kn, sec; } IDX;   /* kn = 키(14비트) | 섹터 수 << 14 */
#define IKEY(e) ((e)->kn & 0x3FFF)
#define INSEC(e) ((e)->kn >> 14)
extern const IDX sub_index[];
extern const u32 sub_count;

void init(void);
void on_voice(s32 id, s32 kind);
void on_inv(s32 n);
void on_vs(u32 ra);
void on_pad(u32 ra);
void on_disp(const short *de, u32 ra);

/* 필드 주 루프(0x80012fd0)에서 부른 자리 — 프레임이 3틱 넘게 밀려도(CD 탐색 멈칫) 필드다.
 * 실기 12-13 여관 «오른쪽 대사 깜빡임»: 밀린 프레임의 패드 읽기·PutDispEnv 를 인벤토리로 잘못 보고
 * 인벤토리 자리(가운데 x 220, y 86)에 그려 HUD(x 240~, 매 프레임 다시 안 그림)에 글자가 남았다. */
#define RA_FIELD_VS 0x80013988u      /* 0x80013980 jal VSync */
#define RA_FIELD_DISP 0x800139A8u    /* 0x800139A0 jal PutDispEnv */
#define RA_FIELD_PAD 0x800265CCu     /* 0x800265C4 jal 패드 읽기(0x800265BC 안) */
#define RA_MAP_PAD 0x8003FB8Cu       /* 지도·전망 그림 화면(0x8003F9CC): 0x8003FB84 jal 패드 읽기 루프 — 프레임마다 작은 그림 + 넘김(0x8004250C/0x80042574) + 보이는 버퍼 전체를 그리는 버퍼로 복사(0x800424B0) (12-20 5·6번 스테이트) */
#define RA_VISTA_PAD 0x80041A9Cu     /* 경치 그림 화면(0x80041878): 24비트 그림(DISPENV isrgb24) 한 번 올리고 음성 + 0x80041A94 jal 패드 읽기 루프 (12-20 «무지개 글자» 스크린샷) */
#define RA_SIGN_PAD 0x800756E8u      /* 표지판 그림 화면(0x80075488): 그림틀 한 번 그리고 멈춘 채 음성 + 0x800756E0 jal 패드 읽기 루프(12-20 «Ziegsturhl» 스테이트) */
extern void tr_voice(void), tr_inv(void), tr_vs(void), tr_ot(void), tr_env(void), tr_disp(void), tr_pad(void), orig_ot(void);

__attribute__((section(".head"), used)) const u32 head[2] = { 0x4255534B, (u32)init };

s32 lastot, env_ptr, disp_ptr;      /* 트램펄린이 씀 */

static u8 chunk[CHUNK_MAX] __attribute__((aligned(4)));
static u8 pix[MAXL * 2 * 16 * STRIDE] __attribute__((aligned(4)));
static u16 clut[16];
static u32 pk_a[6], pk_s[MAXL * 2][5], pk_z[5];
static s32 active, cur_kind, cur_id, t_start, cur_page, cur_lines, cur_cx, cur_maxw;
static s32 inv_has, inv_x, inv_y, inv_w, inv_h, inv_tick, inv_page, scr_ok, hasb[2], disp_tick;

#define CH (chunk + 8)                 /* 덩이 머리 8 B: u32 'KSC1', u16 키, u16 0 */
enum { L_NONE, L_WANT, L_LOADING, L_READY };
static s32 ld_state, ld_off, ld_nsec, ld_key, ld_slot, ld_t, ld_try;

/* ---------- 훅 심기 ---------- */
static const u32 hooks[][4] = {        /* 주소, 원본 낱말 2개, 트램펄린 */
    {0x8005AC3C, 0x27BDFF80, 0xAFB00060, (u32)tr_voice},
    {0x80054054, 0x00802821, 0x3C0251EB, (u32)tr_inv},
    {0x8007EAF4, 0x3C028009, 0x8C42538C, (u32)tr_vs},
    {0x8007F6D8, 0x3C028009, 0x904253E6, (u32)tr_ot},
    {0x8007F74C, 0x27BDFFE0, 0xAFB20018, (u32)tr_env},
    {0x8007F924, 0x27BDFFD8, 0xAFB00010, (u32)tr_disp},
    {0x8001ABE4, 0x3C02800A, 0x8C427BF4, (u32)tr_pad},
};

void init(void)
{
    u32 i;
    for (i = 0; i < sizeof(hooks) / sizeof(hooks[0]); i++) {
        volatile u32 *p = (volatile u32 *)hooks[i][0];
        u32 j = 0x08000000u | ((hooks[i][3] >> 2) & 0x03FFFFFFu);
        if (p[0] == hooks[i][1] && p[1] == hooks[i][2]) { p[0] = j; p[1] = 0; }   /* 원본일 때만(두 번 불려도 안전) */
    }
    flush_cache();
}

/* ---------- 글자 그리기 ---------- */
static const u8 *glyph_base(void) { return CH + 4; }

static void put(s32 line, s32 x, s32 y, s32 v, s32 only_empty)
{
    s32 half, col, row;
    u8 *p;
    if (x < 0 || x >= 320 || y < 0 || y >= 16) return;
    half = x >= 160;
    col = x - half * 160;
    row = (line * 2 + half) * 16 + y;
    p = pix + row * STRIDE + (col >> 1);
    if (col & 1) {
        if (only_empty && (*p >> 4)) return;
        *p = (u8)((*p & 0x0F) | (v << 4));
    } else {
        if (only_empty && (*p & 0x0F)) return;
        *p = (u8)((*p & 0xF0) | v);
    }
}

static void stamp(s32 line, s32 x0, const u16 *g, s32 v, s32 dx, s32 dy, s32 only_empty)
{
    s32 y, x;
    for (y = 0; y < 16; y++) {
        u32 r = g[y];
        if (!r) continue;
        for (x = 0; x < 16; x++)
            if (r & (0x8000u >> x)) put(line, x0 + x + dx, y + dy, v, only_empty);
    }
}

/* 쪽 구조: u16 t0, t1, nlines; 줄마다 u16 폭, n; 글자마다 u16 g, s16 줄 안 x */
static const u16 *page_ptr(s32 p)
{
    const u16 *h = (const u16 *)CH;
    const u16 *q = (const u16 *)(CH + 4 + h[1] * 32);
    s32 i, l;
    for (i = 0; i < p; i++) {
        s32 nl = q[2];
        q += 3;
        for (l = 0; l < nl; l++) q += 2 + q[1] * 2;
    }
    return q;
}

static void compose(const u16 *q, s32 cx)
{
    s32 i, l, nl = q[2];
    const u16 *gl = (const u16 *)glyph_base();
    u32 *w = (u32 *)pix;
    for (i = 0; i < (s32)(sizeof(pix) / 4); i++) w[i] = 0;
    q += 3;
    if (nl > MAXL) nl = MAXL;
    cur_lines = nl; cur_maxw = 0;
    for (l = 0; l < nl; l++) {
        s32 n = q[1], k, x0 = cx - (q[0] >> 1);
        const u16 *c = q + 2;
        if (q[0] > cur_maxw) cur_maxw = q[0];
        for (k = 0; k < n; k++) {               /* 테두리 먼저(빈 칸만) */
            const u16 *g = gl + c[k * 2] * 16;
            s32 x = x0 + (short)c[k * 2 + 1], dx, dy;
            for (dy = -1; dy <= 1; dy++)
                for (dx = -1; dx <= 1; dx++)
                    if (dx || dy) stamp(l, x, g, 1, dx, dy, 1);
        }
        for (k = 0; k < n; k++)                 /* 몸통 */
            stamp(l, x0 + (short)c[k * 2 + 1], gl + c[k * 2] * 16, 2, 0, 0, 0);
        q += 2 + n * 2;
    }
}

/* ---------- 덩이 받기 ---------- */
static void start(s32 key, s32 kind, s32 id)
{
    s32 lo = 0, hi = (s32)sub_count - 1;
    active = 0; ld_state = L_NONE;
    while (lo <= hi) {
        s32 m = (lo + hi) >> 1;
        if (IKEY(&sub_index[m]) == key) {
            const IDX *e = &sub_index[m];
            if (INSEC(e) > CHUNK_MAX / 2048) return;
            ld_off = e->sec * 2048; ld_nsec = INSEC(e); ld_key = key; ld_try = 0; ld_state = L_WANT;
            clut[0] = 0x0000; clut[1] = 0x8421; clut[2] = 0x7FFF; clut[3] = 0x6318;
            cur_kind = kind; cur_id = id; t_start = VCOUNT; cur_page = -1; cur_cx = -1; active = 1;
            return;
        }
        if (IKEY(&sub_index[m]) < key) lo = m + 1; else hi = m - 1;
    }
}

static void loader(void)
{
    s32 i = Q_CUR;
    if (ld_state == L_WANT) {
        if (Q_SLOT(i, 0xC) != 0) return;                                        /* 칸 사용 중 */
        if (V_STREAM && V_MORE && (PUMP_ST == 0 || PUMP_ST == 1)) return;        /* 펌프가 요청할 차례·기다리는 중 */
        if (++ld_try > 6) { ld_state = L_NONE; active = 0; return; }
        ((u32 *)chunk)[0] = 0;
        ld_slot = q_req(ld_off, chunk, ld_nsec, 0);
        ld_t = VCOUNT; ld_state = L_LOADING;
        return;
    }
    if (ld_state == L_LOADING) {
        if (Q_SLOT(ld_slot, 4) != (s32)chunk) { ld_state = L_WANT; return; }    /* 다른 요청이 칸을 가져감 → 다시 */
        if (Q_SLOT(ld_slot, 0xC) != 0) {
            q_poll();
            if ((s32)(VCOUNT - ld_t) > 240) ld_state = L_WANT;                  /* 4초 넘음 → 다시 */
            return;
        }
        if (((u32 *)chunk)[0] == 0x3143534B && ((u16 *)chunk)[2] == ld_key) ld_state = L_READY;
        else ld_state = L_WANT;
    }
}

void on_voice(s32 id, s32 kind)
{
    if (kind == 1 || kind == 2) start(kind * 1000 + id, kind, id);
}

void on_inv(s32 n)
{
    start(3000 + n, 3, n);
}

/* 지금 보일 쪽(없으면 0) — 끝났으면 active = 0 */
static const u16 *cur_q(void)
{
    const u16 *h = (const u16 *)CH, *q;
    s32 t, p, np;
    if (!active) return 0;
    if (cur_kind != 3 && (V_KIND != cur_kind || V_ID != cur_id || V_STOP)) {
        if ((s32)(VCOUNT - t_start) > 30) { active = 0; return 0; }   /* 원래 함수가 값 넣기 전 30틱은 봐줌 */
    }
    if (cur_kind != 3 && V_PEND) { t_start = VCOUNT; loader(); return 0; }   /* 실제 소리 시작 전: 시계 멈춤 */
    if (ld_state != L_READY) { loader(); if (ld_state != L_READY) return 0; }
    t = VCOUNT - t_start;
    np = h[0];
    for (p = 0; p < np; p++) {
        q = page_ptr(p);
        if (t >= q[0] && t < q[1]) break;
    }
    if (p >= np) {
        q = page_ptr(np - 1);
        if (t >= q[1]) active = 0;
        return 0;
    }
    if (p != cur_page) { cur_page = p; cur_cx = -1; }
    return q;
}

/* 노드: pk_a(머리 E 명령들) → pk_s × (줄×2) → pk_z(되돌림) */
static void link(s32 na, s32 nsprt, s32 nz)
{
    s32 k;
    pk_a[0] = ((u32)na << 24) | ((u32)(nsprt ? pk_s[0] : pk_z) & 0xFFFFFF);
    for (k = 0; k < nsprt; k++)
        pk_s[k][0] = (4u << 24) | ((u32)(k + 1 < nsprt ? pk_s[k + 1] : pk_z) & 0xFFFFFF);
    pk_z[0] = ((u32)nz << 24) | 0xFFFFFF;
}


static u32 tex_e1(u32 dfe) { return 0xE1000000u | dfe | (TEX_X >> 6) | ((TEX_Y >> 8) << 4); }

static s32 env_ok(void)       /* 그리기 대상이 화면 버퍼(폭 ≥ 256, 높이 ≥ 200, y < 512)일 때만 */
{
    const short *env = (const short *)env_ptr;
    if (!env) return 0;
    return env[2] >= 256 && env[3] >= 200 && env[1] >= 0 && env[1] < 512;
}

static u32 env_e1(void)
{
    const u8 *env = (const u8 *)env_ptr;
    return 0xE1000000u | (*(const u16 *)(env + 0x14) & 0x9FF) | (env[0x16] ? 0x200 : 0) | (env[0x17] ? 0x400 : 0);
}

/* ---------- 정지 화면(인벤토리·지도) 글자 자리 배경 떠 둘 RAM ----------
 * 레벨 버퍼(0x801719FC 근처 ~ 0x801ACF34, 정적 참조 없는 큰 칸)는 앞에서부터 레벨 자료가 참 — 지역마다 끝이 다름
 * (스테이트 44장: 가장 긴 지역 끝 0x801A31D4 → 맨 끝까지 40,288 B 빔). 12-20 전엔 0x8019FF00 고정 47 KB 를 빌려서 큰 지역에서 통째로 안 나왔음.
 * → 맨 끝(SCR_TOP)에서 «실제 글자 자리 크기 × 장 수»만큼만 아래로 잡고, 쓰기 전 0 인지 확인·다 쓰면 0 으로. 0 이 아니면 그 쪽은 안 그림.
 *   VRAM (896,0) 빌리기는 필드처럼 한 줄씩 fbak(모듈 안) — 게임 RAM 안 씀. */
#define SCR_TOP 0x801ACF00u
static u16 *scr_base;
static s32 scr_n, scr_each;                    /* u16 수(전체·한 장) */

static s32 scr_zero(void)
{
    const u32 *p = (const u32 *)scr_base;
    s32 i;
    for (i = 0; i < scr_n / 2; i++) if (p[i]) return 0;
    return 1;
}

static void scr_clear(void)
{
    u32 *p = (u32 *)scr_base;
    s32 i;
    if (scr_base) for (i = 0; i < scr_n / 2; i++) p[i] = 0;
    scr_ok = 0;
}

static s32 scr_take(s32 each, s32 nb)          /* 글자 자리 한 장 each(u16) × nb 장 — 0 이면 잡음 */
{
    scr_each = (each + 1) & ~1; scr_n = scr_each * nb;
    scr_base = (u16 *)((SCR_TOP - (u32)scr_n * 2) & ~3u);
    if (!scr_zero()) { scr_base = 0; return 0; }
    scr_ok = 1; return 1;
}
#define SCR_BG(b) (scr_base + (b) * scr_each)

/* 게임 화면: VSync 입구(DrawOTag 루프가 돌 때만).
 * VRAM (896,0) 은 지역에 따라 게임 텍스처 자리(12-20 실기 «모르타니우스 뒤로 자막 없음» 스테이트: 3,880 화소 중 3,531 사용)
 * → 한 줄씩 «원래 내용 떠 두기 → 그 줄 올리기 → 그리기 → 되돌리기». 떠 둘 곳은 모듈 안 fbak(2.6 KB).
 *   ⛔ 예전엔 게임 RAM 0x8019FF00 을 빌렸는데(0 일 때만) 큰 지역은 레벨 자료가 거기까지 차서 필드 자막이 통째로 안 나왔음. */
static u16 fbak[40 * 32 + 16] __attribute__((aligned(4)));
static s32 sign_page = -1, sign_bx, sign_x, sign_y, sign_w, sign_h;
static s32 vis_page = -1, vis_x, vis_y, vis_w, vis_h;

static void sprts_line(s32 y0, s32 l)
{
    s32 h;
    for (h = 0; h < 2; h++) {
        pk_s[h][1] = 0x65000000u;
        pk_s[h][2] = ((u32)(y0 + l * 16) << 16) | (u32)(h * 160);
        pk_s[h][3] = (CLUT_ID << 16) | ((u32)((l * 2 + h) * 16) << 8);
        pk_s[h][4] = (16u << 16) | 160u;
    }
}

void on_vs(u32 ra)
{
    const u16 *q;
    s32 l, y0;
    u32 e1;
    RECT cr = {TEX_X, TEX_Y + 96, 16, 1};
    if (ra != RA_FIELD_VS && (s32)(VCOUNT - lastot) > 3) return;        /* DrawOTag 루프가 아님(인벤토리 «음성 끝 기다리기» VSync 등) — 인벤토리 기록은 그대로 */
    inv_has = 0; hasb[0] = hasb[1] = 0;            /* 게임 화면: 인벤토리 기록은 버림(매 프레임 다시 그림) */
    sign_page = -1;                                /* 표지판 화면을 떠남: 필드가 다시 그림 */
    vis_page = -1;
    if (scr_ok) scr_clear();
    q = cur_q();
    if (!q || !env_ok()) return;
    if (cur_cx != 120) { compose(q, 120); cur_cx = 120; }   /* 놀이 화면 0~239 가운데(HUD 패널 x 240~) */
    e1 = env_e1(); y0 = 232 - cur_lines * 16;
    draw_sync(0);
    store_image(&cr, fbak + 40 * 32); draw_sync(0);
    load_image(&cr, clut);
    for (l = 0; l < cur_lines; l++) {
        RECT tr = {TEX_X, TEX_Y + l * 32, 40, 32};
        store_image(&tr, fbak); draw_sync(0);
        load_image(&tr, pix + l * 32 * STRIDE);
        pk_a[1] = tex_e1(e1 & 0x400); pk_a[2] = 0x01000000u;
        sprts_line(y0, l);
        pk_z[1] = e1;
        link(2, 2, 1);
        ((void (*)(void *))orig_ot)(pk_a);
        draw_sync(0);
        load_image(&tr, fbak); draw_sync(0);       /* 빌린 VRAM 돌려줌 */
    }
    load_image(&cr, fbak + 40 * 32); draw_sync(0);
}

/* 인벤토리(DrawOTag 안 쓰는 화면).
 * 화면마다 VRAM 을 제각각 쓰고(아이템 그림 832~943·주문 메뉴 패널 백업 832~1023/256~440 — 실기 4·5차),
 * 정지 화면은 프레임마다 다시 안 그리고 버퍼끼리 MoveImage 로 맞춤(실기 4차), 아이템 화면은 뒷버퍼를 다시 그려 PutDispEnv 로 넘김(실기 6·7차 반짝임).
 * → 선택을 바꿔도 안 바뀌는 석상 아랫부분(x 124~316, 아래 끝 y 134)에 그림.
 *   넘기는 화면: PutDispEnv 입구(그 프레임 그리기 끝난 버퍼)에 그 버퍼에만. 정지 화면: 패드 읽기 입구에서 두 버퍼 모두.
 *   VRAM (896,0) 은 그릴 때마다 원래 내용을 RAM 에 떠 두고(StoreImage) 우리 그림 → 그린 뒤 원래 내용 다시 올림.
 *   글자 자리 배경은 버퍼마다 RAM 에(그 버퍼에 그 쪽을 처음 그릴 때 뜨고, 쪽 바뀜·끝에 되돌림). */
static s32 inv_cx = 220, inv_bot = 134, inv_xmin = 124, inv_xmax = 316, inv_one;   /* inv_one: 배경 한 장(두 버퍼 같음, 지도 화면) */

static void inv_restore(void)
{
    s32 b;
    RECT br;
    for (b = 0; b < 2; b++) if (hasb[b]) {
        br.x = b * 320 + inv_x; br.y = inv_y; br.w = inv_w; br.h = inv_h;
        load_image(&br, SCR_BG(inv_one ? 0 : b)); draw_sync(0); hasb[b] = 0;
    }
    inv_has = 0;
    if (scr_ok) scr_clear();
}

/* mask: 그릴 버퍼(1 = A(0,0), 2 = B(320,0)) */
static void inv_draw(s32 mask)
{
    const short *env = (const short *)env_ptr;
    const u16 *q;
    s32 b, l, y0;
    u32 st;
    RECT cr = {TEX_X, TEX_Y + 96, 16, 1}, br;
    if (!env) return;
    q = cur_q();
    if (!q && !inv_has) { if (scr_ok) scr_clear(); return; }
    draw_sync(0);
    if (inv_has && (!q || cur_page != inv_page)) inv_restore();   /* 지난 쪽 글자 자리 배경 되돌림 */
    if (!q) return;
    if (cur_cx != inv_cx) { compose(q, inv_cx); cur_cx = inv_cx; }
    if (!inv_has) {
        inv_x = inv_cx - (cur_maxw >> 1) - 3; inv_w = cur_maxw + 6;
        if (inv_x < inv_xmin) inv_x = inv_xmin;
        if (inv_x + inv_w > inv_xmax) inv_w = inv_xmax - inv_x;
        inv_y = inv_bot - cur_lines * 16 - 1; inv_h = cur_lines * 16 + 2;
        if (!scr_take(inv_w * inv_h, inv_one ? 1 : 2)) return;     /* 빈 RAM 없음 → 이 쪽은 안 그림 */
        inv_has = 1; inv_page = cur_page;
    }
    for (b = 0; b < 2; b++) if ((mask >> b & 1) && !hasb[b]) {   /* 그 버퍼에 처음: 배경 떠 두기(한 장이면 처음 한 번만) */
        br.x = b * 320 + inv_x; br.y = inv_y; br.w = inv_w; br.h = inv_h;
        if (!inv_one || !(hasb[0] | hasb[1])) { store_image(&br, SCR_BG(inv_one ? 0 : b)); draw_sync(0); }
        hasb[b] = 1;
    }
    y0 = inv_bot - cur_lines * 16;
    draw_sync(0);
    st = GPUSTAT;
    store_image(&cr, fbak + 40 * 32); draw_sync(0);
    load_image(&cr, clut);
    for (l = 0; l < cur_lines; l++) {
        RECT tr = {TEX_X, TEX_Y + l * 32, 40, 32};
        store_image(&tr, fbak); draw_sync(0);
        load_image(&tr, pix + l * 32 * STRIDE);
        for (b = 0; b < 2; b++) if (mask >> b & 1) {
            u32 x = (u32)b * 320;
            pk_a[1] = 0xE3000000u | x;
            pk_a[2] = 0xE4000000u | (239u << 10) | (x + 319);
            pk_a[3] = 0xE5000000u | (x & 0x7FF);
            pk_a[4] = tex_e1(st & 0x400); pk_a[5] = 0x01000000u;
            sprts_line(y0, l);
            pk_z[1] = 0xE1000000u | (st & 0x7FF) | (((st >> 15) & 1) << 11);   /* GPU 상태 그대로 되돌림 */
            pk_z[2] = 0xE3000000u | ((u32)env[1] << 10) | (u32)env[0];
            pk_z[3] = 0xE4000000u | ((u32)(env[1] + env[3] - 1) << 10) | (u32)(env[0] + env[2] - 1);
            pk_z[4] = 0xE5000000u | (((u32)env[5] & 0x7FF) << 11) | ((u32)env[4] & 0x7FF);
            link(5, 2, 4);
            ((void (*)(void *))orig_ot)(pk_a);
            draw_sync(0);
        }
        load_image(&tr, fbak); draw_sync(0);                      /* 빌린 VRAM 돌려줌 */
    }
    load_image(&cr, fbak + 40 * 32); draw_sync(0);
}

static s32 inv_mode(void)
{
    if ((s32)(VCOUNT - lastot) <= 3) { if (inv_has) { hasb[0] = hasb[1] = 0; inv_has = 0; } if (scr_ok) scr_clear(); return 0; }   /* 게임 화면 */
    return 1;
}

/* 넘기는 화면: PutDispEnv 입구 — de = 막 보여 줄 DISPENV(disp.x, disp.y) */
static u32 map_tick;
static s32 map_on;                                 /* 지도·전망 화면에 들어온 적 있음 — ⛔ map_tick 초깃값만으론 부호 넘침으로 «방금 지도» 가 늘 참(12-20 인벤토리 안 나옴) */
#define MAP_RECENT() (map_on && (s32)(VCOUNT - map_tick) <= 3)

void on_disp(const short *de, u32 ra)
{
    disp_tick = VCOUNT;
    if (ra == RA_FIELD_DISP) return;                          /* 필드 주 루프 */
    if (MAP_RECENT()) return;                                 /* 지도·전망 화면: 패드 쪽(map_pad)이 그림 */
    if (!inv_mode() || !de || de[1] != 0 || (de[0] != 0 && de[0] != 320)) return;
    inv_draw(de[0] ? 2 : 1);
}

/* 정지 화면: 패드 읽기 입구(그 회 그리기 끝난 뒤) — 두 버퍼 모두. 넘기는 화면이면 on_disp 가 함 */
/* 표지판 그림 화면: 두 버퍼에 같은 그림을 한 번 그려 두고 단추 누를 때까지 다시 안 그림(PutDispEnv·DrawOTag 없음).
 * → 보이는 버퍼에만 그림틀 아래 가운데(필드와 같은 x 120·아래 236)에 쪽마다 한 번 그림,
 *   지울 땐 반대 버퍼 같은 자리를 VRAM 복사(0x80) — 게임 RAM 안 씀(두 버퍼는 x 0 한 줄 빼고 같음 확인).
 *   화면을 떠나면 필드가 다시 그리므로 기록만 버림(on_vs). */

static void sign_erase(void)
{
    if (sign_page < 0) return;
    draw_sync(0);
    pk_a[1] = 0x80000000u;
    pk_a[2] = ((u32)sign_y << 16) | (u32)(320 - sign_bx + sign_x);
    pk_a[3] = ((u32)sign_y << 16) | (u32)(sign_bx + sign_x);
    pk_a[4] = ((u32)sign_h << 16) | (u32)sign_w;
    link(4, 0, 0);
    ((void (*)(void *))orig_ot)(pk_a);
    draw_sync(0);
    sign_page = -1;
}

static void sign_pad(void)
{
    const short *d = (const short *)disp_ptr, *env = (const short *)env_ptr;
    const u16 *q;
    s32 l, y0;
    u32 st, bx;
    RECT cr = {TEX_X, TEX_Y + 96, 16, 1};
    if (!d || !env || d[1] != 0 || (d[0] != 0 && d[0] != 320)) return;
    q = cur_q();
    if (sign_page >= 0 && (!q || cur_page != sign_page || sign_bx != d[0])) sign_erase();
    if (!q || sign_page == cur_page) return;
    bx = (u32)d[0];
    if (cur_cx != 120) { compose(q, 120); cur_cx = 120; }
    y0 = 236 - cur_lines * 16;
    sign_bx = bx; sign_x = 120 - (cur_maxw >> 1) - 3; sign_w = cur_maxw + 6;
    if (sign_x < 1) sign_x = 1;
    if (sign_x + sign_w > 240) sign_w = 240 - sign_x;
    sign_y = y0 - 1; sign_h = cur_lines * 16 + 2;
    draw_sync(0);
    st = GPUSTAT;
    store_image(&cr, fbak + 40 * 32); draw_sync(0);
    load_image(&cr, clut);
    for (l = 0; l < cur_lines; l++) {
        RECT tr = {TEX_X, TEX_Y + l * 32, 40, 32};
        store_image(&tr, fbak); draw_sync(0);
        load_image(&tr, pix + l * 32 * STRIDE);
        pk_a[1] = 0xE3000000u | bx;
        pk_a[2] = 0xE4000000u | (239u << 10) | (bx + 319);
        pk_a[3] = 0xE5000000u | (bx & 0x7FF);
        pk_a[4] = tex_e1(st & 0x400); pk_a[5] = 0x01000000u;
        sprts_line(y0, l);
        pk_z[1] = 0xE1000000u | (st & 0x7FF) | (((st >> 15) & 1) << 11);   /* GPU 상태 그대로 되돌림 */
        pk_z[2] = 0xE3000000u | ((u32)env[1] << 10) | (u32)env[0];
        pk_z[3] = 0xE4000000u | ((u32)(env[1] + env[3] - 1) << 10) | (u32)(env[0] + env[2] - 1);
        pk_z[4] = 0xE5000000u | (((u32)env[5] & 0x7FF) << 11) | ((u32)env[4] & 0x7FF);
        link(5, 2, 4);
        ((void (*)(void *))orig_ot)(pk_a);
        draw_sync(0);
        load_image(&tr, fbak); draw_sync(0);
    }
    load_image(&cr, fbak + 40 * 32); draw_sync(0);
    sign_page = cur_page;
}

/* 경치 그림 화면: 24비트 화면이라 GPU 로 못 그림 → CPU 로 화소를 찍음.
 * 글자 자리 24비트 화소를 정지 화면 빌린 RAM(scr_take, 레벨 버퍼 끝)에 떠 두고(= 지울 때 배경),
 * 줄마다 그 사본에 글자(몸통 흰색·테두리 검정)를 찍어 fbak 에서 한 줄씩 LoadImage. 화면 아래 가운데(x 160, HUD 없음). */
static void vis_erase(void)
{
    RECT r;
    if (vis_page < 0) return;
    r.x = vis_x * 3 / 2; r.y = vis_y; r.w = vis_w * 3 / 2; r.h = vis_h;
    draw_sync(0); load_image(&r, scr_base); draw_sync(0);
    scr_clear(); vis_page = -1;
}

static void vista_pad(void)
{
    const u8 *d = (const u8 *)disp_ptr;
    const u16 *q;
    u8 *row = (u8 *)fbak;
    s32 yy, x, y0;
    RECT r;
    if (!d || !d[17]) return;                                /* DISPENV.isrgb24 */
    q = cur_q();
    if (vis_page >= 0 && (!q || cur_page != vis_page)) vis_erase();
    if (!q || vis_page == cur_page) return;
    if (cur_cx != 160) { compose(q, 160); cur_cx = 160; }
    vis_x = (160 - (cur_maxw >> 1) - 4) & ~3; vis_w = (cur_maxw + 12) & ~3;   /* 4 화소 단위(하프워드 짝수) */
    if (vis_x < 0) vis_x = 0;
    if (vis_x + vis_w > 320) vis_w = 320 - vis_x;
    y0 = 236 - cur_lines * 16; vis_y = y0 - 1; vis_h = cur_lines * 16 + 2;
    if (!scr_take((3 * vis_w * vis_h + 1) / 2, 1)) return;
    r.x = vis_x * 3 / 2; r.y = vis_y; r.w = vis_w * 3 / 2; r.h = vis_h;
    draw_sync(0); store_image(&r, scr_base); draw_sync(0);
    for (yy = 0; yy < vis_h; yy++) {
        const u8 *src = (const u8 *)scr_base + yy * vis_w * 3;
        s32 ly = vis_y + yy - y0, ln = ly >> 4, gy = ly & 15;
        RECT rr;
        for (x = 0; x < vis_w * 3; x++) row[x] = src[x];
        if (ly >= 0 && ln < cur_lines)
            for (x = 0; x < vis_w; x++) {
                s32 lx = vis_x + x, half = lx >= 160, col = lx - half * 160, v;
                const u8 *p = pix + ((ln * 2 + half) * 16 + gy) * STRIDE + (col >> 1);
                v = (col & 1) ? (*p >> 4) : (*p & 15);
                if (v == 1) row[x * 3] = row[x * 3 + 1] = row[x * 3 + 2] = 8;
                else if (v >= 2) row[x * 3] = row[x * 3 + 1] = row[x * 3 + 2] = 248;
            }
        rr.x = vis_x * 3 / 2; rr.y = vis_y + yy; rr.w = vis_w * 3 / 2; rr.h = 1;
        load_image(&rr, row); draw_sync(0);
    }
    vis_page = cur_page;
}

void on_pad(u32 ra)
{
    const short *d = (const short *)disp_ptr;
    if (ra == RA_FIELD_PAD) return;                           /* 필드 주 루프 */
    if (ra == RA_SIGN_PAD) { sign_pad(); return; }
    if (ra == RA_VISTA_PAD) { vista_pad(); return; }
    if (ra == RA_MAP_PAD) {                                   /* 지도·전망: 두 버퍼 같은 자리(필드 자리)에 프레임마다, 배경 한 장 */
        const short *d = (const short *)disp_ptr;
        if (VCOUNT == inv_tick) return;
        inv_tick = VCOUNT;
        if (!MAP_RECENT()) {                                  /* 들어옴: 인벤토리 기록 버리고 자리 바꿈 */
            if (inv_has) inv_restore();
            hasb[0] = hasb[1] = 0; inv_has = 0;
        }
        map_tick = VCOUNT; map_on = 1;
        if (!d || d[1] != 0 || (d[0] != 0 && d[0] != 320)) return;
        inv_cx = 120; inv_bot = 236; inv_xmin = 1; inv_xmax = 240; inv_one = 1;
        inv_draw(3);
        return;
    }
    if (inv_one) {                                            /* 지도에서 인벤토리로: 자리 되돌림 */
        if (inv_has) inv_restore();
        hasb[0] = hasb[1] = 0; inv_has = 0;
        inv_cx = 220; inv_bot = 134; inv_xmin = 124; inv_xmax = 316; inv_one = 0;
    }
    if (!inv_mode() || !d || VCOUNT == inv_tick) return;
    inv_tick = VCOUNT;
    if ((s32)(VCOUNT - disp_tick) <= 3) return;
    if ((d[0] != 0 && d[0] != 320) || d[1] != 0) return;     /* 화면 버퍼 두 장 (0,0)·(320,0) 일 때만 */
    inv_draw(3);
}
