/* Clear atmosphere and cumulus, integrated along 3D rays. All source terms
   from equations and seeded noise. The quadrature table is used for direct
   views, reflections, and lighting. Other objects are finite geometry. */
#include <cmath>
#include <algorithm>
#include <vector>
#include <thread>
#include <atomic>
#include <cstdio>
#include <cstdlib>
#include <cstdint>
using namespace std;
constexpr float pi=3.14159265359f;
inline float sat(float x) {return min(1.f,max(0.f,x));}
inline float mix(float x,float y,float s){return x+(y-x)*s;}
inline float sm(float x){return x*x*(3-2*x);}
inline float ease(float a,float b,float x){return sm(sat((x-a)/(b-a)));}
struct V {
 float x,y,z;
 V operator+(V a)const{return {x+a.x,y+a.y,z+a.z};}
 V operator-(V a)const{return {x-a.x,y-a.y,z-a.z};}
 V operator*(float t)const{return{x*t,y*t,z*t};}
 V operator*(V t)const{return{x*t.x,y*t.y,z*t.z};}
};
inline V mix(V x,V y,float s){return x+(y-x)*s;}
inline float dot(V a,V b){return a.x*b.x+a.y*b.y+a.z*b.z;}
inline V rot(V q){return {-.588f*q.x+.64f*q.y+.494f*q.z,-.779f*q.x-.611f*q.y-.139f*q.z,.212f*q.x-.464f*q.y+.86f*q.z};}
inline unsigned perm(unsigned n) {n=(n^(n>>16))*0x7feb352du;n=(n^(n>>15))*0x846ca68bu;return n^(n>>16);}
static float tab[1<<18];
inline float v(unsigned i){return tab[i&262143];}
inline float boxlerp(unsigned i,float tx,float ty){return mix(mix(v(i),v(i+1),tx),mix(v(i+237),v(i+238),tx),ty);}
inline float noise(V p) {
 int x=floorf(p.x),y=floorf(p.y),z=floorf(p.z);
 float tx=sm(p.x-x),ty=sm(p.y-y),tz=sm(p.z-z);
 unsigned n=unsigned(x)+unsigned(y)*237u+unsigned(z)*21793u;
 return mix(boxlerp(n,tx,ty),boxlerp(n+21793u,tx,ty),tz);
}
inline float f(V p,int N,float H=.51f) {
 float a=1.f,b=0;
 for(int i=0;i<N;i++){b+=noise(p)*a;a*=H;p=rot(p)*2.071f+V{5.5,8.3,-3.8};}
 return b;
}
V sun;
int mode;
float shiftx,shifty;
float quality;
float cover;
V sunCol;
inline float shape(V p){
 // Lateral shear, large thermal cells, then clumped cauliflower edges.
 V g={p.x*.28f,p.y*.28f,p.z*.195f};
 float bulk=noise(g)+.47f*noise(g*2.13f+V{34.3f,51.23f,77.f});
 float h=p.z+.0065f*max(0.f,p.y-5.f);
 float base=1.f-abs((h-.85f)*1.18f);
 float val=base*.66f + bulk*.55f + cover - .32f;
 if(val<-.53f)return val;
 V cloud=p*V{.815f,.815f,1.04f};
 float scatter=noise(cloud);
 float cl=.36f*scatter+.185f*noise(rot(cloud)*2.159f);
 return val+cl;
}
inline float eros(V p,bool full){
 V h=p*3.13f;
 V displace={noise(h+V{11,1,96}),noise(h+V{117,5,42}),noise(h)};
 V q=(p+displace*.09f)*3.2f;
 float e=.2f-abs(noise(q))*.265f;
 if(full)e+=.119f*f(q*2.09f,4,.55f);
 else e+=.097f*noise(q*2.09f);
 return e-.1f;
}
inline float density(V p){
 float s=shape(p);
 if(s<-.22f)return 0;
 return sat((s+eros(p,true))*2.5f);
}
inline float shade(V p,float d){
 float accum=.0f,along=.023f;
 for(int j=0;j<6;j++){
    V q=p+sun*along;
    float s=shape(q);
    if(s>-.18f)accum+=sat(2.5f*(s+(j<3?eros(q,false):.019f)))*min(along,.9f);
    along*=2.37f;
 }
 return .73f*expf(-6.9f*accum)+.27f*expf(-1.48f*accum);
}
inline V atmosphere(V ray){
 float mu=max(0.f,dot(sun,ray));
 float z=max(0.f,ray.z);
 V amber={1.87f,1.29f,.831f}, blue={.88f,1.321f,1.75f};
 V horizon=mode==1?mix(V{1.65f,.627f,.378f},amber,mu):mix(blue,amber,.1f+.72f*mu*mu);
 if(mode==4)horizon=mix(horizon,V{1.787f,1.524f,1.25f},.43f);
 V top=mode==1?V{.009f,.028f,.089f}:V{.013f,.063f,.187f};
 V mid=mode==1?V{.029f,.084f,.192f}:V{.082f,.268f,.512f};
 if(mode==4)mid=V{.117f,.231f,.412f};
 V sky=mix(top,mid,expf(-z*3.05f)*1.39f);
 V h1=mode==1?V{.337f,.436f,.619f}:V{.494f,.75f,1.08f};
 sky=mix(sky,h1,expf(-z*(mode==1?10.8f:6.7f)));
 sky=mix(sky,horizon,expf(-z*(mode==1?25.f:13.f)));
 sky=sky+sunCol*(.65f*powf(mu,5.0f)+2.6f*powf(mu,39.f)+15.f*powf(mu,428.f));
 // High fibrous ice, stretched along the shear.
 if(z>.004f){
    float d=1/(z+.067f);
    V p={ray.x*d*.87f+shiftx,ray.y*d*2.7f+shifty,1.5f*d};
    p.x+=.7f*p.y;
    float value=f(p*.65f,4);p.z+=.13f*value;p.y+=.28f*value;
    float a=f(p,7,.59f);
    float veil=ease(.14f,1.38f,a*.63f+value*.57f)*ease(.01f,.12f,z);
    sky=mix(sky,sunCol*(1.68f+.87f*mu),veil*(mode==1?.085f:.132f));
 }
 if(mode==1)sky=sky*(1.-.52f*ease(.044f,.186f,z));
 if(ray.z<0){
    if(mode==1){
        // Ocean in deep shade below a scattering layer.
        V p=ray*(6.f/max(.018f,-ray.z));
        float a=f(p,6,.56f);
        V sea=mix(V{.012f,.034f,.074f},V{.073f,.124f,.168f},ease(-.74f,1.f,a));
        sky=mix(sky,sea,sat(1.01f*(1.f-expf(ray.z*19.8f))));
    }else{
        V base=mode==2?V{.105f,.132f,.159f}:V{.058f,.073f,.081f};
        sky=mix(sky,base,ease(-.002f,-.052f,ray.z));
    }
 }
 return sky;
}
inline V radiance(V ray,float jitter,float detail){
 V sky=atmosphere(ray);
 bool down=(mode==1);
 float h0=down?2.87f:(mode==2?-1.58f:-1.20f);
 if((down&&ray.z>=-.005f)||(!down&&ray.z<=.008f))return sky;
 float start=max(0.f,(down?(2.76f-h0):(-.24f-h0))/ray.z);
 float end=min(58.f,(down?(-.21f-h0):(2.72f-h0))/ray.z);
 if(end<start)return sky;
 float dz=abs(ray.z),mu=max(0.f,dot(ray,sun));
 V sum={0,0,0}, air=down?V{.179f,.269f,.497f}:V{.661f,.796f,.941f};
 float T=1.f;
 float t=start+jitter*.086f;
 float bterm=down?.048f:.035f;
 int step=0;
 while(t<end&&T>.008f&&step++<395){
    V p=V{shiftx,shifty,h0}+ray*t;
    float s=shape(p);
    float l=(.033f+.0041f*t)*detail;
    if(s<-.225f){t+=max(l,min(.53f,(-s-.15f)*.455f));continue;}
    float den=sat((s+eros(p,true))*2.9f);
    if(den>.0015f){
        float g=shade(p,den);
        float altitude=sat(p.z*.49f);
        float ext=expf(-den*15.3f*l);
        float wt=T*(1.f-ext);
        V amb=mix(V{.032f,.065f,.134f},V{.295f,.399f,.635f},sm(altitude));
        float up=sat(.7f*(1.18f-shape(p+V{0,0,.39f})));
        amb=amb*(.54f+.59f*up);
        float phase=.86f+.44f*mu*mu+3.55f*powf(mu,24.f);
        V light=amb+sunCol*(phase*(2.14f*g+.12f*up+.046f));
        if(down){float cover=ease(.0f,.86f,den+.43f*g);light=amb*.49f+sunCol*(phase*(1.71f*g*g+.047f*up+.011f)*(.53f+.6f*cover));}
        light=mix(light,air,1.f-expf(-t*bterm));
        sum=sum+light*wt;
        T*=ext;
    }
    t+=l;
 }
 V value=sum+sky*T;
 return mix(sky,value,ease(.005f,.097f,dz));
}
int main(int argc,char**argv){
 if(argc!=13)return 64;
 const int W=atoi(argv[1]),H=atoi(argv[2]);
 mode=atoi(argv[3]);
 sun={float(atof(argv[4])),float(atof(argv[5])),float(atof(argv[6]))};
 sunCol=(mode==1?V{1.0f,.736f,.534f}:(mode==4?V{1.f,.829f,.665f}:V{1.f,.934f,.87f}));
 shiftx=atof(argv[7]);shifty=atof(argv[8]);quality=atof(argv[9]);cover=atof(argv[10]);
 int workers=max(1,atoi(argv[11]));
 for(unsigned i=0;i<(1<<18);i++)tab[i]=float(perm(i+7911))*(2.0f/4294967296.0f)-1.f;
 if(W<32 || H<32 || W>8192 || H>8192 || !(quality>0.0f))return 64;
 vector<V> image(W*H);
 atomic<int> rows(0);
 auto make=[&](){
    while(true){
        int j=rows++;if(j>=H)break;
        float elevation=tanf(((2.f*j+1.f)/H-1.f)*atanf(.5f*pi*2.4f))/2.4f;
        float c=cosf(elevation),s=sinf(elevation);
        for(int i=0;i<W;i++){
            float yaw=tanf(((2.f*i+1.f)/W-1.f)*atanf(pi*4.0f))*.25f;
            V ray={c*sinf(yaw),c*cosf(yaw),s};
            float noise0=float(perm(j*W+i))/4294967296.f;
            float mult=quality*(1.f+1.06f*ease(.43f,1.68f,abs(yaw)));
            image[i+j*W]=radiance(ray,noise0,mult);
        }
    }
 };
 vector<thread> threads;
 for(int i=0;i<workers;i++)threads.emplace_back(make);
 for(auto& th:threads)th.join();
 FILE* out=(argv[12][0]=='-' && argv[12][1]=='\0')?stdout:fopen(argv[12],"wb");if(!out)return 2;
 fwrite(&W,4,1,out);fwrite(&H,4,1,out);
 fwrite(image.data(),sizeof(V),image.size(),out);fclose(out);
 return 0;
}
