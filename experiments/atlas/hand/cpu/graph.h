/* Retrieve a maneuver conditional on the previous one when the target changes.
 * No look-ahead and no simulator. Keep the final pose when there is no next edge. */
typedef struct {
    unsigned node, start;
    double last[3];
} hl_state;
static unsigned read16(const uint8_t *p) {
    return p[0]+256u*p[1];
}
static const uint8_t *record_at(unsigned id, unsigned nr) {
    return parameters+6+(id<nr ? id*80u : nr*80u+(id-nr)*55u);
}
int hl_step(hl_state *s,const double *o,unsigned t,double *out) {
    if (!s || !o || !out || !valid_obs(o)) return -1;
    const unsigned roots=read16(parameters), count=read16(parameters+4);
    if (!roots || roots>count || 6+roots*80+(count-roots)*55!=sizeof parameters) return -2;
    if (!t) memset(s,0,sizeof *s);
    if (s->node>=count || s->start>t) return -3;
    const double *goal=o+36;
    if (!t || dot3(goal,s->last)<.999) {
        const uint8_t *prev=record_at(s->node,roots);
        const unsigned head=t ? read16(prev+4) : 0;
        const unsigned num=t ? prev[6] : roots;
        if (head+num>count) return -4;
        double best=1e9;
        for (unsigned id=head;id<head+num;++id) {
            const uint8_t *p=record_at(id,roots);
            double e[3];
            for (int j=0;j<3;++j) e[j]=signed_byte(p[j])/127.-goal[j];
            double d=sqrt(dot3(e,e)), merit=d+p[3]/256.;
            if (!t && d+p[7]/640.>=sqrt(.1)) merit=2.+(d+p[7]/640.);
            if (merit<best) { s->node=id; s->start=t; best=merit; }
        }
        memcpy(s->last,goal,sizeof s->last);
    }
    const unsigned age=t-s->start;
    const uint8_t *p=record_at(s->node,roots);
    p+=s->node<roots ? 8+24*(age<9?0:age<25?1:2) : 7+24*(age<12?0:1);
    for (int j=0;j<24;++j) out[j]=signed_byte(p[j])/127.;
    return 0;
}
