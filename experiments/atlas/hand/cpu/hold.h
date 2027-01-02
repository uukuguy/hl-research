/* A new target picks one movement before its first action. This program is open loop. */
typedef struct { unsigned index; double prev[3]; } hl_state;

int hl_step(hl_state *s, const double *o, unsigned t, double *out) {
    if (!s || !o || !out || !valid_obs(o)) return -1;
    const unsigned n = sizeof parameters / 77;
    double dx=o[36]-s->prev[0], dy=o[37]-s->prev[1], dz=o[38]-s->prev[2];
    if (!t || dx*dx+dy*dy+dz*dz>1e-6) {
        double best=1e9;
        for (unsigned i=0; i<n; ++i) {
            const uint8_t *p=parameters+i*76;
            double e[3];
            for (int j=0;j<3;++j) e[j]=signed_byte(p[j])/127.-o[36+j];
            double d=sqrt(dot3(e,e)), bound=d+p[3]/640.;
            double rank=bound<sqrt(.1) ? d+parameters[n*76+i]/640. : 3.+bound;
            if (rank<best) { s->index=i; best=rank; }
        }
        memcpy(s->prev,o+36,sizeof s->prev);
    }
    if (s->index>=n) return -2;
    unsigned offset=s->index*76+4+24*(t<9 ? 0 : t<25 ? 1 : 2);
    for (int j=0;j<24;++j) out[j]=signed_byte(parameters[offset+j])/127.;
    return 0;
}
