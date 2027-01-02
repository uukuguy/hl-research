/* Predefined control. Save and capture, extend weak chains, avoid filling
 * eyes and try to play near the last move. No teacher probabilities. */
static float manual(const Byte *f) {
    if (f[PASS]) return f[EMPTY_HALF] < 60 ? 0.0f : -5.0f;
    float score = 0.0f;
    if (f[CORNER_STAR] && f[OUR_NEAR] >= 4 && f[THEIR_NEAR] >= 4) score += 5.0f;
    score += 2.5f * lo(f[CAPTURE], 6) + 2.0f * lo(f[SAVE], 5);
    score += 1.4f * lo(f[ATARI], 3) + 0.55f * lo(f[EXTEND], 3);
    score += 0.34f * lo(f[LIB_AFTER], 5) + 0.75f * (f[CUT_PAIR] + f[JOIN_PAIR]);
    if (f[LAST_DIST] <= 2) score += 0.9f;
    if (f[EDGE] >= 2 && f[EDGE] <= 3) score += 0.75f;
    if (f[EDGE] == 0) score -= 1.4f;
    if (f[OUR_PRESSURE] + f[THEIR_PRESSURE] > 115) score -= 1.0f;
    if (f[SELF_ATARI] && !f[CAPTURE]) score -= 10.0f;
    if (f[EYE] || f[OUR_SURROUND]) score -= 20.0f;
    if (f[THEIR_SURROUND] && !f[CAPTURE]) score -= 9.0f;
    return score;
}
