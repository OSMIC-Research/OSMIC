// Decode and recompress in memory. Alter only the arithmetic subinterval,
// preserving every observed value, the fitted supports and exception tapes.
#define VARIANT "variants/density.hpp"
#define main original_entry
#include "chunkio.cpp"
#undef main
#include <iomanip>
namespace tally {
using namespace logs::density;
// Included inside namespace tally. Single thread. This counts span evaluations, not time.
struct Probes{
    u64 escapes=0,covered=0,spikes=0,bracket=0,middle=0,envelope=0,hit=0;
    unsigned hi_a=0,hi_b=0,hi_c=0;
    void record(const Distribution& d,u32 rank,Int value,Cumulative outcome){
        if(value==domain){escapes++;return;}
        ++covered;
        if(d.width==1)++spikes;
        auto count=[&](Int begin,Int end,Int x){
            unsigned n=0;
            for(;;){
                require(begin<=x&&x<end&&n<64,"CDF probe outside bracket");
                n++;
                auto q=d.span(x);
                if(rank<q.before)end=x;
                else if(rank>=q.before+q.mass)begin=x+1;
                else{
                    require(x==value&&q.before==outcome.before&&q.mass==outcome.mass,"CDF rank mismatch");
                    return n;
                }
                x=begin+(end-begin)/2;
            }
        };
        unsigned j=unsigned(d.pivot(rank));Int left=d.lower[j],right=left+d.width;
        unsigned a=count(left,right,d.center[j]);
        unsigned b=count(left,right,left+(right-left)/2);
        Int first=domain,last=0;
        for(unsigned k=0;k<K;k++)if(d.mass[k]+d.mass[k+K]){
            first=std::min(first,d.lower[k]);last=std::max(last,d.lower[k]+d.width);
        }
        unsigned c=count(first,last,first+(last-first)/2);
        require(a<=4&&b<=4&&c<=60,"support depth");
        bracket+=a;middle+=b;envelope+=c;
        hi_a=std::max(hi_a,a);hi_b=std::max(hi_b,b);hi_c=std::max(hi_c,c);
        hit+=a==1;
    }
};
static Probes probes;
struct Totals{
    u64 channels=0,active=0,wide=0,values=0,modelled=0,wide_values=0,escaped=0;
    u64 overlap=0,several=0,near_only=0,direct=0,tail_clock=0,tail_narrow=0;
    u64 tape=0,bycentre=0,individual=0;
    double group_bits=0,fine_bits=0;
    std::array<u64,3> archive{};
    void dump(const std::string& k,unsigned j,size_t n)const{
        std::cout<<k<<','<<j<<','<<n;
        for(auto x:{channels,active,wide,values,modelled,wide_values,escaped,overlap,several,near_only,direct,tail_clock,tail_narrow,tape,bycentre,individual})std::cout<<','<<x;
        std::cout<<std::setprecision(17)<<','<<group_bits<<','<<fine_bits;
        for(auto x:archive)std::cout<<','<<x;
        std::cout<<"\n";
    }
};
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
struct Region{
    size_t first=0,end=0;
    std::array<Buffer,3> fresh;
};
struct Device {
    size_t start=0,stop=0;
    std::array<Encoder,3> next;
    std::optional<Receiver> rec;
    Config cfg;
    void attach(Reader& rd,Ledger& d,Column& c,Totals& t){
        take_width(rd,c);u8 choice=rd.get();++t.channels;t.values+=c.size();
        if(!choice){read_wire(rd,c);return;}
        require(choice==1||choice==4,"unexpected support");
        cfg.span=choice-1;
        start=rd.pos;
        Reader peek=rd;
        auto n=peek.count(peek.left());peek.take(n);stop=peek.pos;
        rec.emplace(rd,d,c,cfg);
        ++t.active;t.modelled+=c.size();
        if(cfg.span){++t.wide;t.wide_values+=c.size();}
        else t.tail_narrow+=rec->residual.size();
        t.tape+=n;
    }
    template<unsigned mode>Int observe(u32 label,Int y,Totals& t){
        auto& r=*rec;
        auto points=r.h.get(label,y,cfg.style);
        auto key=r.law.index(label,cfg.context);
        auto d=r.law.predict(points,key,cfg);
        auto rank=r.dec.rank(d.total);auto [value,whole]=d.inverse(rank);
        probes.record(d,rank,value,whole);
        auto a=Splits(d,value,whole);
        Cumulative which=mode==0?whole:mode==1?a.grouped:a.fine;
        require(which.before<=rank&&rank<which.before+which.mass,"emitted subinterval");
        r.dec.take(which,d.total);
        if constexpr(mode==0){
            next[0].take(whole,d.total);
            next[1].take(a.grouped,d.total);
            next[2].take(a.fine,d.total);
            if(value!=domain){
                t.overlap+=a.causes>=2;t.several+=a.groups>=2;
                bool direct=std::find(points.begin(),points.end(),value)!=points.end();
                t.near_only+=!direct;t.direct+=direct;
                if(a.groups>1)t.group_bits+=std::log2(double(whole.mass)/a.grouped.mass);
                if(a.causes>1)t.fine_bits+=std::log2(double(whole.mass)/a.fine.mass);
            }
        }
        r.law.see(d,value,whole,key,cfg);
        if(value==domain){
            require(r.cursor<r.residual.size(),"exception stream");
            auto v=r.residual.values[r.cursor++];
            value=reduce(r.tracker.prediction(r.ref,points)+unfold(v));
            if(r.ref>=K)r.tracker.observe(points,value);
            require(!d.span(value).mass,"exception lies in support");
            ++t.escaped;
        }
        r.h.record(label,y,value);
        return value;
    }
    template<unsigned mode>void close(std::vector<Region>& edits,Totals& t){
        if(!rec)return;
        rec->finish();
        if constexpr(mode==0){
            auto& b=edits.emplace_back();b.first=start;b.end=stop;
            for(unsigned i=0;i<3;i++)b.fresh[i]=next[i].finish();
            t.bycentre+=b.fresh[1].size();t.individual+=b.fresh[2].size();
        }
    }
};
template<unsigned mode>void raw_check(View body,View input,std::vector<Region>& edits,Totals& t){
    Reader rd{body};auto code=rd.get();View lens;auto size=input.size();
    require(code<2,"runs");if(code){size=rd.count(size);lens=rd.take(rd.count(size));}
    Ledger d;d.read(rd,size);Config cfg;
    for(auto expected:{cfg.roles,cfg.span,cfg.learn,cfg.context,cfg.side,cfg.reverse,cfg.decay,cfg.bias,cfg.shape,cfg.style})
        require(rd.get()==expected,"method settings");
    require(cfg.reverse==2&&cfg.side==0&&cfg.learn==0,"row profile");
    d.allocate(cfg.roles,true);Civil civil;civil.read(rd,size,d.rows());Axis axes(d);
    for(auto& c:civil.channel)if(c.size()){
        Device device;device.attach(rd,d,c,t);
        if(device.rec){
            auto initial=t.escaped;
            for(unsigned j=0;j<c.size();j++){
                auto x=c.row[j];c.values[j]=device.observe<mode>(d.labels[x],axes.read(x,cfg.side),t);
            }
            t.tail_clock+=t.escaped-initial;
        }
        device.close<mode>(edits,t);axes.record(c);
    }
    if(d.num){
        std::array<Device,space> dev;
        std::array<unsigned,space> counts{};
        for(unsigned j=0;j<d.num;j++)dev[j].attach(rd,d,d.col[j],t);
        for(unsigned i=0;i<d.rows();i++){
            auto label=d.labels[i];Int last=-1;
            for(auto k:d.route[label]){
                auto j=counts[k]++;auto& c=d.col[k];
                require(c.row[j]==i,"position");
                if(dev[k].rec)c.values[j]=dev[k].observe<mode>(label,last,t);
                last=Int(c.values[j]);
            }
        }
        for(unsigned j=0;j<d.num;j++){
            require(counts[j]==d.col[j].size(),"column length");
            dev[j].close<mode>(edits,t);
        }
    }
    rd.end();auto recovered=d.bytes(civil.rest);
    if(civil.marker)recovered=civil.restore(recovered,size);
    if(code)recovered=duplicate(recovered,lens,input.size());
    require(std::equal(recovered.begin(),recovered.end(),input.begin(),input.end()),"restoration");
}
Totals inspect(View frame,View input,u32 index,u32 count){
    Reader file{frame};size_t n=file.count(limit);
    auto body=xunpack(file.take(file.left()),n);
    Totals t;std::vector<Region> edits;
    raw_check<0>(body,input,edits,t);
    require(t.active==edits.size()&&t.escaped+t.near_only+t.direct==t.modelled,"counts");
    for(unsigned j=0;j<3;j++){
        Buffer recoded;size_t pos=0;
        for(const auto& b:edits){
            require(pos<=b.first&&b.first<b.end&&b.end<=body.size(),"patch alignment");
            append(recoded,View(body).subspan(pos,b.first-pos));
            putnum(recoded,b.fresh[j].size());append(recoded,b.fresh[j]);pos=b.end;
        }
        append(recoded,View(body).subspan(pos));
        Buffer tape;putnum(tape,recoded.size());append(tape,calibrated(recoded));
        t.archive[j]=header+tape.size();
        if(!j){
            require(recoded==body,"original arithmetic bytes");
            require(std::equal(tape.begin(),tape.end(),frame.begin(),frame.end()),"original frame");
        }else{
            Buffer complete=pack_meta({u8(113+j),index,count,input.size(),tape.size()});
            append(complete,tape);auto meta=unpack_meta(complete);
            require(meta.index==index&&meta.parts==count&&meta.size==input.size()&&meta.encoded==tape.size()&&meta.method==113+j&&complete.size()==t.archive[j],"counterfactual header");
            Reader r{View(complete).subspan(header)};auto m=r.count(limit);
            auto view=xunpack(r.take(r.left()),m);
            require(view==recoded,"counterfactual body");Totals b;std::vector<Region> unused;
            if(j==1)raw_check<1>(view,input,unused,b);else raw_check<2>(view,input,unused,b);
            require(t.modelled==b.modelled&&t.values==b.values&&t.escaped==b.escaped&&t.active==b.active,"state equivalence");
        }
    }
    return t;
}
void census(fs::path files,fs::path input,unsigned workers){
    Mapped src(input);
    auto stream=src.bytes();
    Mapped top(files/slot(0,true));
    unsigned n=unpack_meta(top.bytes()).parts;
    std::vector<size_t> offsets{0};
    for(unsigned j=0;j<n;j++){
        Mapped data(files/slot(j,true));auto info=unpack_meta(data.bytes());
        require(info.index==j&&info.parts==n&&info.method==type_x,"frame profile");
        offsets.push_back(offsets.back()+info.size);
    }
    require(stream.size()==offsets.back(),"file");
    std::vector<Totals> result(n);
    execute(workers,n,[&](size_t j){
        Mapped data(files/slot(j,true));
        Reader rd{data.bytes().subspan(header)};

        auto reference=stream.subspan(offsets[j],offsets[j+1]-offsets[j]);
        result[j]=inspect(rd.b,reference,u32(j),u32(n));

        drop_pages(reference);
    });
    for(size_t i=0;i<n;i++)result[i].dump(input.stem().string(),i,offsets[i+1]-offsets[i]);
}
}
int main(int argc,char**argv){
    using namespace tally;
    try{
        require(argc==3,"frame and expected raw path");
        Mapped frame(argv[1]),src(argv[2]);
        auto info=unpack_meta(frame.bytes());
        require(info.method==type_x&&info.size==src.bytes().size(),"profile");
        Reader rd{frame.bytes().subspan(header)};
        auto n=rd.count(limit);auto body=xunpack(rd.take(rd.left()),n);
        Totals t;std::vector<Region> edits;
        raw_check<0>(body,src.bytes(),edits,t);
        auto& b=probes;
        require(b.covered+b.escapes==t.modelled&&b.escapes==t.escaped,"coverage");
        std::cout<<info.index;
        for(u64 v:{t.values,t.active,t.wide,b.escapes,b.covered,b.spikes,b.bracket,b.middle,b.envelope,b.hit})
            std::cout<<','<<v;
        std::cout<<','<<b.hi_a<<','<<b.hi_b<<','<<b.hi_c<<'\n';
        return 0;
    }catch(const std::exception& e){std::cerr<<"trace "<<e.what()<<"\n";return 2;}
}
