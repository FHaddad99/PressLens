#include <cmath>
#include <algorithm>
#include <limits>
extern "C" void margins(int n,int nf,int nd,int nt,const double* xy,const double* dv,const double* times,const double* points,const double* phys,double* out){
 for(int f=0;f<nf;f++)for(int d=0;d<nd;d++)out[f*nd+d]=INFINITY;
 for(int d=0;d<nd;d++){
 double vx=dv[d*2],vy=dv[d*2+1], x=xy[d*2],y=xy[d*2+1],sp=sqrt(vx*vx+vy*vy);
 if(!std::isfinite(x+y+vx+vy)){for(int f=0;f<nf;f++)out[f*nd+d]=NAN;continue;}
 int b=(sp>=1)+(sp>=3)+(sp>=5);
 for(int i=0;i<nt;i++){
 double t=times[i],dx=points[2*i]-x,dy=points[2*i+1]-y, ax=dx-t*vx,ay=dy-t*vy;
 double dist=sqrt(dx*dx+dy*dy)-1,move=sqrt(ax*ax+ay*ay)-1,half=.5*t*t;
 for(int f=0;f<nf;f++){double a=move-half*phys[f*5+1+b],s=dist-t*std::max(sp,phys[f*5]);double m=std::max(a,s);out[f*nd+d]=std::min(out[f*nd+d],m);}
 }
 }
}
