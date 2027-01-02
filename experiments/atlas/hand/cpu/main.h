size_t hl_state_bytes(void) { return sizeof(hl_state); }
size_t hl_parameter_bytes(void) { return sizeof parameters; }

#ifndef HL_LIBRARY
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
/* No arguments: valid initial sensor vector, one command. --stream reads 45
 * whitespace-separated numbers per tick in Gym order. One episode per process.
 * --bench takes (tick,45 sensors) binary64 rows in native byte order. */
int main(int argc,char **argv) {
    double o[45]={0}, out[24]={0};
    hl_state s={0};
    unsigned step=0;
    if (argc==2 && !strcmp(argv[1],"--bench")) {
        double (*cases)[46]=malloc(32768*sizeof *cases);
        if (!cases) return 1;
        size_t n=fread(cases,sizeof cases[0],32768,stdin);
        if (!n || ferror(stdin)) return 2;
        for (size_t i=0;i<n;++i) {
            double t=cases[i][0];
            if (!(t>=0 && t<32768 && t==(unsigned)t) || (!i && t!=0.)) return 3;
        }
        volatile double sum=0;
        for (int b=-2;b<31;++b) {
            clock_t a=clock();
            int times=1+30000/(int)n;
            for (int r=0;r<times;++r) {
                for (size_t i=0;i<n;++i) {
                    if (hl_step(&s,cases[i]+1,(unsigned)cases[i][0],out)) return 4;
                    sum+=out[i%24];
                }
            }
            double us=1e6*(clock()-a)/CLOCKS_PER_SEC/(n*times);
            if (b>=0) printf("%.9f\n",us);
        }
        free(cases);
        return isfinite(sum)?0:5;
    }
    if (argc==1) {
        o[25]=-.2; o[26]=.25;
        o[33]=1.; o[38]=1.; o[42]=1.; o[44]=-1.;
    } else if (argc!=2 || strcmp(argv[1],"--stream")) {
        fprintf(stderr,"usage: %s [--stream | --bench]\n",argv[0]);
        return 2;
    }
    for (;;) {
        if (argc==2) {
            for (int i=0;i<45;++i) {
                int read=scanf("%lf",&o[i]);
                if (read==EOF && !i && step>0 && !ferror(stdin)) return 0;
                if (read!=1) return 2;
            }
        }
        if (hl_step(&s,o,step++,out)) return 3;
        for (int i=0;i<24;++i) printf("%.17g%c",out[i],i==23?'\n':' ');
        fflush(stdout);
        if (argc==1) return 0;
    }
}
#endif
