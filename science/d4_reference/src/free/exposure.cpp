#include <cmath>
#include <algorithm>
#include <cstdint>
extern "C" void exposure(int64_t n,const int64_t* k,const double* b,const double* v,const double* norm,const double* ref,double* sums){
 for(int64_t j=0;j<n;j++){auto f=k[j];double q[11],mx=-1e300,tot=0;for(int i=0;i<11;i++){double dx=ref[22*f+2*i]-b[2*j],dy=ref[22*f+2*i+1]-b[2*j+1];double t=std::clamp((dx*v[2*j]+dy*v[2*j+1])/norm[j],0.,1.);double a=dx-t*v[2*j],c=dy-t*v[2*j+1];q[i]=-(a*a+c*c)/200;mx=std::max(mx,q[i]);}for(int i=0;i<11;i++){q[i]=std::exp(q[i]-mx);tot+=q[i];}for(int i=0;i<11;i++)sums[11*f+i]+=q[i]/tot;}
}
