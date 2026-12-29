// Generated features and numbers for an exact mixture calculation.
// The component positions are side information supplied to both parties.
#include "variants/density.hpp"
#include <iostream>
#include <iomanip>
#include <random>
#include <sstream>
using namespace logs;
using namespace logs::density;
namespace experiment {
// Two native refinements of one interval. The first subdivides by centre
// after pooling coincident centres. The second distinguishes every cause.
struct Splits{
    Cumulative grouped{},fine{};
    unsigned groups=0,causes=0;
    u32 largest_anchor=0;
    Splits(const Distribution& d,Int x,Cumulative whole){
        if(x==domain){grouped=whole;fine=whole;return;}
        std::array<u32,K> bank{};
        u32 at=whole.before;
        for(unsigned j=0;j<K;j++){
            auto q=u64(x-d.lower[j]);
            u32 spike=x==d.center[j]?d.mass[j]*d.budget:0;
            u32 diffuse=q<d.width?d.mass[j+K]*(d.law?(*d.law)[j].bins(q):1u):0;
            for(auto credit:{spike,diffuse})if(credit){
                if(credit>fine.mass)fine={at,credit};
                ++causes;at+=credit;
            }
            if(spike+diffuse){
                unsigned r=0;while(r<j&&d.center[r]!=d.center[j])++r;
                if(!bank[r])++groups;
                bank[r]+=spike+diffuse;
            }
        }
        require(at==whole.before+whole.mass&&groups<=causes&&groups,"fine measure");
        at=whole.before;
        for(unsigned j=0;j<K;j++)if(bank[j]){
            if(bank[j]>grouped.mass){grouped={at,bank[j]};largest_anchor=j;}
            at+=bank[j];
        }
        require(at==whole.before+whole.mass&&grouped.mass>=fine.mass&&fine.mass,"coalesced measure");
    }
};

struct Example{Points centres;Int x;unsigned label;};
struct ConfigCase{unsigned gap,tail,noise,shape,seed;};
constexpr unsigned count=8192;
std::vector<Example> generate(ConfigCase o){
    std::mt19937_64 rng(o.seed);std::vector<Example> out;out.reserve(count);
    for(unsigned i=0;i<count;i++){
        Points p{};
        auto label=unsigned(rng()%4);
        Int origin=Int(2000000+i*127);
        for(unsigned j=0;j<K;j++)p[j]=origin+j*o.gap;
        unsigned active=(2*label+i/1024)%K;
        auto carrier=rng()%4?active:unsigned(rng()%K);
        auto v=rng()%8;
        int offset=o.noise==0?0:o.noise==1?(v<5?1:0):int(v)-3;
        Int outlier=origin+2048+Int(rng()%8192);
        Int x=(rng()%8<o.tail)?outlier:p[carrier]+offset;
        out.push_back({p,x,label});
    }
    return out;
}
struct Outcome{
    unsigned covered=0,overlap=0,several=0,escape=0;
    double aggregate=0,bycentre=0,individual=0;
    size_t extra=0,full=0,pooled=0,split=0;
};
Outcome run(ConfigCase item){
    Config cfg;cfg.shape=item.shape;cfg.span=3;cfg.context=3;
    auto input=generate(item);
    Learner table(cfg);std::array<Encoder,3> coder;
    Outcome t;Buffer outside;
    for(auto& row:input){
        auto key=table.index(row.label,cfg.context);
        auto d=table.predict(row.centres,key,cfg);
        auto q=d.span(row.x);Int value=row.x;
        if(!q.mass){q={d.total-d.escape,d.escape};value=domain;putnum(outside,row.x);t.escape++;}
        else t.covered++;
        Splits pieces(d,value,q);t.overlap+=pieces.causes>=2;t.several+=pieces.groups>=2;
        Cumulative spans[3]={q,pieces.grouped,pieces.fine};
        for(unsigned k=0;k<3;k++)coder[k].take(spans[k],d.total);
        t.aggregate+=std::log2(double(d.total)/q.mass);
        t.bycentre+=std::log2(double(q.mass)/pieces.grouped.mass);
        t.individual+=std::log2(double(q.mass)/pieces.fine.mass);
        table.see(d,value,q,key,cfg);
    }
    require(t.covered+t.escape==count&&t.several<=t.overlap,"accounting");
    if(item.gap==0||item.gap>=8)require(t.several==0&&t.bycentre==0,"centre geometry");
    if(!item.tail)require(!t.escape,"escaped in-band");
    for(unsigned k=0;k<3;k++){
        auto tape=coder[k].finish();Buffer stream;
        putnum(stream,tape.size());append(stream,tape);append(stream,outside);
        t.extra=outside.size();
        if(k==0)t.full=stream.size();
        if(k==1)t.pooled=stream.size();
        if(k==2)t.split=stream.size();
        Reader rd{stream};Decoder decoder(rd.take(rd.count(rd.left())));
        Learner rec(cfg);
        for(auto& row:input){
            auto key=rec.index(row.label,cfg.context);
            auto d=rec.predict(row.centres,key,cfg);
            u32 token=decoder.rank(d.total);auto [value,q]=d.inverse(token);
            auto parts=Splits(d,value,q);auto picked=k==0?q:k==1?parts.grouped:parts.fine;
            require(picked.before<=token&&token<picked.before+picked.mass,"alternative decoder");
            decoder.take(picked,d.total);
            rec.see(d,value,q,key,cfg);
            if(value==domain)value=Int(rd.num());
            require(value==row.x,"generated round trip");
        }
        rd.end();decoder.finish();
        if(k==1&&(item.gap==0||item.gap>=8))require(t.full==t.pooled,"same mass");
    }
    return t;
}
}
int main(){
    using namespace experiment;
    try{
        std::cout<<"seed,spacing,tail,offset,shape,length,covered,overlap,several,escapes,ideal,group_bits,fine_bits,tail_bytes,full,grouped,fine\n";
        for(unsigned seed:{1841u,1842u,1843u})for(unsigned gap:{0u,1u,4u,8u,32u})
            for(unsigned tail:{0u,1u,4u})for(unsigned noise:{0u,1u,2u})for(unsigned profile:{0u,2u}){
                auto z=run({gap,tail,noise,profile,seed});
                std::cout<<std::setprecision(17)<<seed<<','<<gap<<','<<tail<<','<<noise<<','<<profile<<','<<experiment::count;
                std::cout<<','<<z.covered<<','<<z.overlap<<','<<z.several<<','<<z.escape<<','<<z.aggregate<<','<<z.bycentre<<','<<z.individual;
                std::cout<<','<<z.extra<<','<<z.full<<','<<z.pooled<<','<<z.split<<"\n";
            }
    }catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
}
