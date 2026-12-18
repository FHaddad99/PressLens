#include <cmath>
#include <algorithm>
#include <cstdint>
static double interp(double t,const double*h,const double*v,int n){int i=0;while(i<n-2&&t>h[i+1])i++;return v[i]+(v[i+1]-v[i])*(t-h[i])/(h[i+1]-h[i]);}
extern "C" void calc(int nr,int nd,const double* o,const double* dp,const double* dv,const double* routes,const double*q,const double*pr,const double*phys,const double*prof,int* out){
 const double H[]={0,.2,.5,1,1.5,2,2.5,3,3.5,4,4.5,5,6};const double F[]={0,.25,.5,.75,1};
 for(int r=0;r<nr;r++){double x=routes[r*3],y=routes[r*3+1];int s=int(routes[r*3+2]);double L=hypot(x-o[0],y-o[1]);int b=(L>=15)+(L>=30);double T=L*q[b*3+s];int nt=ceil(L*std::max({q[b*3],q[b*3+1],q[b*3+2]})/.05),nl=ceil(T/.05);int masks[4]={0,0,0,0};
 for(int i=0;i<nd;i++){double vx=dv[2*i],vy=dv[2*i+1],sp=hypot(vx,vy),ax=dp[2*i],ay=dp[2*i+1];int j=(sp>=1)+(sp>=3)+(sp>=5);double cap=std::max(sp,phys[0]),acc=phys[j+1];
 for(int k=1;k<=nt;k++){double f=double(k)/nt,t=T*f,p=interp(f,F,pr+b*5,5),dx=o[0]+p*(x-o[0])-ax,dy=o[1]+p*(y-o[1])-ay;double move=hypot(dx-t*vx,dy-t*vy)-1;double post=std::max(t-.2,0.),pre=std::min(t,.2);if(move-.5*t*t*acc<=0&&hypot(dx,dy)-1-t*cap<=0)masks[0]|=1<<i;if(move-.5*post*post*acc<=0&&hypot(dx-pre*vx,dy-pre*vy)-1-post*cap<=0)masks[3]|=1<<i;}
 for(int k=1;k<=nl;k++){double f=double(k)/nl,t=T*f,p=interp(f,F,pr+b*5,5),dx=o[0]+p*(x-o[0])-ax-t*vx,dy=o[1]+p*(y-o[1])-ay-t*vy;double m=hypot(dx,dy)-1;if(m<=interp(t,H,prof+(j*3+1)*13,13))masks[1]|=1<<i;if(m<=interp(t,H,prof+(j*3+2)*13,13))masks[2]|=1<<i;}
 }for(int j=0;j<4;j++)out[r*4+j]=masks[j];}
}
