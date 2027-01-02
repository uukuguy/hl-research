/* 19 x 19. No suicide, positional superko, area, komi 7.5.
 * One instance holds one game. No opening book or calls into a neural engine. */
#include "features.h"

enum { N = 361, MAX_PLY = 1536 };
typedef unsigned char Byte;
typedef unsigned short Point;
typedef struct {
    int n, libs, color;
    Point stones[N], air[N];
} Chain;

static Byte past[MAX_PLY + 1][N], *board;
static int ply, passed, stones[MAX_PLY + 1], last[MAX_PLY], ready;
static int nb[N][4], degree[N], region[N], group[N], ng, edge[N], diag[N];
static Byte distance[N][N], axis[N][N];
static Point nearby[N][225];
static int nn[N];
static Chain chain[N];
static Byte x[N + 1][FEATURE_COUNT], legal[N + 1];
static int blocked[N + 1], territory[3], captured[3];
static float scores[N + 1];
static int lo(int a, int b) { return a < b ? a : b; }
static int hi(int a, int b) { return a > b ? a : b; }
static int absval(int a) { return a < 0 ? -a : a; }
static Byte clamp(int a) { return (Byte)lo(255, hi(0, a)); }

static void geometry(void) {
    for (int p = 0; p < N; p++) {
        int r = p / 19, c = p % 19, a = lo(c, 18 - c), b = lo(r, 18 - r);
        edge[p] = lo(a, b);
        diag[p] = hi(a, b);
        if (r > 0) nb[p][degree[p]++] = p - 19;
        if (r < 18) nb[p][degree[p]++] = p + 19;
        if (c > 0) nb[p][degree[p]++] = p - 1;
        if (c < 18) nb[p][degree[p]++] = p + 1;
        for (int q = 0; q < N; q++) {
            int dx = absval(c - q % 19), dy = absval(r - q / 19);
            distance[p][q] = hi(dx, dy);
            axis[p][q] = lo(dx, dy);
            if (q != p && distance[p][q] <= 7) nearby[p][nn[p]++] = q;
        }
    }
}

void reset(void) {
    if (!degree[0]) geometry();
    ply = passed = ready = stones[0] = captured[1] = captured[2] = 0;
    board = past[0];
    for (int p = 0; p < N; p++)
        board[p] = 0;
}

/* Label every connected component. For stones, keep distinct liberties.
 * For empty space, the set of bordering colors gives raw area ownership. */
static void label(void) {
    ng = 0;
    int seen[N];
    for (int p = 0; p < N; p++)
        seen[p] = group[p] = -1;
    territory[0] = territory[1] = territory[2] = 0;
    for (int p = 0; p < N; p++) {
        if (group[p] >= 0) continue;
        int id = ng++, border = 0, color = board[p];
        Chain *g = &chain[id];
        g->n = 1;
        g->color = color;
        g->stones[0] = p;
        g->libs = 0;
        group[p] = id;
        for (int j = 0; j < g->n; j++) {
            int q = g->stones[j];
            for (int k = 0; k < degree[q]; k++) {
                int a = nb[q][k];
                if (board[a] == color) {
                    if (group[a] < 0) {
                        group[a] = id;
                        g->stones[g->n++] = a;
                    }
                } else if (!board[a]) {
                    if (seen[a] != id) {
                        seen[a] = id;
                        g->air[g->libs++] = a;
                    }
                } else
                    border |= board[a];
            }
        }
        int owner = color ? color : (border == 3 ? 0 : border);
        territory[owner] += g->n;
        for (int j = 0; j < g->n; j++)
            region[g->stones[j]] = owner;
    }
}

/* A hash collision must never veto a legal move. Compare all 361 cells
 * whenever the number of stones and the newly occupied point match. */
static int repeats(int p, int us, int taken) {
    int count = stones[ply] + 1 - taken;
    for (int t = ply - 1; t >= 0; t--) {
        if (stones[t] != count || past[t][p] != us) continue;
        int q = 0;
        for (; q < N; q++) {
            int v = board[q];
            if (q == p)
                v = us;
            else if (v && v != us && chain[group[q]].libs == 1 && chain[group[q]].air[0] == p)
                v = 0;
            if (past[t][q] != v) break;
        }
        if (q == N) return 1;
    }
    return 0;
}

static int has(const int *a, int n, int value) {
    for (int j = 0; j < n; j++)
        if (a[j] == value) return 1;
    return 0;
}

/* Compute the exact liberties of a hypothetical move without copying the
 * entire board. Stones taken count as liberties only where they touch us. */
static int move_info(int p, int us, int prior, Byte *f) {
    int ids[4], num = 0, taken = 0, size = 1, libs = 0;
    Byte free_point[N] = {0};
    int minlib[2] = {N + 1, N + 1}, nextlib[2] = {N + 1, N + 1}, maxlib[2] = {0, 0};
    int save = 0, threaten = 0, extend = 0, enemy = 0, totalair[2] = {0, 0};
    for (int j = 0; j < degree[p]; j++) {
        int a = nb[p][j];
        if (!board[a]) {
            free_point[a] = 1;
            libs++;
            f[FREE_TOUCH]++;
            continue;
        }
        int opp = board[a] != us;
        f[OUR_TOUCH + opp]++;
        int id = group[a];
        if (has(ids, num, id)) continue;
        ids[num++] = id;
        Chain *g = &chain[id];
        int count = g->libs;
        f[CONNECT + opp]++;
        if (count <= minlib[opp]) {
            nextlib[opp] = minlib[opp];
            minlib[opp] = count;
        } else
            nextlib[opp] = lo(nextlib[opp], count);
        maxlib[opp] = hi(maxlib[opp], count);
        totalair[opp] += count;
        if (prior == id) f[LAST_CHAIN] = clamp(g->n);
        if (opp) {
            enemy += g->n;
            if (count == 1) {
                taken += g->n;
                f[CAP_CHAINS]++;
                if (prior == id) f[CAP_LAST] = 1;
                f[BIG_CAPTURE] = clamp(hi(f[BIG_CAPTURE], g->n));
            } else if (count == 2) {
                threaten += g->n;
                f[ATARI_CHAINS]++;
                if (prior == id) f[ATARI_LAST] = 1;
                f[BIG_ATARI] = clamp(hi(f[BIG_ATARI], g->n));
            }
        } else {
            size += g->n;
            if (count == 1) {
                f[SAVE_CHAINS]++;
                save += g->n;
                f[BIG_SAVE] = clamp(hi(f[BIG_SAVE], g->n));
                if (prior >= 0) {
                    for (int k = 0; k < degree[last[ply - 1]]; k++)
                        if (group[nb[last[ply - 1]][k]] == id) f[SAVE_LAST] = 1;
                }
            } else if (count == 2)
                extend += g->n;
        }
    }
    for (int j = 0; j < num; j++) {
        Chain *g = &chain[ids[j]];
        if (g->color == us) {
            for (int k = 0; k < g->libs; k++) {
                int a = g->air[k];
                if (a != p && !free_point[a]) {
                    free_point[a] = 1;
                    libs++;
                }
            }
        } else if (g->libs == 1) {
            for (int k = 0; k < g->n; k++) {
                int a = g->stones[k];
                for (int s = 0; s < degree[a]; s++) {
                    int b = nb[a][s];
                    if (b == p || (board[b] == us && has(ids, num, group[b]))) {
                        libs++;
                        break;
                    }
                }
            }
        }
    }
    if (!libs) return 2;
    if (repeats(p, us, taken)) return 3;
    for (int k = 0; k < 2; k++) {
        f[OUR_MIN_LIB + k] = minlib[k] > N ? 0 : clamp(minlib[k]);
        f[OUR_SECOND_LIB + k] = nextlib[k] > N ? 0 : clamp(nextlib[k]);
        f[OUR_MAX_LIB + k] = clamp(maxlib[k]);
        f[OUR_AIR + k] = clamp(totalair[k]);
    }
    f[LIB_AFTER] = clamp(libs);
    f[SIZE_AFTER] = clamp(size);
    f[OUR_SIZE] = clamp(size - 1);
    f[THEIR_SIZE] = clamp(enemy);
    f[CAPTURE] = clamp(taken);
    f[SAVE] = clamp(save);
    f[ATARI] = clamp(threaten);
    f[EXTEND] = clamp(extend);
    f[SELF_ATARI] = libs == 1;
    f[SNAPBACK_RISK] = libs == 1 && taken == 1 && size > 1;
    f[KO_SHAPE] = libs == 1 && taken == 1 && size == 1;
    f[CUT_PAIR] = f[CUT] > 1 && f[CONNECT] > 0;
    f[JOIN_PAIR] = f[CONNECT] > 1 && f[CUT] > 0;
    f[ESCAPE_AIR] = clamp(libs - f[OUR_MAX_LIB]);
    f[OTHER_ESCAPE] = clamp(libs - f[THEIR_MAX_LIB]);
    f[OUR_SURROUND] = region[p] == us;
    f[THEIR_SURROUND] = region[p] == 3 - us;
    f[OPEN_SIDE] = degree[p] == 4 && libs >= 3;
    f[FACING_LIB] = clamp(libs * 8 / (size + 1));
    f[LENGTH_LIB] = clamp(enemy * 8 / (f[THEIR_AIR] + 1));
    return 0;
}

static void pattern(int p, int us, Byte *f) {
    int near[2] = {8, 8}, air[2] = {0, 0}, weak[2] = {0, 0};
    for (int k = 0; k < nn[p]; k++) {
        int q = nearby[p][k];
        if (!board[q]) continue;
        int opp = board[q] != us, d = distance[p][q], s = axis[p][q];
        const Chain *g = &chain[group[q]];
        near[opp] = lo(near[opp], d);
        air[opp] += (8 - d) * (8 - d);
        if (d <= 3) {
            if (g->libs == 1) weak[opp]++;
            if (g->libs <= 2) f[OUR_LOOSE + opp]++;
        }
        if (d == 1 && s == 1) {
            f[OUR_DIAG + opp]++;
            if (g->libs <= 2) f[OUR_DIAG_WEAK + opp]++;
            for (int j = 0; j < degree[p]; j++) {
                if (group[nb[p][j]] == group[q]) {
                    f[OUR_DIAG_SAME + opp]++;
                    break;
                }
            }
        } else if (d == 2)
            f[OUR_JUMP + 2 * s + opp]++;
        else if (d == 3) {
            f[OUR_RING3 + opp]++;
            if (s <= 1) f[OUR_TWO_SPACE + 2 * s + opp]++;
        } else if (d == 4)
            f[OUR_RING4 + opp]++;
        else if (d >= 5)
            f[OUR_5_TO_7 + opp]++;
    }
    for (int k = 0; k < 2; k++) {
        f[OUR_NEAR + k] = near[k];
        f[OUR_PRESSURE + k] = clamp(air[k] / 10);
        f[OUR_ATARI + k] = clamp(weak[k]);
    }
    f[BALANCE] = clamp(128 + (air[0] - air[1]) / 9);
    f[LOCAL_CAPTURE] = weak[1] > 0 && f[CAPTURE] > 0;
    f[LOCAL_DANGER] = weak[0] > 0 && f[SAVE] > 0;
    f[EYE] = f[OUR_TOUCH] == degree[p] && f[THEIR_DIAG] <= (edge[p] ? 1 : 0);
    int closest = 20;
    for (int j = 0; j < 8; j++) {
        int m = ply > j ? last[ply - j - 1] : N;
        int d = m == N ? 20 : distance[p][m], a = m == N ? 20 : axis[p][m];
        if (j < 2) {
            f[LAST_DIST + 2 * j] = d;
            f[LAST_AXIS + 2 * j] = a;
            f[LAST_NEAR + j] = d <= 2;
        } else
            f[DIST3 + j - 2] = d;
        closest = lo(closest, d);
        if (j == 3) f[CLOSEST_4] = closest;
    }
    f[CLOSEST_8] = closest;
}

int terminal(void) { return passed >= 2 || ply >= MAX_PLY; }
int turn(void) { return ply; }
int takes(int color) { return color == 1 || color == 2 ? captured[color] : 0; }
const Byte *position(void) { return board; }
const Byte *allowed(void) { return legal; }
const Byte *features(void) { return x[0]; }
int width(void) { return FEATURE_COUNT; }
static void prepare(void) {
    if (ready) return;
    int us = 1 + (ply & 1);
    label();
    int prior = ply && last[ply - 1] != N ? group[last[ply - 1]] : -1;
    for (int p = 0; p <= N; p++) {
        Byte *f = x[p];
        for (int j = 0; j < FEATURE_COUNT; j++)
            f[j] = 0;
        legal[p] = 0;
        if (terminal()) {
            blocked[p] = 4;
            continue;
        }
        if (p < N && board[p]) {
            blocked[p] = 1;
            continue;
        }
        f[PASS] = p == N;
        f[PLY_HALF] = clamp(ply / 2);
        f[EMPTY_HALF] = (N - stones[ply]) / 2;
        f[LAST_PASS] = passed > 0;
        if (p < N) {
            f[EDGE] = edge[p];
            f[LONG_EDGE] = diag[p];
            f[CORNER_STAR] = edge[p] == 3 && diag[p] == 3;
            f[CORNER_34] = edge[p] == 2 && diag[p] == 3;
            blocked[p] = move_info(p, us, prior, f);
            if (blocked[p]) continue;
            pattern(p, us, f);
        }
        legal[p] = 1;
        blocked[p] = 0;
    }
    ready = 1;
}

int study(void) {
    prepare();
    return 1;
}
int reason(int p) {
    prepare();
    return p >= 0 && p <= N ? blocked[p] : 5;
}
int area(int color) {
    prepare();
    return color >= 0 && color <= 2 ? territory[color] : 0;
}
int play(int p) {
    if (p < 0 || p > N) return 0;
    prepare();
    if (!legal[p]) return 0;
    int us = 1 + (ply & 1);
    Byte *next = past[ply + 1];
    stones[ply + 1] = stones[ply];
    for (int q = 0; q < N; q++)
        next[q] = board[q];
    if (p == N)
        passed++;
    else {
        next[p] = us;
        stones[ply + 1]++;
        passed = 0;
        for (int j = 0; j < degree[p]; j++) {
            int q = nb[p][j];
            if (next[q] != 3 - us) continue;
            Chain *g = &chain[group[q]];
            if (g->libs == 1) {
                for (int k = 0; k < g->n; k++)
                    next[g->stones[k]] = 0;
                stones[ply + 1] -= g->n;
                captured[us] += g->n;
            }
        }
    }
    last[ply] = p;
    ply++;
    board = next;
    ready = 0;
    return 1;
}

#include "baseline.h"
#ifndef TRAINING
#ifndef HEADER_NAME
#define HEADER_NAME "policy.h"
#endif
#include HEADER_NAME
#endif

/* The learned function scores ONE legal move. Neither training code nor
 * a serialized model is needed here. Scores are logits, not win rates. */
const float *rank_moves(int use_teacher_code) {
    prepare();
    for (int p = 0; p <= N; p++) {
        scores[p] = -1e9f;
        if (!legal[p]) continue;
#ifdef TRAINING
        (void)use_teacher_code;
        scores[p] = manual(x[p]);
#else
        scores[p] = use_teacher_code ? learned(x[p]) : manual(x[p]);
#endif
    }
    return scores;
}

int best(int learned_policy) {
    if (terminal()) return -1;
    rank_moves(learned_policy);
    int pick = 0;
    for (int p = 1; p <= N; p++)
        if (scores[p] > scores[pick]) pick = p;
    return pick;
}
