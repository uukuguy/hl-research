/* 2-axis wrist update. First-order, rigid-grasp approximation. Contributions
 * opposing a growing center error use a dead zone in meters. The original
 * grasp commands determine the bounds, including anti-windup. */
static double limit(double x,double l,double h) {
    return x<l ? l : x>h ? h : x;
}
static void cross(const double *a,const double *b,double *r) {
    for (int j=0;j<3;++j) r[j]=a[(j+1)%3]*b[(j+2)%3]-a[(j+2)%3]*b[(j+1)%3];
}
void correct(double *delta,const double *o,double *out,const double *g) {
    /* |angle|<.6 rad. Taylor expansions avoid host math functions. */
    double p=o[0],p2=p*p;
    double sn=p*(1.-p2*(1./6.-p2/120.));
    double cs=1.-p2*(.5-p2/24.);
    const double axes[2][3]={{0.,.000796326711,-.999999683},
                              {cs,-sn,-.000796326711*sn}};
    const double lever[2][3]={{o[24],o[25]+.304,o[26]-.200315},
                               {o[24]-.034*sn,o[25]+.304-.034*cs,o[26]-.200342}};
    const double scale[2]={.3495,.7};
    double error[3],turn[3],center[2],slope[2];
    for(int j=0;j<3;++j)error[j]=o[33+j]-o[36+j];
    double d=sqrt(dot3(error,error)),r=sqrt(dot3(o+39,o+39));
    cross(o+33,o+36,turn);
    for(int k=0;k<2;++k) {
        double mv[3];
        cross(axes[k],lever[k],mv);
        center[k]=dot3(o+39,mv);
        slope[k]=dot3(axes[k],turn);
    }
    double force=limit((d-g[2])/(1.e-8+d),0.,1.);
    double squeeze=limit((r-g[3])/(1.e-8+r),0.,1.);
    for(int k=0;k<2;++k) {
        double u=(k ? g[1] : g[0])*slope[k]*force - g[4]*center[k]*squeeze;
        double v=delta[k]*(1.-g[6]) + limit(u,-g[7],g[7]);
        v=limit(v,-g[5],g[5]);
        delta[k]=limit(v,scale[k]*(-1.-out[k]),scale[k]*(1.-out[k]));
        out[k]=limit(out[k]+delta[k]/scale[k],-1.,1.);
    }
}
