#include <cmath>
#include <algorithm>
#include <vector>
#include <array>
#include <limits>
extern "C" void margins(int,int,int,int,const double*,const double*,const double*,const double*,const double*,double*);
using V=std::array<double,2>;
V add(V a,V b){return {a[0]+b[0],a[1]+b[1]};} V sub(V a,V b){return {a[0]-b[0],a[1]-b[1]};} V mul(V a,double t){return {a[0]*t,a[1]*t};} double norm(V a){return sqrt(a[0]*a[0]+a[1]*a[1]);} int band(double d){return d<15?0:d<30?1:2;} V forecast(V tar,V v,V acc,double T){double h=std::min(T,.5);return add(add(tar,mul(v,T)),mul(acc,.5*h*h+h*(T-h)));}
// Per-frame all-receiver grid; input histories already reconciled, rows [receiver index, destination index, speed, x,y, blocker bitset, minimum margin].
extern "C" int grid(int nr,int nd,const double* receivers,const double* dp,const double* dv,const double* origin,const double* bounds,const double* q,const double* pr,const double* phys,double radius,double dt,double* out){
 V o={origin[0],origin[1]};int n=0; const int ox[9]={0,1,-1,0,0,1,1,-1,-1},oy[9]={0,0,0,1,-1,1,-1,1,-1};
 for(int j=0;j<nr;j++){
  const double* r=receivers+7*j;V tar={r[1],r[2]},v={r[3],r[4]},a={r[5],r[6]};double L=norm(sub(tar,o)),T=L*q[3*band(L)+1];if(!(T>0&&T<=6))continue;V center=forecast(tar,v,a,T);V cand[11];cand[0]=tar;cand[1]=add(tar,mul(v,T));for(int i=0;i<9;i++){double den=std::max(1.,sqrt(double(ox[i]*ox[i]+oy[i]*oy[i])));cand[i+2]=add(center,{radius*ox[i]/den,radius*oy[i]/den});}
  std::vector<V> uniq;
  for(int k=0;k<11;k++){
   V target=cand[k];bool duplicate=false;for(V u:uniq)if(norm(sub(target,u))<.05){duplicate=true;break;}if(duplicate)continue;uniq.push_back(target);double ln=norm(sub(target,o));int b=band(ln);double times[3]={ln*q[3*b],ln*q[3*b+1],ln*q[3*b+2]};if(ln<=.25||fabs(target[0])>bounds[0]||fabs(target[1])>bounds[1]||!(times[0]>0&&times[1]>0&&times[2]>0&&times[0]<=6&&times[1]<=6&&times[2]<=6))continue;
   int nt=int(ceil(std::max({times[0],times[1],times[2]})/dt));std::vector<double> path(2*nt),f(nt),tt(nt),res(nd);
   for(int i=0;i<nt;i++){f[i]=double(i+1)/nt;double u=f[i]*4;int z=std::min(3,int(u));double progress=pr[b*5+z]+(u-z)*(pr[b*5+z+1]-pr[b*5+z]);V p=add(o,mul(sub(target,o),progress));path[2*i]=p[0];path[2*i+1]=p[1];}
   for(int s=0;s<3;s++){if(norm(sub(target,forecast(tar,v,a,times[s])))>radius)continue;for(int i=0;i<nt;i++)tt[i]=times[s]*f[i];margins(0,1,nd,nt,dp,dv,tt.data(),path.data(),phys,res.data());int bits=0;double mm=INFINITY;for(int d=0;d<nd;d++){if(res[d]<=0)bits|=1<<d;mm=std::min(mm,res[d]);}double* p=out+7*n++;p[0]=r[0];p[1]=k;p[2]=s;p[3]=target[0];p[4]=target[1];p[5]=bits;p[6]=mm;}
  }
 }
 return n;
}
