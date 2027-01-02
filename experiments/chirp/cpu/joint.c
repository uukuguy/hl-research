/* CHIRP / CPU detector. No heap allocation or external signal files.
   Compile as C99 with -O3 -ffp-contract=off -fno-math-errno, or as Wasm.
   Write two finite whitened 8 s arrays at 2048 Hz (H1 then L1) to input().
   Call run(). It returns the peak index in the 512 Hz response array.
   The time for index j is (j + 0.5) / 512 seconds. Single instance per thread. */
#define N 16384
#define M 4096
#define B 2560
#define K 24
#define TAU 6.2831853071795864769

static float clip(float);
/* Auto-generated chirp rule. Phase in radians, frequency in hertz. */
static float law(int b, double r, float f, double *phase) {
    static const unsigned char w[33]={32,19,10,27,51,55,59,64,59,50,43,39,36,33,30,28,27,25,24,23,22,21,19,18,17,16,15,13,11,9,7,5,5};
    (void)b;
    int k=b<6?10:b<12?9:8;
    double q=k*.25, y=__builtin_sqrt(__builtin_sqrt(80./f)), v=r;
    for (int i=0;i<(k<0?-k:k);++i) v*=y;
    *phase=v/q;
    float pos=f/10;
    int j=(int)pos;
    float a=w[j]+(pos-j)*(w[j+1]-w[j]);
    return a*clip((320-f)*(6.f/320))*clip((float)(6-10*v/(TAU*f)));
}

typedef struct { float r,i; } Pair;
static Pair tw[N/2], spectrum[N], sites[2][B], wave[M], kernel[K][B];
static float signals[2][N], peak[2][M], result[M], which[M];
static int ready;

float *input(void) {return signals[0];}
float *response(void) {return result;}
float *branch(void) {return which;}
static float root(float x) {return __builtin_sqrtf(x);}
static float bigger(float x, float y) {return x>y?x:y;}
static float clip(float x) {return x<0?0:(x>1?1:x);}

static Pair rotation(double t) {
    int k = (int)(t*(4/TAU)+(t>0?.5:-.5));
    double x=t-k*(TAU/4), y=x*x;
    float c=1-y*(.5-y*(1./24-y*(1./720-y*(1./40320-y/3628800))));
    float s=x*(1-y*(1./6-y*(1./120-y*(1./5040-y/362880))));
    if (k&2) { c=-c; s=-s; }
    return (k&1)?(Pair){-s,c}:(Pair){c,s};
}

static Pair product(Pair a, Pair b) {
    return (Pair){a.r*b.r-a.i*b.i, a.r*b.i+a.i*b.r};
}

/* Forward and unscaled inverse Fourier transforms share one twiddle table. */
static void fft(Pair *a, int n, int inverse) {
    for (int i=1,j=0;i<n;++i) {
        int b=n/2;
        for (;j&b;b>>=1) j^=b;
        j^=b;
        if (i<j) { Pair t=a[i]; a[i]=a[j]; a[j]=t; }
    }
    for (int h=1;h<n;h*=2) {
        for (int b=0;b<n;b+=2*h) for (int j=0;j<h;++j) {
            Pair w=tw[j*(N/(2*h))];
            if (!inverse) w.i=-w.i;
            Pair u=a[b+j], v=product(w,a[b+j+h]);
            a[b+j]=(Pair){u.r+v.r,u.i+v.i};
            a[b+j+h]=(Pair){u.r-v.r,u.i-v.i};
        }
    }
}

static void prepare(void) {
    for (int i=0;i<N/2;++i) tw[i]=rotation(i*(TAU/N));
    double r=2.625;
    for (int b=0;b<K;++b,r*=1.1839160486216773) {
        double norm=0;
        for (int j=200;j<B;++j) {
            float f=j*.125f;
            double phase=0;
            float mag=law(b,r,f,&phase);
            Pair w=rotation(phase);
            kernel[b][j]=(Pair){w.r*mag,w.i*mag};
            norm+=(double)mag*mag;
        }
        float scale=1/root((float)(norm*(N/2)*32*32));
        for (int j=200;j<B;++j) {
            kernel[b][j].r*=scale;
            kernel[b][j].i*=scale;
        }
    }
    ready=1;
}

int run(void) {
    if (!ready) prepare();
    /* Mask neighborhoods of transients, separately at each site. */
    for (int d=0;d<2;++d) {
        int until=-1;
        for (int j=-64;j<N;++j) {
            int k=j+64;
            if (k<N && __builtin_fabsf(signals[d][k])>192) {
                /* A nearby crossing at the other site may be a real loud source. */
                int shared=0;
                for (int h=k-20;h<=k+20;h++)
                    if (h>=0 && h<N && __builtin_fabsf(signals[1-d][h])>192) shared=1;
                if (!shared) until=k+64;
            }
            if (j<0) continue;
            float v=j<=until?0:signals[d][j];
            if (d) spectrum[j].i=v; else spectrum[j].r=v;
        }
    }
    fft(spectrum,N,0);
    /* Unpack the two real transforms. */
    for (int j=200;j<B;++j) {
        Pair a=spectrum[j], b=spectrum[N-j];
        sites[0][j]=(Pair){.5f*(a.r+b.r),.5f*(a.i-b.i)};
        sites[1][j]=(Pair){.5f*(a.i+b.i),.5f*(b.r-a.r)};
    }
    for (int j=0;j<M;++j) result[j]=which[j]=0;
    int best=308;
    for (int b=0;b<K;++b) {
        for (int d=0;d<2;++d) {
            for (int j=0;j<M;++j)
                wave[j]=(j>=200 && j<B)?product(sites[d][j],kernel[b][j]):(Pair){0,0};
            fft(wave,M,1);
            for (int j=0;j<M;++j)
                peak[d][j]=wave[j].r*wave[j].r+wave[j].i*wave[j].i;
        }
        /* At most five samples (9.77 ms) between the two detectors. */
        for (int j=308;j<3891;++j) {
            float x=0,y=0;
            for (int i=j-2;i<=j+3;++i) {
                x=bigger(x,peak[0][i]); y=bigger(y,peak[1][i]);
            }
            float hi=root(bigger(x,y)),lo=root(x<y?x:y);
            float score=root(x+y)*(.5f+.5f*(lo+1)/(hi+1));
            if (score>result[j]) {
                result[j]=score; which[j]=(float)b;
                if (score>result[best]) best=j;
            }
        }
    }
    /* Dimensionless evidence. The local scale is estimated from this clip alone. */
    double sum=0;
    for (int j=308;j<3891;++j) sum+=result[j];
    if (sum>0) for (int j=308;j<3891;++j)
        result[j]=(float)(result[j]*(3891-308)/sum);
    return best;
}
