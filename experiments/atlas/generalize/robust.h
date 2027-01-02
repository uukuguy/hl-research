/* Pick once, from the goal and measured initial xy error. Never read mass, current
 * motor calibration or hidden simulator state. One row per movement:
 *   47 outcomes x 4 bytes [mean direction (3), conservative radius (1)]
 *   3 x 24 int8 actuator commands.
 * Order: neutral, light, heavy, displaced, biased, displaced+biased light/heavy. */
typedef struct { unsigned row; } hl_state;
enum { PROFILE = 47, WIDTH = 4*PROFILE+72 };

static double distance_bound(const uint8_t *p,const double *goal) {
    double e[3];
    for (int j=0;j<3;++j) e[j]=signed_byte(p[j])/127.-goal[j];
    return sqrt(dot3(e,e))+p[3]/640.;
}
static double loss(const uint8_t *p,const double *goal) {
    if (p[3]==255) return 1.;
    double d=distance_bound(p,goal);
    /* Soft penalty before exhausting the simulator's angular tolerance. */
    double extra=d>.18 ? 1.8*(d-.18) : 0.;
    double v=d+extra+(d>=.304 ? .27 : 0.);
    return v<1. ? v : 1.;
}
static double max2(double a,double b) { return a>b ? a : b; }

static unsigned select_row(const double *o) {
    const double *g=o+36;
    const double c[]={1.,.86602540378443865,.5,0.,-.5,-.86602540378443865,
                      -1.,-.86602540378443865,-.5,0.,.5,.86602540378443865};
    double x=o[39],y=o[40],r=sqrt(x*x+y*y);
    double z=r>.00186 ? 1. : r/.00186;
    double w[12],sum=0.;
    for (int j=0;j<12;++j) {
        double alignment=r>1.e-10 ? (x*c[j]+y*c[(j+9)%12])/r : 0.;
        double weight=max2(0.,alignment-.70);
        w[j]=weight*weight+.003;
        sum+=w[j];
    }
    unsigned best=0;
    double cost=1.e6;
    for (unsigned i=0;i<sizeof parameters/WIDTH;++i) {
        const uint8_t *p=parameters+i*WIDTH;
        double d=distance_bound(p,g);
        if (d>=.315 && cost<1.) continue;
        double bias=0.,tail=0.;
        for (int j=15;j<23;++j) {
            double e=loss(p+4*j,g);
            bias+=e;
            tail=max2(tail,e);
        }
        double light=loss(p+4,g), heavy=loss(p+8,g);
        double a=.14*loss(p,g)+.30*bias/8.+.11*tail
                +.14*(light+heavy)+.17*max2(light,heavy);
        double b=0.;
        if (z>0.) {
            for (int j=0;j<12;++j) {
                double direct=loss(p+4*(j+3),g);
                double low=loss(p+4*(j+23),g);
                double high=loss(p+4*(j+35),g);
                b+=w[j]*(.41*direct+.19*(low+high)+.21*max2(low,high));
            }
            b/=sum;
        }
        double score=(d<.315 ? 0. : 2.+d)+a+z*.86*(b-a);
        if (score<cost) { best=i;cost=score; }
    }
    return best;
}

int hl_step(hl_state *s,const double *o,unsigned t,double *out) {
    if (!s || !o || !out || !valid_obs(o)) return -1;
    if (!t) s->row=select_row(o)+1;
    if (!s->row || s->row>sizeof parameters/WIDTH) return -2;
    const uint8_t *p=parameters+(s->row-1)*WIDTH+4*PROFILE+24*(t<9 ? 0 : t<25 ? 1 : 2);
    for (int i=0;i<24;++i) out[i]=signed_byte(p[i])/127.;
    return 0;
}
