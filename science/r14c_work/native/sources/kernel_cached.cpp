#include <cmath>
#include <algorithm>
#include <cstdint>
static double interp(double t,const double*h,const double*v,int n){int i=0;while(i<n-2&&t>h[i+1])i++;return v[i]+(v[i+1]-v[i])*(t-h[i])/(h[i+1]-h[i]);}
extern "C" void calc(int nr,int nd,const double* o,const double* dp,const double* dv,const double* routes,const double*q,const double*pr,const double*phys,const double*prof,int* out){
 double speeds[32],caps[32],accs[32];int bands[32]; for(int i=0;i<nd;i++){double sp=hypot(dv[2*i],dv[2*i+1]);speeds[i]=sp;bands[i]=(sp>=1)+(sp>=3)+(sp>=5);caps[i]=std::max(sp,phys[0]);accs[i]=phys[bands[i]+1];}
 const double H[]={0,.2,.5,1,1.5,2,2.5,3,3.5,4,4.5,5,6};const double F[]={0,.25,.5,.75,1};
 // Progress depends only on the fixed ball profile, length band and sample count.
 static thread_local double lastpr[15],frac[128][128],progress[3][128][128];
 static thread_local bool ready=false;
 bool changed=!ready;for(int i=0;i<15;i++)if(lastpr[i]!=pr[i])changed=true;
 if(changed){for(int i=0;i<15;i++)lastpr[i]=pr[i];for(int n=1;n<128;n++)for(int k=1;k<=n;k++){frac[n][k]=double(k)/n;for(int b=0;b<3;b++)progress[b][n][k]=interp(frac[n][k],F,pr+b*5,5);}ready=true;}

 for(int r=0;r<nr;r++){double x=routes[r*3],y=routes[r*3+1];int s=int(routes[r*3+2]);double L=hypot(x-o[0],y-o[1]);int b=(L>=15)+(L>=30);double T=L*q[b*3+s];int nt=ceil(L*std::max({q[b*3],q[b*3+1],q[b*3+2]})/.05),nl=ceil(T/.05);int masks[4]={0,0,0,0}; double px[128],py[128],ts[128],lx[128],ly[128],lt[128],r50[4][128],r90[4][128],rrmax[4]={0,0,0,0};
 for(int k=1;k<=nt;k++){double f=frac[nt][k],p=progress[b][nt][k];ts[k]=T*f;px[k]=o[0]+p*(x-o[0]);py[k]=o[1]+p*(y-o[1]);}
 for(int k=1;k<=nl;k++){double f=frac[nl][k],p=progress[b][nl][k];lt[k]=T*f;lx[k]=o[0]+p*(x-o[0]);ly[k]=o[1]+p*(y-o[1]);int h=0;while(h<11&&lt[k]>H[h+1])h++;double d=lt[k]-H[h],den=H[h+1]-H[h];for(int j=0;j<4;j++){const double* a=prof+(j*3+1)*13+h;const double* b=prof+(j*3+2)*13+h;r50[j][k]=a[0]+(a[1]-a[0])*d/den;r90[j][k]=b[0]+(b[1]-b[0])*d/den;rrmax[j]=std::max(rrmax[j],std::max(r50[j][k],r90[j][k]));}}
 for(int i=0;i<nd;i++){double vx=dv[2*i],vy=dv[2*i+1],sp=speeds[i],ax=dp[2*i],ay=dp[2*i+1];int j=bands[i];double cap=caps[i],acc=accs[i];
 int hit0=0,hit3=0,hit1=0,hit2=0;
 // Conservative pruning: all route samples lie on the origin-target segment;
 // cap*T bounds all attainable displacements, including the delayed model.
 double dx0=o[0]-ax,dy0=o[1]-ay,dx1=x-ax,dy1=y-ay,rx=x-o[0],ry=y-o[1];
 double u=std::clamp(-(dx0*rx+dy0*ry)/(rx*rx+ry*ry),0.,1.);
 double sx=dx0+u*rx,sy=dy0+u*ry,minsq=sx*sx+sy*sy;
 double maxr=1+T*cap+1e-8;
 bool bounded=minsq<=maxr*maxr;
 // The CV residual path is a piecewise-linear curve over the 4 progress intervals.
 // Every empirical radius is bounded by the maximum profile radius at sampled horizons.
 double rr=rrmax[j];
 double maxcv=1+T*sp+rr+1e-8;
 bool empirical=minsq<=maxcv*maxcv;
 if(!bounded&&!empirical)continue;
 if(empirical){double minrel=INFINITY;double xx=dx0,yy=dy0;for(int k=1;k<=4;k++){double fx=dx0+pr[b*5+k]*rx-T*.25*k*vx,fy=dy0+pr[b*5+k]*ry-T*.25*k*vy;double ddx=fx-xx,ddy=fy-yy,dd=ddx*ddx+ddy*ddy;double v=dd>0?std::clamp(-(xx*ddx+yy*ddy)/dd,0.,1.):0.;double px=xx+v*ddx,py=yy+v*ddy;minrel=std::min(minrel,px*px+py*py);xx=fx;yy=fy;} double z=1+rr+1e-8;empirical=minrel<=z*z;}
 // Equivalent nonnegative radius squared tests. Loop reductions permit SIMD.
 if(bounded)for(int k=1;k<=nt;k++){double t=ts[k],dx=px[k]-ax,dy=py[k]-ay;double ux=dx-t*vx,uy=dy-t*vy;double move=ux*ux+uy*uy;double post=std::max(t-.2,0.),pre=std::min(t,.2);double ra=1+.5*t*t*acc,rb=1+t*cap,rc=1+.5*post*post*acc,rd=1+post*cap;double xx=dx-pre*vx,yy=dy-pre*vy;hit0|=(move<=ra*ra)&(dx*dx+dy*dy<=rb*rb);hit3|=(move<=rc*rc)&(xx*xx+yy*yy<=rd*rd);}
 if(empirical)for(int k=1;k<=nl;k++){double t=lt[k],dx=lx[k]-ax-t*vx,dy=ly[k]-ay-t*vy;double m=dx*dx+dy*dy;double a=1+r50[j][k],b=1+r90[j][k];hit1|=(m<=a*a);hit2|=(m<=b*b);}
 if(hit0)masks[0]|=1<<i;if(hit1)masks[1]|=1<<i;if(hit2)masks[2]|=1<<i;if(hit3)masks[3]|=1<<i;
 }for(int j=0;j<4;j++)out[r*4+j]=masks[j];}
}
