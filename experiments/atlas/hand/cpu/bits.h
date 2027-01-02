/* One bit per motor per phase. Each row starts with a center and an error radius. */
typedef struct { unsigned index; double prev[3]; } hl_state;
int hl_step(hl_state *s, const double *o, unsigned t, double *out) {
    if (!s || !o || !out || !valid_obs(o)) return -1;
    const unsigned n = sizeof parameters / 13;
    double dx=o[36]-s->prev[0], dy=o[37]-s->prev[1], dz=o[38]-s->prev[2];
    if (!t || dx*dx+dy*dy+dz*dz>1e-6) {
        double best=1e9;
        for (unsigned i=0; i<n; ++i) {
            const uint8_t *p=parameters+i*13;
            double e[3];
            for (int j=0;j<3;++j) e[j]=signed_byte(p[j])/127.-o[36+j];
            double bound=sqrt(dot3(e,e))+p[3]/640.;
            if (bound<best) { s->index=i; best=bound; }
        }
        memcpy(s->prev,o+36,sizeof s->prev);
    }
    if (s->index>=n) return -2;
    const uint8_t *phase=parameters+s->index*13+4+(t<9?0:t<25?3:6);
    for (int j=0;j<24;++j) out[j]=(phase[j/8]>>(j%8))&1 ? 1. : -1.;
    return 0;
}
