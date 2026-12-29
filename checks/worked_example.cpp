// Runs the frozen routines on two small inputs and prints every quantity that the explanatory figures show.
// Part 1: a generated job log. Parsing, channel routing, pilot selection, coding and decoding use production settings.
// Part 2: three hand-set predictions with width and mass scale 3, passed to the same Distribution class.
#include "variants/density.hpp"
#include <iostream>
#include <random>
#include <sstream>
using namespace logs;
using namespace logs::density;
namespace {
std::string log_text(unsigned rows){
    std::mt19937_64 rng(20);std::ostringstream out;
    unsigned job[4]={4790,4812,4835,4861},step[4]={3,14,7,29};
    for(unsigned i=0;i<rows;i++){
        unsigned j=unsigned(rng()%4);
        out<<"job "<<job[j]<<" step "<<step[j]<<" took "<<20+rng()%60<<" ms\n";
        step[j]+=1+(rng()%8==0);
    }
    return out.str();
}
template<class V>void list(const char* name,const V& v,size_t n){
    std::cout<<"\""<<name<<"\":[";for(size_t i=0;i<n;i++)std::cout<<(i?",":"")<<v[i];std::cout<<"]";
}
struct Search{std::vector<Int> probe;std::vector<u32> low,high;unsigned pivot=0;};
Search trace(const Distribution& d,u32 rank,Int answer){
    Search s;s.pivot=unsigned(d.pivot(rank));
    Int left=d.lower[s.pivot],right=left+d.width,mid=d.center[s.pivot];
    for(;;){
        auto c=d.span(mid);s.probe.push_back(mid);s.low.push_back(c.before);s.high.push_back(c.before+c.mass);
        if(rank<c.before)right=mid;else if(rank>=c.before+c.mass)left=mid+1;else break;
        mid=left+(right-left)/2;
    }
    require(mid==answer&&d.inverse(rank).first==answer,"trace differs from the decoder");
    return s;
}
void describe(const Distribution& d,Int x,u32 rank){
    auto c=d.span(x);auto s=trace(d,rank,x);auto credit=d.learn(x,c.mass,0);
    list("centre",d.center,K);std::cout<<",";list("left",d.lower,K);std::cout<<",";list("weight",d.mass,T);
    std::cout<<",\"width\":"<<d.width<<",\"scale\":"<<d.budget<<",\"total\":"<<d.total<<",\"escape\":"<<d.escape
             <<",\"value\":"<<x<<",\"start\":"<<c.before<<",\"mass\":"<<c.mass<<",\"rank\":"<<rank<<",\"pivot\":"<<s.pivot<<",";
    list("credit",credit,T);std::cout<<",";list("probe",s.probe,s.probe.size());std::cout<<",";
    list("probe_start",s.low,s.low.size());std::cout<<",";list("probe_end",s.high,s.high.size());
    std::cout<<",\"support\":[";
    std::map<Int,Cumulative> law;
    for(unsigned j=0;j<K;j++)if(d.mass[j]+d.mass[j+K])for(Int v=d.lower[j];v<d.lower[j]+Int(d.width);v++)law[v]=d.span(v);
    // One row per supported value: value, start, mass, then spike and profile contributions of the eight centres.
    bool first=true;
    for(auto [v,q]:law){
        std::cout<<(first?"":",")<<"["<<v<<","<<q.before<<","<<q.mass;first=false;u32 sum=0;
        for(unsigned kind=0;kind<2;kind++)for(unsigned j=0;j<K;j++){
            auto off=u64(v-d.lower[j]);
            u32 part=kind==0?(d.center[j]==v?d.mass[j]*d.budget:0):(off<d.width?d.mass[j+K]*(d.law?(*d.law)[j].bins(unsigned(off)):1u):0);
            std::cout<<","<<part;sum+=part;
        }
        require(sum==q.mass,"contributions");std::cout<<"]";
    }
    std::cout<<"]";
}
}
int main(int argc,char** argv){
    try{
        unsigned rows=argc>1?unsigned(std::stoul(argv[1])):96,target=argc>2?unsigned(std::stoul(argv[2])):94;
        Config cfg;cfg.verify=2;                       // the frozen entry v2_mix
        auto text=log_text(rows);View raw(reinterpret_cast<const u8*>(text.data()),text.size());
        Ledger d;d.take(raw,true,cfg.bundle,cfg.lex,cfg.hex,cfg.calendar);d.fold_stable(cfg.dormant);d.allocate(cfg.roles,false);
        auto encoded=forward(raw,cfg);require(back(encoded,raw.size())==Buffer(raw.begin(),raw.end()),"fixture round trip");
        std::cout<<"{\"rows\":"<<rows<<",\"layouts\":"<<d.dictionary.size()<<",\"channels\":"<<d.num<<",\"raw_bytes\":"<<raw.size()<<",\"body_bytes\":"<<encoded.size();
        std::array<u32,space> at{};std::array<std::vector<Int>,space> side;
        for(unsigned t=0;t<d.rows();t++){Int prev=-1;for(auto k:d.route[d.labels[t]]){side[k].push_back(prev);prev=Int(d.col[k].values[at[k]++]);}}
        std::cout<<",\"choice\":[";
        for(unsigned k=0;k<d.num;k++){
            Axis axes(d);for(unsigned i=0;i<d.col[k].size();i++)axes.last[d.col[k].row[i]]=side[k][i];
            Buffer bytes,widths;put_width(widths,d.col[k]);emit(bytes,axes,d.col[k],cfg);std::cout<<(k?",":"")<<int(bytes[widths.size()]);
        }
        std::cout<<"],\"records\":[";
        size_t pos=0;for(unsigned i=0;i<rows;i++){auto e=text.find('\n',pos);std::cout<<(i?",":"")<<"\""<<text.substr(pos,e-pos)<<"\"";pos=e+1;}
        std::cout<<"],\"job_log\":{";
        // The step field is the second channel. Encode it, then decode it and stop at the target occurrence.
        const unsigned k=1;auto& c=d.col[k];Axis axes(d);for(unsigned i=0;i<c.size();i++)axes.last[c.row[i]]=side[k][i];
        auto tape=mixture(axes,c,unsigned(c.size()),cfg);Reader rd{tape};Column y;y.row=c.row;Receiver rx(rd,d,y,cfg);
        for(unsigned i=0;i<c.size();i++){
            auto z=d.labels[c.row[i]];auto s=side[k][i];
            if(i==target){
                auto p=rx.h.get(z,s,cfg.style);auto q=rx.law.predict(p,rx.law.index(z,cfg.context),cfg);
                std::cout<<"\"index\":"<<i<<",\"side\":"<<s<<",";describe(q,Int(c.values[i]),rx.dec.rank(q.total));
            }
            require(rx.advance(z,s,cfg)==Int(c.values[i]),"fixture channel");
        }
        rx.finish();
        std::cout<<"},\"three_centres\":{";
        Points p{};Weights w{};p[0]=3;p[1]=4;p[2]=8;for(unsigned j=3;j<K;j++)p[j]=8;
        w[0]=1;w[1]=2;w[2]=1;w[K]=2;w[K+1]=1;w[K+2]=1;w[T-1]=1;
        Distribution q;q.init(p,w,3);describe(q,4,8);std::cout<<"}}\n";
    }catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}
}
