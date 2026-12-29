#include "../variants/density.hpp"
#include <iostream>
#include <map>
#include <random>
using namespace logs;
using namespace logs::density;
int main(){
    std::mt19937_64 gen(159532943);
    size_t cases=0,decodes=0;
    for(unsigned trial=0;trial<4900;trial++){
        Points p;
        Weights w{};
        for(unsigned j=0;j<K;j++){
            p[j]=trial%6==0?0:trial%6==1?domain-1:trial%6==2?Int(gen()%35):trial%6==3?domain-1-Int(gen()%83):trial%6==4?Int(gen()%25)*37:Int(gen()%maxval);
            w[j]=gen()%4;w[j+K]=gen()%3;
        }
        w[T-1]=1+gen()%3;
        u32 len=1u<<(trial%8);
        Distribution a;a.init(p,w,len);
        std::map<Int,u32> law;
        for(unsigned j=0;j<K;j++){
            law[p[j]]+=w[j]*len;
            Int lo=std::max<Int>(0,std::min<Int>(domain-len,p[j]-Int((len-1)/2)));
            for(unsigned u=0;u<len;u++)law[lo+u]+=w[j+K];
        }
        law[domain]=w[T-1]*len;
        u32 start=0;
        for(auto [v,q]:law){
            auto z=v<domain?a.span(v):Cumulative{a.total-a.escape,a.escape};
            require(z.before==start&&z.mass==q,"summed CDF");
            if(!q)continue;
            cases++;
            for(auto number:{start,start+q-1,start+q/2}){
                auto [value,r]=a.inverse(number);
                require(value==v&&r.before==start&&r.mass==q,"quantile");
                ++decodes;
                if(v<domain){
                    auto k=a.pivot(number);require(a.lower[k]<=value&&value<a.lower[k]+len,"monotone support");
                }
            }
            for(unsigned m=0;m<3;m++){
                auto credit=a.learn(v,q,m);
                require(std::accumulate(credit.begin(),credit.end(),0u)==unit,"normalization");
            }
            start+=q;
        }
        require(start==a.total,"mass");
    }
    std::cout<<"PASS "<<cases<<" explicit support cells, "<<decodes<<" bracket and inverse checks\n";
    std::mt19937_64 verify(190421);
    size_t checks=0,posterior=0;
    for(unsigned trial=0;trial<1800;trial++){
        Config cfg;cfg.shape=1+trial%2;
        cfg.span=1+trial%7;cfg.style=trial%9;cfg.bias=trial%3;
        Densities bank(cfg);
        unsigned len=1u<<cfg.span;Points centers{};
        Weights w{};
        for(unsigned j=0;j<K;j++){
            w[j]=verify()%30+1;w[j+K]=verify()%50+1;
            centers[j]=trial%5==2?Int(verify()%maxval):trial%5==1?domain-1-Int(verify()%47):Int(verify()%67);
            for(unsigned z=0;z<512;z++)bank.push(j,verify()%len,1+verify()%unit,len);
        }
        w[T-1]=5;
        Distribution d;d.init(centers,w,len,cfg.bias,&bank);
        std::map<Int,u32> law;
        for(unsigned j=0;j<K;j++){
            auto& shape=bank[j];
            auto offset=cfg.bias==1?0:cfg.bias==2?len-1:(len-1)/2;
            auto lo=std::min<Int>(domain-len,std::max<Int>(0,centers[j]-offset));
            require(shape.cdf[0]==0&&shape.cdf[len]==128,"shape normalized");
            law[centers[j]]+=w[j]*128;
            for(unsigned point=0;point<len;point++){
                auto hits=shape.cdf[point+1]-shape.cdf[point];require(hits>=1,"positive shape bins");
                law[lo+point]+=hits*w[j+K];
            }
        }
        law[domain]=128*w[T-1];
        u32 start=0;
        for(auto [x,p]:law){
            for(auto r:{start,start+p/2,start+p-1}){
                auto [y,c]=d.inverse(r);require(x==y&&c.before==start&&c.mass==p,"nonuniform quantile check");
                if(x<domain){
                    auto i=d.pivot(r);
                    require(d.lower[i]<=x&&x<d.lower[i]+len,"overlap bracket");
                }
                ++checks;
            }
            if(x<domain){
                auto credit=d.learn(x,p,0);u64 target=0,used=0;
                for(unsigned j=0;j<2*K;j++){
                    u32 share=0;
                    if(j<K)share=centers[j]==x?w[j]*128:0u;
                    else{
                        auto off=x-d.lower[j-K];
                        if(off>=0&&off<len)share=w[j]*bank[j-K].bins(off);
                    }
                    target+=u64(share)*unit;used+=u64(credit[j])*p;
                    auto error=target>used?target-used:used-target;
                    require(2*error<=p,"cumulative rounding");
                }
                require(used==target&&used==u64(p)*unit,"total posterior");posterior++;
            }
            start+=p;
        }
        require(start==d.total,"mixture law");
    }
    std::cout<<"PASS "<<checks<<" nonuniform quantile checks, "<<posterior<<" posterior budget and prefix checks\n";
    u64 count=0;
    for(unsigned learn=0;learn<5;learn++)for(unsigned context=0;context<4;context++)for(unsigned shift=0;shift<8;shift++){
        Config cfg;cfg.learn=learn;cfg.context=context;cfg.span=shift;cfg.style=(learn*7+context+shift)%9;cfg.bias=(context+shift)%3;
        Ledger ledger;Column c;ledger.dictionary.resize(5123);
        for(unsigned i=0;i<7373;i++){
            ledger.labels.push_back(gen()%5123);
            auto t=u32(ledger.labels.size()-1);
            auto word=i%7<3?u64(i):i%7==3?maxval-1:i%7==4?gen()%maxval:i%7==5?gen()%127:0;
            c.add(t,word,18);
        }
        Axis h(ledger);
        for(unsigned j=0;j<c.size();j++)if(j%3)h.last[j]=j+Int(gen()%7);
        auto a=mixture(h,c,c.size(),cfg);
        Reader rd{a};Column y;y.row=c.row;unmix(rd,h,y,cfg);rd.end();
        require(y.values==c.values,"full channel");
        count+=y.size();
    }
    std::cout<<"PASS learned laws with high values, missing anchors, exposed and escape cases over "<<count<<" observations\n";
}
