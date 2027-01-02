/* The winning stateful feedback program. Units and gains are fixed at compile time.
 * Read little-endian binary32 safely. The matrix is stored in signed bytes. */
typedef struct {
    double prev[3], past[3], goal[3], offset[3];
    double k[39][24], trim[24], mu[39], p[19];
} hl_state;

static double f32(unsigned pos) {
    const uint8_t *a=parameters+pos;
    const uint32_t bits=((uint32_t)a[3]<<24)|((uint32_t)a[2]<<16)|((uint32_t)a[1]<<8)|a[0];
    float x;
    memcpy(&x,&bits,4);
    return x;
}
static double clip(double a,double lim) { return a>lim?lim:(a< -lim ? -lim:a); }
static void prepare(hl_state *s) {
    for (int j=0;j<19;++j) s->p[j]=f32(1276+4*j);
    for (int j=0;j<24;++j) s->trim[j]=signed_byte(parameters[316+j])*f32(312);
    for (int i=0;i<39;++i) {
        s->mu[i]=f32(4*i);
        double scale=f32(156+4*i);
        double gain=(i<24)?s->p[10]:((i>=27 && i<33)?s->p[9]:1.);
        for (int j=0;j<24;++j)
            s->k[i][j]=signed_byte(parameters[340+24*i+j])/scale*gain;
    }
}
int hl_step(hl_state *s, const double *o, unsigned t, double *out) {
    if (!s || !o || !out || !valid_obs(o)) return -1;
    if (sizeof(float)!=4 || sizeof parameters!=1352) return -2;
    const double *g=o+36, *v=o+33;
    if (!t) {
        memset(s,0,sizeof *s);
        prepare(s);
        memcpy(s->goal,g,sizeof s->goal);
        memcpy(s->past,v,sizeof s->past);
    }
    const double *p=s->p;
    if (p[0]<=0) return -3;
    int changed=dot3(s->prev,g)<.999;
    for (int i=0;i<3;++i) {
        if (changed) s->offset[i]*=p[6];
        s->prev[i]=g[i];
        s->goal[i]+=p[0]*(g[i]-s->goal[i]);
    }
    double norm=sqrt(dot3(s->goal,s->goal));
    if (norm<1e-12) return -4;
    double command[3],err[3];
    for (int i=0;i<3;++i) {
        command[i]=s->goal[i]/=norm;
        err[i]=command[i]-v[i];
    }
    if (t>=p[7]) {
        double along=dot3(err,s->goal);
        for (int i=0;i<3;++i) {
            err[i]-=along*s->goal[i];
            s->offset[i]=clip(p[1]*s->offset[i]+p[2]*err[i],p[4]);
        }
        double leak=p[8]*dot3(s->offset,s->goal);
        for (int i=0;i<3;++i) {
            s->offset[i]-=leak*s->goal[i];
            command[i]+=s->offset[i]+p[3]*err[i]-p[12]*(v[i]-s->past[i]);
        }
        double scale=1.+p[5]*(sqrt(dot3(command,command))-1.);
        for (int i=0;i<3;++i) command[i]=command[i]/scale*p[13+i]+p[16+i];
    }
    memcpy(s->past,v,sizeof s->past);
    memcpy(out,s->trim,sizeof s->trim);
    for (int i=0;i<39;++i) {
        double x=(i<36 ? o[i] : v[i-36]-command[i-36])-s->mu[i];
        for (int j=0;j<24;++j) out[j]+=x*s->k[i][j];
    }
    for (int j=0;j<24;++j) out[j]=clip(p[11]*out[j],1.);
    return 0;
}
