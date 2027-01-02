/* C99 equivalent of the WebAssembly step. The high byte identifies the selected row.
 * Use the low 24 bits as the motor mask, with zero = -1 and one = +1. */
typedef struct { unsigned index; } hl_state;

static uint32_t choose(double gx,double gy,double gz, unsigned t) {
    double best=1e30;
    unsigned row=0;
    for (unsigned i=0; i<sizeof parameters; i+=12) {
        double x=gx*127.-signed_byte(parameters[i]);
        double y=gy*127.-signed_byte(parameters[i+1]);
        double z=gz*127.-signed_byte(parameters[i+2]);
        double d=x*x+y*y+z*z;
        if (d<best) { row=i; best=d; }
    }
    const uint8_t *a=parameters+row+(t<9?3:t<25?6:9);
    return ((row/12)<<24) | (a[2]<<16) | (a[1]<<8) | a[0];
}
int hl_step(hl_state *s, const double *o, unsigned t, double *out) {
    if (!s || !o || !out || !valid_obs(o)) return -1;
    uint32_t mask=choose(o[36],o[37],o[38],t);
    s->index=mask>>24;
    for (int j=0;j<24;++j) out[j]=(mask>>j)&1 ? 1. : -1.;
    return 0;
}
