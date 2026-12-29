// Exhaustive and boundary tests of the claims in the paper, on the frozen Distribution, Counts and Ledger classes.
#include "variants/density.hpp"
#include <iostream>
#include <random>
using namespace logs;
using namespace logs::density;
namespace {
struct Tally{u64 laws=0,ranks=0,probes=0;unsigned deepest=0;};
// Every rank of one law: the pivot support holds the answer, and the production search needs at most 1+ceil(log2 W) evaluations.
void examine(const Distribution& d,Tally& t,unsigned step){
    ++t.laws;const unsigned cap=1+unsigned(std::bit_width(d.width-1));
    for(u32 r=0;r<d.total-d.escape;r+=step){
        auto [x,c]=d.inverse(r);auto j=unsigned(d.pivot(r));
        require(c.before<=r&&r<c.before+c.mass,"wrong interval");
        require(d.lower[j]<=x&&x<d.lower[j]+Int(d.width),"answer outside the pivot support");
        require(d.lower[j]<=d.center[j]&&d.center[j]<d.lower[j]+Int(d.width),"centre outside its support");
        Int a=d.lower[j],b=a+d.width,m=d.center[j];unsigned n=0;
        for(;;){
            ++n;auto q=d.span(m);
            if(r<q.before)b=m;else if(r>=q.before+q.mass)a=m+1;else break;
            require(a<b,"empty bracket");m=a+(b-a)/2;
        }
        require(m==x&&n<=cap,"search depth");t.deepest=std::max(t.deepest,n);t.probes+=n;++t.ranks;
    }
    for(u32 r:{d.total-d.escape,d.total-1})require(d.inverse(r).first==domain,"escape rank");
}
}
int main(){
    try{
        // Three active centres at every combination of twelve positions beside both ends of the domain.
        std::vector<Int> sites;for(Int i=0;i<6;i++){sites.push_back(i);sites.push_back(domain-6+i);}
        std::sort(sites.begin(),sites.end());
        for(u32 width:{1u,8u}){
            Tally t;
            for(auto a:sites)for(auto b:sites)for(auto c:sites)for(unsigned form=0;form<4;form++){
                Points p{};p.fill(b);p[0]=a;p[1]=b;p[2]=c;Weights w{};
                w[0]=form&1;w[1]=1;w[2]=(form&2)/2;w[K]=2;w[K+1]=form&1;w[K+2]=1;w[T-1]=1;
                Distribution d;d.init(p,w,width);examine(d,t,1);
            }
            require(t.deepest==(width==1?1u:4u),"the depth bound is attained");
            std::cout<<"PASS width "<<width<<": "<<t.laws<<" laws, "<<t.ranks<<" ranks, deepest search "<<t.deepest<<"\n";
        }
        // Fitted profiles with empty gaps between far centres.
        {
            std::mt19937_64 g(8811);Tally t;
            for(unsigned n=0;n<400;n++){
                Config cfg;Densities bank(cfg);Points p{};Weights w{};
                for(unsigned j=0;j<K;j++){
                    p[j]=n%2?Int(g()%maxval):Int(g()%24);w[j]=g()%40;w[j+K]=1+g()%40;
                    for(unsigned z=0;z<96;z++)bank.push(j,unsigned(std::min<u64>(7,g()%8*(g()%3)/2)),1+g()%unit,8);
                }
                w[T-1]=4;Distribution d;d.init(p,w,8,0,&bank);examine(d,t,97);
            }
            std::cout<<"PASS fitted profiles: "<<t.laws<<" laws, "<<t.ranks<<" ranks, deepest search "<<t.deepest<<"\n";
        }
        // Count vectors under the most concentrated credit never exceed the stated bound, so the total stays below 2^23.
        {
            unsigned top=0;
            for(unsigned spread=0;spread<2;spread++){
                Counts c;Weights v{};if(spread){for(unsigned j=0;j<16;j++)v[j]=2;}else v[T-1]=unit;
                for(unsigned i=0;i<100000;i++){c.update(v,4096);top=std::max(top,c.n);require(std::accumulate(c.count.begin(),c.count.end(),0u)==c.n,"count total");}
            }
            require(top<=4127,"count bound");const u32 total=128*(20+9*4127);
            require(total==4756864&&total<(1u<<23)&&u64(total)*unit+total/2<(u64(1)<<32),"word size");
            std::cout<<"PASS count vectors peak at "<<top<<", largest possible total "<<total<<"\n";
        }
        // Number of layouts produced from 4,096 generated records with up to 1,024 distinct identifiers of four written forms.
        {
            std::mt19937_64 g(7);auto hex=[&](int n){std::string s;while(n--)s+="0123456789abcdef"[g()%16];return s;};
            const char* names[]={"UUID","0x session","32 hexadecimal digits","9 decimal digits"};
            for(int form=0;form<4;form++){
                std::vector<std::string> id;std::unordered_map<std::string,int> used;std::string text;
                for(int i=0;i<1024;i++)id.push_back(form==0?hex(8)+"-"+hex(4)+"-"+hex(4)+"-"+hex(4)+"-"+hex(12):form==1?"0x14ede"+hex(8):form==2?hex(32):std::to_string(100000000+g()%900000000));
                for(int i=0;i<4096;i++){auto& s=id[g()%1024];used[s]++;text+="session "+s+" closed\n";}
                Config c;Ledger d;d.take(View(reinterpret_cast<const u8*>(text.data()),text.size()),true,c.bundle,c.lex,c.hex,c.calendar);d.fold_stable(c.dormant);
                require(form<2?d.dictionary.size()+30>used.size():d.dictionary.size()==1,"layout count");
                std::cout<<"PASS layouts for "<<names[form]<<": "<<used.size()<<" identifiers, "<<d.dictionary.size()<<" layouts, "<<d.num<<" channels\n";
            }
        }
        return 0;
    }catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<"\n";return 1;}
}
