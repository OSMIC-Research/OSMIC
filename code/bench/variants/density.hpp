#pragma once
#include "../coding.hpp"
#include <unordered_map>
#include <string>
#include <tuple>
#include <cmath>
#include <numeric>
#include <functional>
#include <queue>
#include <map>
namespace logs::density {
using Int=int64_t;
constexpr u64 maxval=1000000000000000000ull;
constexpr unsigned maximum=48,space=maximum+24;
constexpr u32 missing=~u32(0);
constexpr u8 type_x=112,type_z=113;
inline bool digit(u8 x){return u8(x-'0')<10;}
inline bool alpha(u8 x){return (x|32)>='a'&&(x|32)<='z';}
inline u64 fold(Int z){return z>=0?2*u64(z):2*u64(-z)-1;}
inline Int unfold(u64 z){return (z&1)?-Int((z>>1)+1):Int(z>>1);}
struct Column {
    std::vector<u32> row;
    std::vector<u64> values;
    std::vector<u8> widths;
    void add(u32 t,u64 x,u8 digits){
        row.push_back(t);values.push_back(x);widths.push_back(digits);
    }
    size_t size()const{return row.size();}
};
// A literal byte string with embedded descriptions of lossless composite
// number fields. The same automaton applies to every input.
struct Bundle {
    unsigned count=0;
    size_t end=0;
    std::array<u8,8> widths{},seps{};
    std::array<u64,8> item{};
    u8 convention=0;
    static u64 base(unsigned n){
        static constexpr auto powers=[](){std::array<u64,19> a{1};for(unsigned i=1;i<19;i++)a[i]=a[i-1]*10;return a;}();
        require(n&&n<19,"decimal base");return powers[n];
    }
    static bool separator(u8 c){return c=='.'||c==':'||c=='/'||c=='-'||c==','||c=='_';}
    static u64 radix(unsigned k,u8 mode,u8 width){
        if(mode==2)return 256;
        if(mode==1&&k<3)return 60;
        return base(width);
    }
    // Recognize a presentation, not a locale or a named source. Fractional
    // seconds are optional and every separator and width is explicit.
    bool clock_at(View v,size_t at,unsigned mode){
        if(!mode||at+8>v.size()||!digit(v[at])||!digit(v[at+1]))return false;
        u8 join=v[at+2];
        if(join!=':'&&!(mode>=2&&join=='.')&&!(mode>=3&&join=='-'))return false;
        if(join!=v[at+5]||!digit(v[at+3])||!digit(v[at+4])||!digit(v[at+6])||!digit(v[at+7]))return false;
        if(v[at+3]>'5'||v[at+6]>'5'||(at+8<v.size()&&digit(v[at+8])))return false;
        unsigned hour=10*(v[at]-'0')+v[at+1]-'0';
        if(hour>=24&&mode<4)return false;
        size_t stop=at+8;u64 tail=0;unsigned w=0;
        if(stop+1<v.size()&&(v[stop]=='.'||v[stop]==',')&&digit(v[stop+1])){
            auto k=stop+1;
            while(k<v.size()&&digit(v[k])&&w<10){tail=10*tail+v[k++]-'0';w++;}
            if(w>9)return false;
            if(join!=':'&&w<3&&mode<4)return false;
        }else if(join!=':'&&mode<3)return false;
        count=3+(w>0);end=stop+(w?w+1:0);
        widths[0]=widths[1]=widths[2]=2;widths[3]=u8(w);
        item[0]=hour;item[1]=10*(v[at+3]-'0')+v[at+4]-'0';
        item[2]=10*(v[at+6]-'0')+v[at+7]-'0';item[3]=tail;
        seps[0]=seps[1]=join;if(w)seps[2]=v[stop];convention=1;return true;
    }
    bool identify(View raw,size_t first,unsigned style,bool protect){
        size_t p=first;
        unsigned digits=0;
        while(count<8){
            size_t q=p;u64 x=0;
            while(q<raw.size()&&digit(raw[q])){
                if(q-p+digits>=18)return false;
                x=10*x+(raw[q++]-'0');
            }
            widths[count]=u8(q-p);digits+=widths[count];item[count]=x;count++;
            end=q;
            if(q+1>=raw.size()||!separator(raw[q])||!digit(raw[q+1]))break;
            seps[count-1]=raw[q];p=q+1;
        }
        if(count<2||(protect&&((first&&alpha(raw[first-1]))||(end<raw.size()&&alpha(raw[end])))))return false;
        bool triplet=(count==3||count==4)&&seps[0]==':'&&seps[1]==':'&&item[1]<60&&item[2]<60&&widths[1]==2&&widths[2]==2;
        bool quad=count==4&&seps[0]=='.'&&seps[1]=='.'&&seps[2]=='.';
        if(quad)for(unsigned k=0;k<4;k++)quad&=item[k]<256&&widths[k]<=3;
        if(quad)convention=2;
        if(triplet)convention=1;
        if(style==1&&!convention)return false;
        if(style==2&&!convention&&count<3)return false;
        if(style==4&&!triplet)return false;
        if(style==5&&!quad)return false;
        if(style==6){
            if(!convention&&count<3)return false;
            for(unsigned k=1;k<count;k++)if(seps[k-1]!=seps[0]&&!convention)return false;
        }
        return true;
    }
    u64 emit(std::string& key)const{
        key.push_back(char(count));key.push_back(char(convention));
        u64 v=item[0];
        for(unsigned i=0;i<count;i++){
            if(i){v=v*radix(i,convention,widths[i])+item[i];key.push_back(seps[i-1]);}
            unsigned digits=widths[i];
            if(convention==2&&(digits==1||item[i]>=base(digits-1)))digits=0;
            key.push_back(char(digits));
        }
        return v;
    }
    static size_t spec(std::string_view key,size_t at){
        require(at<key.size(),"missing descriptor");
        unsigned n=u8(key[at]);
        require(n<=8,"descriptor size");
        size_t stop=at+1+2*n;
        require(stop<=key.size(),"short descriptor");
        return stop;
    }
    static size_t arity(std::string_view key,u8 mark){
        size_t j=0,start=0;
        while(j<maximum){
            auto p=key.find(char(mark),start);
            if(p==std::string::npos)break;
            start=spec(key,p+1);j++;
        }
        return j;
    }
    static void print(Buffer& b,size_t& pos,std::string_view key,size_t at,u64 x){
        unsigned n=u8(key[at]),scheme=u8(key[at+1]);
        if(n==1){
            u8 width=u8(key[at+2]);require(width&&width<=14&&scheme<=1&&pos+width<=b.size(),"hex shape");
            auto letters=scheme?"0123456789ABCDEF":"0123456789abcdef";
            pos+=width;
            for(unsigned q=0;q<width;q++){b[pos-q-1]=u8(letters[x&15]);x>>=4;}
            require(!x,"hex residual");return;
        }
        require(scheme<=2&&n>=2,"unrecognized convention");
        u64 temp[8];u8 widths[8];
        for(unsigned k=n;k-->0;){
            u8 w=u8(key[at+2+2*k]);widths[k]=w;
            require((w&&w<=18)||(w==0&&scheme==2),"field width");
            if(k){u64 r=radix(k,scheme,w);temp[k]=x%r;x/=r;}
            else temp[0]=x;
        }
        for(unsigned k=0;k<n;k++){
            if(k){require(pos<b.size(),"separator space");b[pos++]=key[at+1+2*k];}
            char digits[24];size_t len=std::to_chars(digits,digits+24,temp[k]).ptr-digits;
            size_t width=widths[k]?widths[k]:len;
            require(width>=len&&pos+width<=b.size(),"component expansion");
            if(width>len)memset(b.data()+pos,'0',width-len);
            memcpy(b.data()+pos+width-len,digits,len);pos+=width;
        }
    }
};
// Optional generic backend for byte slices, shared across all grammar controls.
// Adaptive 16-symbol order 0/1/2 counts. Table collisions pool observations.
struct Nibble{
    struct Row{
        u16 hist[16]{},mass=0;
        void push(unsigned z){
            if(mass>=4096){mass=0;for(auto& a:hist){a>>=1;mass+=a;}}
            ++hist[z];++mass;
        }
    };
    struct Prob{u32 freq[16],n=0;};
    std::array<Row,2> root{};
    std::vector<Row> shortterm,longterm;
    Nibble():shortterm(512),longterm(8192){}
    unsigned prev=0;
    template<class C>unsigned digit(C& code,unsigned flag,u8 z,unsigned head=0){
        auto& a=root[flag];
        auto& b=shortterm[flag*256+((head^prev)&255)];
        auto key=flag?(head&15)|(prev<<4):prev;
        auto& c=longterm[flag*4096+((key*2654435761u)>>20)];
        u32 wc=(16384u<<8)/(c.mass+6);
        u32 wb=6u*wc/(b.mass+8);
        u32 wa=8u*wb/(a.mass+2);
        Prob model;
        for(unsigned i=0;i<16;i++){
            auto v=(c.hist[i]*wc+b.hist[i]*wb+a.hist[i]*wa)>>8;
            model.freq[i]=1+v;model.n+=1+v;
        }
        auto sym=code.step(model,z);
        a.push(sym);b.push(sym);c.push(sym);return sym;
    }
    template<class C>u8 eat(C& code,u8 value){
        auto high=digit(code,0,value>>4);
        auto low=digit(code,1,value&15,high);
        auto result=u8((high<<4)|low);prev=((prev<<8)|result)&65535;
        return result;
    }
    struct Encoder{
        u64 pos=0;u32 extent=~u32(0),held=1;u8 lead=0;Buffer out;
        void move(){
            if(u32(pos)<0xff000000u||(pos>>32)){
                do{out.push_back(u8(lead+(pos>>32)));lead=255;}while(--held);
                lead=u8(u32(pos)>>24);
            }
            ++held;pos=u32(pos)<<8;
        }
        unsigned step(const Prob& model,u8 desired){
            unsigned lo=0;for(unsigned j=0;j<desired;j++)lo+=model.freq[j];
            auto step=extent/model.n;
            pos+=step*lo;extent=step*model.freq[desired];
            while(extent<(1u<<24)){extent<<=8;move();}
            return desired;
        }
    };
    struct Decoder{
        u32 pos=0,extent=~u32(0);Reader src;
        explicit Decoder(View s):src{s}{
            require(src.get()==0,"byte model prefix");
            for(int j=0;j<4;j++)pos=pos*256+src.get();
        }
        unsigned step(const Prob& model,u8){
            u32 step=extent/model.n;
            unsigned j=0;
            while(j<16&&pos>=step*model.freq[j]){pos-=step*model.freq[j];++j;}
            require(j<16,"byte model symbol");extent=step*model.freq[j];
            while(extent<(1u<<24)){extent<<=8;pos=pos*256+src.get();}
            return j;
        }
    };
    static Buffer compress(View v){
        Encoder e;Nibble state;
        for(auto x:v)state.eat(e,x);
        for(unsigned i=0;i<5;i++)e.move();
        return std::move(e.out);
    }
    static Buffer decode(Reader& in){
        auto n=in.count(limit);
        Decoder d(in.take(in.count(in.left())));Nibble state;Buffer out;out.reserve(n);
        while(out.size()<n)out.push_back(state.eat(d,0));
        d.src.end();require(!d.pos,"byte model final");return out;
    }
    static Buffer compete(View v,unsigned margin=30){
        if(v.size()<1000||v.size()>1400000)return {};
        auto prefix=v.first(std::min<size_t>(4096,v.size()));
        auto z=zpack(prefix,1).size();
        if(z*64<prefix.size())return {};
        auto b=compress(v);
        if(b.size()+margin>=v.size()||b.size()+margin>=xpack(v,1).size())return {};
        Buffer result;putnum(result,v.size());putnum(result,b.size());append(result,b);
        return result;
    }
};

struct Ledger {
    u8 mark=0;bool terminated=false;
    std::vector<u32> labels,context;
    std::vector<std::string> dictionary;
    std::array<Column,space> col;
    unsigned num=0;
    u32 rows()const{return u32(labels.size());}
    // Reuse one-cell descriptors for homogeneous-case hexadecimal words.
    // The first decimal in a word triggers the look-ahead. A leading run of
    // letters is rolled back only when still present literally at this point.
    bool word(View raw,size_t& start,unsigned& j,std::string& key,unsigned mode){
        if(!mode||mark=='0'||!digit(raw[start]))return false;
        size_t b=start;while(b&&alpha(raw[b-1]))--b;
        if(b&&digit(raw[b-1]))return false;
        size_t e=start+1;
        while(e<raw.size()&&(digit(raw[e])||alpha(raw[e])))++e;
        size_t n=e-b;
        unsigned threshold=mode==1?8:mode==2?4:mode==3?12:mode==4?16:mode==5?6:8;
        if(n<threshold||n>128)return false;
        bool lo=false,cap=false;
        for(size_t q=b;q<e;q++)if(!digit(raw[q])){
            auto x=raw[q]|32;if(x<'a'||x>'f')return false;
            if(raw[q]&32)lo=true;else cap=true;
        }
        if(lo==cap)return false;
        unsigned parts=unsigned((n+(mode==6?13:11))/(mode==6?14:12));
        if(mode==7)parts=(n+7)/8;
        if(j+parts>maximum||start-b>key.size())return false;
        if(start>b&&memcmp(raw.data()+b,key.data()+key.size()-(start-b),start-b))return false;
        key.resize(key.size()-(start-b));
        size_t pos=b;
        for(unsigned p=0;p<parts;p++){
            unsigned w=unsigned((e-pos+parts-p-1)/(parts-p));
            require(w>0&&w<=14,"hex span");
            u64 x=0;
            for(unsigned z=0;z<w;z++){
                unsigned ch=raw[pos++];x=16*x+(digit(ch)?ch-'0':(ch|32)-'a'+10);
            }
            key.push_back(char(mark));key.push_back(1);key.push_back(char(cap));key.push_back(char(w));
            col[j++].add(rows(),x,1);
        }
        start=e;return true;
    }
    void take(View raw,bool allow,unsigned bundle,unsigned mode,unsigned hex=1,unsigned time=2){
        bool protect=allow&&mode!=1;
        if(protect){
            while(mark<5&&!raw.empty()&&memchr(raw.data(),mark,raw.size()))mark++;
            if(mark==5){protect=false;mark='0';}
        }else mark='0';
        terminated=!raw.empty()&&raw.back()=='\n';
        std::unordered_map<std::string,u32> code;
        code.reserve(4096);labels.reserve(std::min<size_t>(100000,raw.size()/64+16));
        std::string key;
        for(size_t i=0;i<raw.size();){
            unsigned j=0;key.clear();
            do{
                size_t a=i;
                while(i<raw.size()&&raw[i]!='\n'&&(!digit(raw[i])||j==maximum))i++;
                if(i>a)key.append(reinterpret_cast<const char*>(raw.data()+a),i-a);
                if(i==raw.size()||raw[i]=='\n')break;
                if(time){
                    Bundle b;
                    if(b.clock_at(raw,i,time)){
                        key.push_back(char(mark));auto x=b.emit(key);
                        require(x<maxval,"clock span");
                        col[j++].add(rows(),x,1);i=b.end;continue;
                    }
                }
                if(hex&&word(raw,i,j,key,hex))continue;
                if(bundle){
                    Bundle b;
                    if(b.identify(raw,i,bundle,protect)){
                        key.push_back(char(mark));u64 value=b.emit(key);
                        require(value<maxval,"compound bound");
                        col[j++].add(rows(),value,1);i=b.end;continue;
                    }
                }
                size_t q=i+1;
                while(q<raw.size()&&digit(raw[q]))q++;
                bool before=i&&alpha(raw[i-1]),after=q<raw.size()&&alpha(raw[q]);
                bool keep=before||after;
                if(keep&&mode>=2){
                    switch(mode){
                        case 2:keep=before&&after;break;
                        case 3:keep=(before&&after)||q-i<3;break;
                        case 4:keep=after;break;
                        case 5:keep=before;break;
                        case 6:keep=q-i>3;break;
                        case 7:{
                            size_t left=i,right=q;
                            while(left&&alpha(raw[left-1]))--left;
                            while(right<raw.size()&&alpha(raw[right]))++right;
                            bool multiple=(left&&digit(raw[left-1]))||(right<raw.size()&&digit(raw[right]));
                            keep=multiple||(before&&after);break;
                        }
                        case 8:{
                            size_t left=i,right=q;
                            while(left&&alpha(raw[left-1]))--left;
                            while(right<raw.size()&&alpha(raw[right]))++right;
                            bool multiple=(left&&digit(raw[left-1]))||(right<raw.size()&&digit(raw[right]));
                            keep=multiple&&(q-i<6);break;
                        }
                        default:break;
                    }
                }
                if(protect&&keep){
                    key.append(reinterpret_cast<const char*>(raw.data()+i),q-i);i=q;continue;
                }
                while(i<q&&j<maximum){
                    size_t start=i,b=std::min(q,start+18);u64 x=0;
                    while(i<b)x=10*x+raw[i++]-'0';
                    col[j++].add(rows(),x,u8(b-start));key.push_back(char(mark));key.push_back(0);
                }
            }while(i<raw.size());
            if(i<raw.size())++i;
            auto [idx,fresh]=code.try_emplace(key,u32(code.size()));
            if(fresh)dictionary.push_back(key);
            labels.push_back(idx->second);context.push_back((idx->second<<6)|j);num=std::max(num,j);
        }
    }
    // A dormant field whose entire conditional stream equals its first value can
    // be represented once inside the literal. No dynamic state is spent on it.
    void fold_stable(unsigned rule){
        if(!rule||mark=='0'||!num)return;
        std::vector<unsigned> freq(dictionary.size());
        for(u32 id:labels)++freq[id];
        std::vector<std::array<u32,maximum>> first(dictionary.size());
        std::vector<std::array<u8,maximum>> stable(dictionary.size());
        unsigned threshold=rule==1?2:rule==2?8:rule==3?32:rule==4?1:2;
        size_t folded=0;
        for(unsigned j=0;j<num;++j){
            const auto& src=col[j];
            for(unsigned i=0;i<src.size();i++){
                auto k=labels[src.row[i]];
                if(freq[k]<threshold||(rule==5&&j<4))continue;
                auto& r=first[k][j];
                if(!r){r=i+1;stable[k][j]=1;folded+=freq[k];}
                else if(stable[k][j]&&(src.values[r-1]!=src.values[i]||src.widths[r-1]!=src.widths[i])){
                    stable[k][j]=0;folded-=freq[k];
                }
            }
        }
        if(!folded)return;
        for(size_t id=0;id<dictionary.size();id++){
            if(freq[id]<threshold)continue;
            std::string next;auto& word=dictionary[id];
            unsigned j=0;size_t begin=0;
            while(j<maximum){
                size_t pos=word.find(char(mark),begin);
                if(pos==std::string::npos)break;
                auto end=Bundle::spec(word,pos+1);
                if(stable[id][j]){
                    next.append(word,begin,pos-begin);
                    auto ix=first[id][j]-1;
                    u64 x=col[j].values[ix];u8 w=col[j].widths[ix];
                    if(!word[pos+1]){
                        char z[24];size_t len=std::to_chars(z,z+24,x).ptr-z;
                        require(len<=w,"fixed value");next.append(w-len,'0');next.append(z,len);
                    }else{
                        Buffer b(128);size_t written=0;Bundle::print(b,written,word,pos+1,x);
                        next.append(reinterpret_cast<const char*>(b.data()),written);
                    }
                }else next.append(word,begin,end-begin);
                begin=end;++j;
            }
            next.append(word,begin,std::string::npos);word.swap(next);
        }
        std::array<Column,space> next;
        std::array<u32,maximum> idx{};
        unsigned used=0;
        for(unsigned t=0;t<rows();t++){
            auto id=labels[t];unsigned n=context[t]&63,y=0;
            for(unsigned j=0;j<n;j++){
                auto& src=col[j];auto i=idx[j]++;
                if(!stable[id][j])next[y++].add(t,src.values[i],src.widths[i]);
            }
            context[t]=(id<<6)|y;used=std::max(used,y);
        }
        num=used;col.swap(next);
    }
    // Cache-free bisection of the label dictionary. A new entry in either
    // class still gets the next physical label number, so the literal
    // program and all temporal coordinates remain invariant.
    Buffer events(unsigned plan,unsigned limit)const{
        u32 next=0,n=std::min<size_t>(limit,labels.size());
        Buffer data;data.reserve(n);
        if(!plan){
            for(unsigned t=0;t<n;t++){
                u32 a=labels[t];
                if(a==next){data.push_back(0);next++;}else putnum(data,a+1);
            }
            return data;
        }
        std::vector<u32> count(dictionary.size()),id(dictionary.size());
        for(unsigned t=0;t<n;t++)count[labels[t]]++;
        unsigned low=0,high=0;Buffer tail;
        for(unsigned t=0;t<n;t++){
            auto k=labels[t];
            if(count[k]>=plan){
                if(!id[k])id[k]=++high;
                putnum(data,id[k]);
            }else{
                data.push_back(0);
                if(plan>2){
                    putnum(tail,id[k]);
                    if(!id[k])id[k]=++low;
                }
            }
        }
        append(data,tail);return data;
    }
    u32 event_labels(Reader& rd,size_t n,unsigned plan){
        u32 used=0;
        if(!plan){
            for(u32 t=0;t<n;t++){
                u32 k=rd.count(used);
                labels.push_back(k?k-1:used++);
            }
            return used;
        }
        std::vector<u32> head(n),first,second;
        u32 known=0;
        for(u32 i=0;i<n;i++){
            head[i]=rd.count(known+1);
            if(head[i]>known)++known;
        }
        for(auto code:head){
            if(code){
                if(code>first.size())first.push_back(used++);
                labels.push_back(first[code-1]);
            }else{
                auto q=plan>2?rd.count(second.size()):0;
                if(q)labels.push_back(second[q-1]);
                else{labels.push_back(used++);if(plan>2)second.push_back(used-1);}
            }
        }
        return used;
    }
    void write(Buffer& out,unsigned header=0,unsigned choice=0,bool extra=false) const {
        out.push_back(mark);out.push_back(terminated);putnum(out,labels.size());
        unsigned pick=choice;
        if(choice==1){
            pick=0;
            if(dictionary.size()>64&&labels.size()>=1024){
                size_t shortest=~size_t(0);
                for(unsigned k:{0u,2u,8u,64u,512u}){
                    auto raw=events(k,16384);
                    size_t price=zpack(raw,1).size();
                    if(price+(k?8:0)<shortest){pick=k;shortest=price;}
                }
            }
        }
        u8 split=header&2;
        auto sequence=events(pick,~u32(0));
        auto alt=extra?Nibble::compete(sequence,60):Buffer{};
        out.push_back(u8(split+!alt.empty()));putnum(out,pick);
        append(out,alt.empty()?sequence:alt);
        if(!split)for(auto& text:dictionary){
            putnum(out,text.size());
            append(out,View(reinterpret_cast<const u8*>(text.data()),text.size()));
        }
        else{
            Buffer descriptors;
            for(auto& text:dictionary){
                size_t start=0;
                for(unsigned j=0;j<maximum;j++){
                    auto pos=text.find(char(mark),start);if(pos==std::string::npos)break;
                    auto stop=Bundle::spec(text,pos+1);
                    append(out,View(reinterpret_cast<const u8*>(text.data()+start),pos+1-start));
                    append(descriptors,View(reinterpret_cast<const u8*>(text.data()+pos+1),stop-pos-1));
                    start=stop;
                }
                append(out,View(reinterpret_cast<const u8*>(text.data()+start),text.size()-start));
                out.push_back('\n');
            }
            append(out,descriptors);
        }
    }
    void read(Reader& rd,size_t n){
        mark=rd.get();u8 end=rd.get();require(end<2,"newline");terminated=end;
        size_t count=rd.count(n);labels.reserve(count);
        auto protocol=rd.get();require(protocol<=3,"scaffold layout");
        auto plan=rd.count(10000000);require(plan!=1,"rare code");
        u32 next=0;
        if(protocol&1){
            auto x=Nibble::decode(rd);Reader r{x};next=event_labels(r,count,plan);r.end();
        }else next=event_labels(rd,count,plan);
        std::vector<unsigned> widths(next);dictionary.reserve(next);
        if(!(protocol&2))for(u32 i=0;i<next;i++){
            auto text=rd.take(rd.count(std::min(2*n,rd.left())));
            dictionary.emplace_back(reinterpret_cast<const char*>(text.data()),text.size());
            unsigned j=unsigned(Bundle::arity(dictionary.back(),mark));
            widths[i]=j;num=std::max(num,j);
        }else{
            std::vector<View> pieces;pieces.reserve(next);
            for(u32 i=0;i<next;i++){
                require(rd.left(),"short literal pool");
                auto p=rd.b.data()+rd.pos;
                auto q=static_cast<const u8*>(memchr(p,'\n',rd.left()));
                require(q&&size_t(q-p)<=n,"literal length");
                pieces.push_back(rd.take(q-p));rd.get();
            }
            for(u32 i=0;i<next;i++){
                auto v=pieces[i];std::string text;unsigned j=0;size_t pos=0;
                while(pos<v.size()&&j<maximum){
                    auto start=v.data()+pos;
                    auto stop=static_cast<const u8*>(memchr(start,mark,v.size()-pos));
                    if(!stop)break;
                    text.append(reinterpret_cast<const char*>(start),stop-start+1);
                    auto ar=rd.get();require(ar<=8,"descriptor arity");
                    text.push_back(char(ar));auto z=rd.take(2*ar);
                    if(ar)text.append(reinterpret_cast<const char*>(z.data()),z.size());
                    pos=size_t(stop+1-v.data());j++;
                }
                if(pos<v.size())text.append(reinterpret_cast<const char*>(v.data()+pos),v.size()-pos);
                dictionary.push_back(std::move(text));widths[i]=j;num=std::max(num,j);
            }
        }
        size_t seen=0;
        for(u32 t=0;t<count;t++){
            auto length=widths[labels[t]];context.push_back((labels[t]<<6)|length);seen+=length;require(seen<=n,"too many values");
            for(unsigned j=0;j<length;j++)col[j].row.push_back(t);
        }
    }
    // Resolve event channels using only the literal dictionary and its use
    // counts. Repeated roles within a record receive distinct indices.
    std::vector<std::vector<u8>> route;
    void allocate(unsigned rule,bool reading){
        if(rule==0||!num)return;
        require(rule<=8,"unknown channel rule");
        std::vector<u32> weight(dictionary.size());
        for(auto v:labels)weight[v]++;
        std::vector<std::vector<u64>> signatures(dictionary.size());
        std::unordered_map<u64,u32> freq;
        for(size_t id=0;id<dictionary.size();++id){
            const std::string& word=dictionary[id];
            size_t begin=0;
            auto& row=signatures[id];
            std::array<u32,maximum> seen{};
            while(row.size()<maximum){
                auto q=word.find(char(mark),begin);
                if(q==std::string::npos)break;
                size_t after=Bundle::spec(word,q+1);
                u32 h=1;
                auto mix=[&](u32 c){h=h*16777619u+c;};
                auto cls=[](u8 x){return alpha(x)?257u:x<=32?258u:u32(x);};
                if(rule==1||rule==2||rule==6){
                    mix(q==begin?259u:cls(word[q-1]));
                    if(rule!=1)mix(after==word.size()?260u:cls(word[after]));
                }
                if(rule==3||rule==4){
                    size_t len=std::min<size_t>(q-begin,rule==3?5:12);
                    for(size_t u=q-len;u<q;u++)mix(u8(word[u]));
                }
                if(rule==5)mix(Bundle::arity(word,mark));
                if(rule==7)mix(unsigned(row.size()));
                if(rule==8&&q!=begin&&word[q-1]!=' ')mix(cls(word[q-1]));
                u8 m=word[q+1];
                if(rule!=5&&m){
                    mix(270+m);mix(word[q+2]);
                    for(unsigned u=1;u<m;u++)mix(u8(word[q+2+2*u]));
                }
                if(rule==6)mix(unsigned(row.size()));
                u64 index=0;
                for(size_t t=0;t<row.size();t++)index+=(seen[t]==h);
                seen[row.size()]=h;
                u64 role=(u64(h)<<6)|index;
                row.push_back(role);freq[role]+=weight[id];begin=after;
            }
        }
        constexpr unsigned extra=space-maximum;
        std::vector<std::pair<u32,u64>> popular;
        for(auto [k,n]:freq)if(n>=std::max<u32>(32,rows()/150))popular.emplace_back(n,k);
        std::sort(popular.begin(),popular.end(),[](auto a,auto b){
            return a.first==b.first?a.second<b.second:a.first>b.first;
        });
        std::unordered_map<u64,u8> compact;
        for(unsigned i=0;i<std::min<size_t>(extra,popular.size());i++)compact[popular[i].second]=u8(i+maximum);
        std::array<u8,space> rank{};rank.fill(255);
        unsigned allocated=0;route.resize(dictionary.size());
        for(size_t id=0;id<dictionary.size();++id){
            auto& code=route[id];unsigned j=0;
            for(auto signature:signatures[id]){
                auto it=compact.find(signature);
                unsigned index=it==compact.end()?j:it->second;
                if(rank[index]==255)rank[index]=u8(allocated++);
                code.push_back(rank[index]);j++;
            }
        }
        std::array<Column,space> result;
        std::array<u32,maximum> index{};
        for(unsigned t=0;t<rows();t++){
            auto& path=route[labels[t]];
            for(unsigned j=0;j<path.size();j++){
                auto& src=col[j];u32 i=index[j]++;
                require(i<src.row.size()&&src.row[i]==t,"ordinal index");
                auto& dst=result[path[j]];
                require(dst.row.empty()||dst.row.back()<t,"channel collision");
                if(reading)dst.row.push_back(t);
                else dst.add(t,src.values[i],src.widths[i]);
            }
        }
        for(unsigned j=0;j<num;j++)require(index[j]==col[j].size(),"channel total");
        col.swap(result);num=allocated;
    }
    Buffer bytes(size_t n)const{
        Buffer out(n);size_t pos=0;
        std::array<u32,space> idx{};
        for(u32 t=0;t<rows();++t){
            auto& key=dictionary[labels[t]];size_t k=0;unsigned j=0;
            while(k<key.size()&&j<maximum){
                auto stop=key.find(char(mark),k);
                if(stop==std::string::npos)break;
                require(pos+stop-k<=n,"literal extent");
                if(stop>k){memcpy(out.data()+pos,key.data()+k,stop-k);pos+=stop-k;}
                u32 slot=route.empty()?j:route[labels[t]][j];
                const auto& c=col[slot];auto q=idx[slot]++;
                require(q<c.size()&&c.row[q]==t,"wrong event");
                auto v=c.values[q];u8 digits=c.widths[q];
                size_t advance=Bundle::spec(key,stop+1);
                if(key[stop+1]!=0){
                    Bundle::print(out,pos,key,stop+1,v);k=advance;++j;continue;
                }
                char buf[24];size_t written=std::to_chars(buf,buf+24,v).ptr-buf;
                size_t size=digits?digits:written;
                require(v<maxval&&written<=size&&size<=18&&pos+size<=n,"decimal extent");
                if(size>written)memset(out.data()+pos,'0',size-written);
                memcpy(out.data()+pos+size-written,buf,written);pos+=size;
                ++j;k=advance;
            }
            if(k<key.size()){
                require(pos+key.size()-k<=n,"final text extent");
                memcpy(out.data()+pos,key.data()+k,key.size()-k);pos+=key.size()-k;
            }
            if(t+1<rows()||terminated){require(pos<n,"row terminator");out[pos++]='\n';}
        }
        require(pos==n,"output size");return out;
    }
};
inline void put_width(Buffer& out,const Column& c){
    static constexpr auto p=[](){std::array<u64,19> v{1};for(unsigned k=1;k<19;k++)v[k]=10*v[k-1];return v;}();
    bool fixed=true,natural=true;
    for(unsigned i=0;i<c.size();i++){
        auto s=c.widths[i];fixed&=s==c.widths[0];natural&=s==1||c.values[i]>=p[s-1];
    }
    u8 tag=fixed?c.widths[0]:natural?0:19;
    out.push_back(tag);
    if(tag==19)for(unsigned i=0;i<c.size();i++){
        u8 t=c.widths[i];out.push_back((t>1&&c.values[i]<p[t-1])?t:0);
    }
}
inline void take_width(Reader& r,Column& c){
    auto mode=r.get();require(mode<=19,"width");
    if(mode==19){
        auto v=r.take(c.size());c.widths.assign(v.begin(),v.end());
    }else c.widths.assign(c.size(),mode);
}
// A zero-order event clock. Only entire byte-identical records repeat,
// including their newline state. Its payload is paid in the containing frame.
inline Buffer pack_intervals(View raw,Buffer& out,bool permit){
    if(!permit||raw.size()<1024){out.push_back(0);return {};}
    auto end_of=[&](size_t k){
        auto next=static_cast<const u8*>(memchr(raw.data()+k,'\n',raw.size()-k));
        return next?size_t(next-raw.data())+1:raw.size();
    };
    size_t start=0,previous=0,duplicates=0,seen=0;
    while(start<raw.size()&&seen<2048){
        size_t end=end_of(start);
        if(seen&&start-previous==end-start&&!memcmp(raw.data()+previous,raw.data()+start,end-start))++duplicates;
        previous=start;start=end;++seen;
    }
    if(duplicates*16<seen){out.push_back(0);return {};}
    Buffer distinct,lengths;
    for(size_t i=0;i<raw.size();){
        auto j=end_of(i);size_t length=j-i;u32 repeat=0;
        append(distinct,raw.subspan(i,length));
        while(j+length<=raw.size()&&raw[i+length-1]=='\n'&&!memcmp(raw.data()+i,raw.data()+j,length)){
            ++repeat;j+=length;
        }
        putnum(lengths,repeat);i=j;
    }
    if(distinct.size()+lengths.size()+16>=raw.size()){out.push_back(0);return {};}
    out.push_back(1);putnum(out,distinct.size());putnum(out,lengths.size());append(out,lengths);return distinct;
}
inline Buffer duplicate(View sparse,View intervals,size_t n){
    Reader r{intervals};Buffer b;b.reserve(n);
    for(size_t k=0;k<sparse.size();){
        auto stop=static_cast<const u8*>(memchr(sparse.data()+k,'\n',sparse.size()-k));
        auto end=stop?size_t(stop-sparse.data())+1:sparse.size();
        size_t times=1+r.count(n);
        require((end-k)*times<=n-b.size(),"expanded length");
        require(times==1||stop,"invalid terminal repetition");
        for(size_t q=0;q<times;q++)append(b,sparse.subspan(k,end-k));
        k=end;
    }
    r.end();require(b.size()==n,"byte count");return b;
}


inline void write_residuals(Buffer& out,const std::vector<u64>& v,bool sparse){
    if(!sparse){for(auto x:v)putnum(out,x);return;}
    for(size_t i=0;i<v.size();){
        auto b=i;while(i<v.size()&&!v[i])i++;
        putnum(out,i-b);
        if(i<v.size())putnum(out,v[i++]-1);
    }
}
inline std::vector<u64> get_residuals(Reader& r,size_t n,bool sparse){
    std::vector<u64> out(n);
    if(!sparse){for(auto& x:out)x=r.count(8000000000000000000ull);return out;}
    for(size_t i=0;i<n;){
        i+=r.count(n-i);
        if(i<n)out[i++]=1+r.count(8000000000000000000ull);
    }
    return out;
}
inline Buffer dictionary(const Column& c,unsigned n){
    Buffer b;std::unordered_map<u64,u32> seen;
    std::vector<u64> v;
    for(unsigned t=0;t<n;t++){
        auto x=c.values[t];auto [it,newval]=seen.try_emplace(x,u32(v.size()));
        if(newval){v.push_back(x);b.push_back(0);}
        else putnum(b,1+it->second);
    }
    Int prev=0;
    for(u64 x:v){putnum(b,fold(Int(x)-prev));prev=Int(x);}
    return b;
}
inline void unbook(Reader& r,Column& c){
    auto n=c.size();c.values.resize(n);
    u32 count=0;
    for(auto& x:c.values){
        auto k=r.count(count);
        x=k?k-1:count++;
    }
    std::vector<u64> dict(count);Int p=0;
    for(auto& z:dict){
        p+=unfold(r.count(2*maxval));
        require(p>=0&&u64(p)<maxval,"book range");z=u64(p);
    }
    for(auto& x:c.values)x=dict[x];
}
inline void planes(Buffer& out,const std::vector<u64>& v){
    u64 u=0;for(auto x:v)u|=x;
    u8 len=u8((std::bit_width(u)+7)/8);out.push_back(len);
    for(unsigned t=0;t<len;t++)for(auto x:v)out.push_back(u8(x>>(8*t)));
}
inline std::vector<u64> unplane(Reader& r,size_t n){
    u8 len=r.get();require(len<=8&&n*len<=r.left(),"byte planes");std::vector<u64> v(n);
    for(unsigned t=0;t<len;t++)for(auto& x:v)x|=u64(r.get())<<(8*t);
    for(auto x:v)require(x<=8000000000000000000ull,"magnitude bound");
    return v;
}
inline void runs(Buffer& out,const std::vector<u64>& v){
    // An innovation streak with constant residual may be a sustained
    // completion of a nonzero expert. Its extent is independent of value.
    for(size_t i=0;i<v.size();){
        auto b=i++;while(i<v.size()&&v[i]==v[b])++i;
        putnum(out,v[b]);putnum(out,i-b-1);
    }
}
inline std::vector<u64> unruns(Reader& r,size_t n){
    std::vector<u64> v;v.reserve(n);
    while(v.size()<n){
        auto x=r.count(8000000000000000000ull);
        auto m=r.count(n-v.size()-1)+1;v.insert(v.end(),m,x);
    }
    return v;
}



struct Civil {
    u8 marker=0;size_t rest=0;
    std::vector<std::string> shapes;
    std::vector<u32> labels;
    std::array<Column,10> channel;
    struct Stamp {size_t start=0,stop=0;u64 ticks=0;u8 resolution=0;std::string shape;};
    inline static bool two(View v,size_t i){return digit(v[i])&&digit(v[i+1]);}
    inline static unsigned pair(View v,size_t i){return 10*(v[i]-'0')+(v[i+1]-'0');}
    inline static bool date_join(u8 x){return x=='/'||x=='-'||x=='.';}
    static bool name(View v,size_t p,bool month){
        if(p+3>v.size())return false;
        auto k=std::string_view(reinterpret_cast<const char*>(v.data()+p),3);
        constexpr std::string_view months="JanFebMarAprMayJunJulAugSepOctNovDec";
        constexpr std::string_view days="MonTueWedThuFriSatSun";
        auto pos=(month?months:days).find(k);return pos!=std::string_view::npos&&pos%3==0;
    }
    static size_t anchor(View v,size_t p){
        if(p<5)return p;
        auto sep=v[p-1];
        if(sep!='T'&&sep!=' '&&sep!=':'&&sep!='-')return p;
        // Recognize the punctuation pattern of two/three numeric fields,
        // a day and abbreviated month, or an abbreviated month and day.
        size_t q=p-1;
        if(q>=10&&date_join(v[q-3])&&v[q-6]==v[q-3]&&two(v,q-2)&&two(v,q-5)&&two(v,q-8)&&two(v,q-10))
            return q-10;
        if(q>=11&&date_join(v[q-5])&&v[q-9]==v[q-5]&&two(v,q-2)&&two(v,q-4)&&two(v,q-11)&&name(v,q-8,true))
            return q-11;
        if(q>=8&&date_join(v[q-3])&&v[q-6]==v[q-3]&&two(v,q-2)&&two(v,q-5)&&two(v,q-8))
            return q-8;
        if(q>=5&&date_join(v[q-3])&&two(v,q-2)&&two(v,q-5))return q-5;
        if(q>=5&&digit(v[q-1])){
            size_t b=q-1;if(b&&digit(v[b-1]))--b;
            unsigned space=0;while(b&&v[b-1]==' '&&space<2){++space;--b;}
            if(space&&b>=3&&name(v,b-3,true)){
                b-=3;if(b>=4&&v[b-1]==' '&&name(v,b-4,false))b-=4;
                return b;
            }
        }
        return p;
    }
    static bool extract(View row,unsigned option,Stamp& s){
        if(row.size()<8)return false;
        size_t limit=std::min<size_t>(option>=4?512:96,row.size()-8);
        for(size_t i=0;i<=limit;i++){
            auto split=row[i+2];
            if(split!=':'&&!((option==3||option==4||option==6)&&split=='.'))continue;
            if(row[i+5]!=split||!two(row,i)||!two(row,i+3)||!two(row,i+6))continue;
            if((i&&digit(row[i-1]))||(i+8<row.size()&&digit(row[i+8])))continue;
            auto a=pair(row,i),b=pair(row,i+3),c=pair(row,i+6);
            if(a>=24||b>=60||c>=60)continue;
            size_t stop=i+8;u64 value=(a*60+b)*60+c;
            unsigned precision=0;u8 fraction=0;
            if(stop+1<row.size()&&(row[stop]=='.'||row[stop]==',')&&digit(row[stop+1])){
                fraction=row[stop++];
                while(stop<row.size()&&digit(row[stop])&&precision<10){value=10*value+row[stop++]-'0';precision++;}
                if(precision>9)continue;
            }
            if(split!=':'&&precision<3)continue;
            s.start=option>=2?anchor(row,i):i;
            if(option==5||option==6){
                bool contains_text=false;
                for(auto j=s.start;j<i;j++)if(alpha(row[j])&&row[j]!='T')contains_text=true;
                if(!contains_text)s.start=i;
            }
            s.stop=stop;s.ticks=value;s.resolution=u8(precision);
            s.shape.clear();s.shape.push_back(char(precision));s.shape.push_back(char(split));s.shape.push_back(char(fraction));
            s.shape.append(reinterpret_cast<const char*>(row.data()+s.start),i-s.start);
            return true;
        }
        return false;
    }
    static View line(View raw,size_t& pos){
        auto start=pos;auto q=static_cast<const u8*>(memchr(raw.data()+pos,'\n',raw.size()-pos));
        size_t stop=q?size_t(q-raw.data()):raw.size();pos=stop+bool(q);return raw.subspan(start,stop-start);
    }
    Buffer prepare(View raw,unsigned option){
        if(!option||raw.size()<16)return {};
        unsigned hits=0,probe=0;
        Stamp stamp;
        for(size_t start=0;start<raw.size()&&probe<768;probe++){
            auto row=line(raw,start);hits+=extract(row,option,stamp);
        }
        if(hits*6<probe)return {};
        for(u8 k:{6,7,8,11,12,14,15,16,17,18,19,20,21,22,23,24})
            if(!memchr(raw.data(),k,raw.size())){marker=k;break;}
        if(!marker)return {};
        Buffer tmp;tmp.reserve(raw.size());
        std::unordered_map<std::string,u32> keys;
        for(size_t pos=0;pos<raw.size();){
            size_t begin=pos;auto row=line(raw,pos);
            if(!extract(row,option,stamp)){labels.push_back(0);append(tmp,raw.subspan(begin,pos-begin));continue;}
            auto [it,fresh]=keys.try_emplace(stamp.shape,u32(keys.size()+1));
            if(fresh)shapes.push_back(stamp.shape);
            channel[stamp.resolution].add(u32(labels.size()),stamp.ticks,16);
            labels.push_back(it->second);
            append(tmp,row.first(stamp.start));tmp.push_back(marker);
            append(tmp,raw.subspan(begin+stamp.stop,pos-begin-stamp.stop));
        }
        rest=tmp.size();return tmp;
    }
    void write(Buffer& out)const{
        out.push_back(marker);if(!marker)return;
        putnum(out,rest);putnum(out,shapes.size());
        for(auto& s:shapes){
            putnum(out,s.size());append(out,View(reinterpret_cast<const u8*>(s.data()),s.size()));
        }
        for(auto z:labels)putnum(out,z);
    }
    void read(Reader& rd,size_t size,unsigned rows){
        marker=rd.get();if(!marker){rest=size;return;}
        rest=rd.count(size);
        auto n=rd.count(rows);
        for(u32 j=0;j<n;j++){
            auto v=rd.take(rd.count(40));
            require(v.size()>=3&&v[0]<=9,"clock program");
            shapes.emplace_back(reinterpret_cast<const char*>(v.data()),v.size());
        }
        for(u32 i=0;i<rows;i++){
            u32 z=rd.count(n);labels.push_back(z);
            if(z)channel[u8(shapes[z-1][0])].row.push_back(i);
        }
    }
    Buffer restore(View packed,size_t size)const{
        require(marker&&packed.size()==rest,"clock buffer");
        Buffer out;out.reserve(size);std::array<u32,10> rank{};size_t i=0;
        auto emit=[&](unsigned d){out.push_back(u8('0'+d/10));out.push_back(u8('0'+d%10));};
        for(auto z:labels){
            require(i<packed.size(),"clock row count");
            auto s=i;auto row=line(packed,i);
            if(!z){append(out,packed.subspan(s,i-s));continue;}
            auto loc=std::find(row.begin(),row.end(),marker);require(loc!=row.end(),"clock field absent");
            auto pos=size_t(loc-row.begin());
            append(out,row.first(pos));auto& shape=shapes[z-1];auto prec=u8(shape[0]);
            auto x=channel[prec].values[rank[prec]++];
            char digits[10];
            for(unsigned k=prec;k-->0;){digits[k]=char('0'+x%10);x/=10;}
            require(x<86400,"time of day");
            append(out,View(reinterpret_cast<const u8*>(shape.data()+3),shape.size()-3));
            emit(x/3600);out.push_back(shape[1]);emit((x/60)%60);out.push_back(shape[1]);emit(x%60);
            if(prec){out.push_back(shape[2]);out.insert(out.end(),digits,digits+prec);}
            append(out,packed.subspan(s+pos+1,i-s-pos-1));
        }
        require(i==packed.size()&&out.size()==size,"clock expansion");return out;
    }
};

struct Config {
    unsigned roles=2,lex=7,hex=1,bundle=1,dormant=1,calendar=2,header=1,timeview=5;
    unsigned trial=2048;
    bool packed=true,streaks=true,intervals=true;
    unsigned ids=1,span=3,learn=0,context=3,side=0,reverse=2,charge=100,verify=1;
    unsigned whole=0,force=0,adapt=1,decay=4,bias=0,shape=2,style=2,escape=2,elite=0;
};
enum Representation:u8{Raw,Step,Slope,Flip,Low,Wrap,Table,rep_count};
enum Kind:u8{Variable,Gap,Plane,Uniform,kind_count};
inline std::vector<u64> transform(const Column& c,unsigned n,Representation rep,Buffer& out){
    std::vector<u64> values;values.reserve(n);Int lo=0,span=0;
    if(rep==Low||rep==Wrap){
        auto range=std::minmax_element(c.values.begin(),c.values.begin()+n);
        lo=Int(*range.first);span=Int(*range.second)-lo+1;
        putnum(out,u64(lo));if(rep==Wrap)putnum(out,u64(span));
    }
    Int prev=lo,step=0;
    for(unsigned i=0;i<n;i++){
        auto x=Int(c.values[i]);Int diff=x-prev;
        u64 v;
        if(rep==Raw)v=u64(x);
        else if(rep==Step)v=fold(diff);
        else if(rep==Slope)v=fold(diff-step);
        else if(rep==Flip)v=u64(x)^u64(prev);
        else if(rep==Low)v=u64(x-lo);
        else{
            auto delta=diff;
            if(delta>span/2)delta-=span;else if(delta<-(span/2))delta+=span;
            v=fold(delta);
        }
        values.push_back(v);prev=x;step=diff;
    }
    return values;
}
inline void encode_values(Buffer& dest,const std::vector<u64>& v,Kind mode){
    if(mode==Plane)planes(dest,v);
    else if(mode==Uniform)runs(dest,v);
    else write_residuals(dest,v,mode==Gap);
}
// Only allocation is reused. Every size query is a separate one-shot
// Zstandard frame with level one and no preceding dictionary.
struct Estimator {
    ZSTD_CCtx* context;
    Buffer storage;
    Estimator():context(ZSTD_createCCtx()){require(context!=nullptr,"estimator context");}
    Estimator(const Estimator&)=delete;
    Estimator& operator=(const Estimator&)=delete;
    ~Estimator(){ZSTD_freeCCtx(context);}
    size_t size(View v){
        size_t bound=ZSTD_compressBound(v.size());
        if(storage.size()<bound)storage.resize(bound);
        auto size=ZSTD_compressCCtx(context,storage.data(),bound,v.data(),v.size(),1);
        require(!ZSTD_isError(size),"estimate failed");return size;
    }
};
inline size_t estimate(View v){
    if(v.size()<56)return v.size();
    thread_local Estimator encoder;
    return std::min(v.size(),encoder.size(v));
}
inline u8 choose(const Column& c,const Config& cfg,size_t* objective=nullptr){
    unsigned n=std::min<size_t>(cfg.trial,c.size());size_t best=~size_t(0);u8 chosen=Step;
    for(unsigned rep=0;rep<rep_count;rep++){
        if(!cfg.packed&&rep!=Step)continue;
        if(rep==Table){
            if(n<24)continue;
            auto u=estimate(dictionary(c,n));
            if(u<best){best=u;chosen=Table;}
            continue;
        }
        Buffer header;auto v=transform(c,n,Representation(rep),header);
        u32 exact=0,repeat=0;
        for(unsigned t=0;t<n;t++){exact+=v[t]==0;repeat+=t>0&&v[t]==v[t-1];}
        for(unsigned m=0;m<kind_count;m++){
            if(!cfg.packed&&m!=Variable)continue;
            if(m==Gap&&exact*4<n)continue;
            if(m==Uniform&&(repeat*3<n||!cfg.streaks))continue;
            if(m==Plane&&n<8)continue;
            Buffer bytes(header);encode_values(bytes,v,Kind(m));
            auto cost=estimate(bytes);
            if(cost<best){best=cost;chosen=u8(rep+8*m);}
        }
    }
    if(objective)*objective=best;
    return chosen;
}
inline void write_wire(Buffer& out,const Column& c,u8 id){
    out.push_back(id);
    auto rep=Representation(id%8);
    if(rep==Table){append(out,dictionary(c,c.size()));return;}
    auto v=transform(c,c.size(),rep,out);
    encode_values(out,v,Kind(id/8));
}
inline void read_wire(Reader& r,Column& c){
    auto tag=r.get();require(tag/8<kind_count&&tag%8<rep_count,"representation");
    auto rep=Representation(tag%8);auto form=Kind(tag/8);
    if(rep==Table){unbook(r,c);return;}
    auto n=c.size();Int lo=0,span=0;
    if(rep==Low||rep==Wrap)lo=Int(r.count(maxval-1));
    if(rep==Wrap){span=Int(r.count(maxval-lo));require(span>0,"zero span");}
    auto v=form==Plane?unplane(r,n):form==Uniform?unruns(r,n):get_residuals(r,n,form==Gap);
    c.values.resize(n);
    Int prev=lo,step=0;
    for(unsigned i=0;i<n;i++){
        u64 y=v[i];require(y<=4*maxval,"innovation overflow");Int x=0;
        switch(rep){
            case Raw:x=Int(y);break;
            case Step:x=prev+unfold(y);break;
            case Slope:x=prev+step+unfold(y);break;
            case Flip:x=Int(y^u64(prev));break;
            case Low:x=lo+Int(y);break;
            case Wrap:
                x=prev+unfold(y);
                if(x>=lo+span)x-=span;else if(x<lo)x+=span;
                require(x>=lo&&x<lo+span,"wrap");break;
            default:require(false,"representation");
        }
        require(x>=0&&x<Int(maxval),"scalar bounds");step=x-prev;prev=x;
        c.values[i]=u64(x);
    }
}

constexpr Int domain=Int(maxval);


inline Int reduce(Int x){return x<0?x+domain:x>=domain?x-domain:x;}
inline u64 symbol(Int x,Int a){
    auto z=x-a;
    if(z>=domain/2)z-=domain;
    else if(z< -domain/2)z+=domain;
    return fold(z);
}
constexpr unsigned K=8,T=2*K+1,unit=32;
using Points=std::array<Int,K>;
using Weights=std::array<u32,T>;
struct Counts{
    std::array<u16,T> count{};
    unsigned n=0;
    void update(const Weights& observation,unsigned horizon){
        if(n>=horizon){n=0;for(auto& x:count){x>>=1;n+=x;}}
        for(unsigned j=0;j<T;j++)count[j]+=observation[j];
        n+=unit;
    }
};
struct Cumulative{u32 before=0,mass=0;};
struct Shape{
    std::array<u16,128> freq{};
    std::array<u8,129> cdf{};
    u32 sum=0,due=0;
    void start(unsigned w){
        for(unsigned j=0;j<=w;j++)cdf[j]=u8(j*(128/w));
    }
    void add(unsigned k,u32 reward,unsigned w){
        require(k<w&&reward<=unit,"shape credit");
        freq[k]+=u16(reward);sum+=reward;due+=reward;
        if(due<64)return;
        u32 at=0;
        for(unsigned i=0;i<w;i++){
            at+=freq[i];
            cdf[i+1]=u8(i+1+((128-w)*at+sum/2)/sum);
        }
        require(at==sum&&cdf[w]==128,"shape mass");
        due=0;
        if(sum>=4096){sum=0;for(unsigned i=0;i<w;i++){freq[i]>>=1;sum+=freq[i];}}
    }
    u32 bins(unsigned k)const{return cdf[k+1]-cdf[k];}
};
struct Densities{
    std::array<Shape,K> forms{};
    unsigned stride=0;
    explicit Densities(const Config& cfg):stride(cfg.shape==2?1u:0u){
        if(cfg.shape&&cfg.span)for(auto& s:forms)s.start(1u<<cfg.span);
    }
    const Shape& operator[](unsigned j)const{return forms[j*stride];}
    void push(unsigned j,unsigned code,unsigned value,unsigned w){forms[j*stride].add(code,value,w);}
};
struct Distribution{
    Points center{},lower{};
    Weights mass{};
    u32 width=0,total=0,escape=0,budget=1;
    const Densities* law=nullptr;
    void init(const Points& sites,const Weights& weights,u32 scale,unsigned tilt=0,const Densities* g=nullptr){
        center=sites;mass=weights;width=scale;law=g;budget=law?128:width;
        escape=weights[T-1]*budget;
        total=escape;
        for(unsigned j=0;j<K;j++){
            lower[j]=std::clamp(center[j]-Int(tilt==1?0u:tilt==2?width-1:(width-1)/2),Int(0),domain-width);
            total+=(mass[j]+mass[j+K])*budget;
        }
        require(total>0&&total<(1u<<23)&&escape>0,"range precision");
    }
    Cumulative span(Int x)const{
        u32 start=0,hits=0;
        for(unsigned j=0;j<K;j++){
            auto n=mass[j]*budget;
            start+=(center[j]<x?n:0);hits+=(center[j]==x?n:0);
            auto off=u64(x-lower[j]);
            if(off<width){
                start+=mass[K+j]*(law?u32((*law)[j].cdf[off]):u32(off));
                hits+=mass[K+j]*(law?(*law)[j].bins(off):1u);
            }else if(x>=lower[j])start+=mass[K+j]*budget;
        }
        return {start,hits};
    }
    // The component containing the rank in centre order brackets the
    // symbol even though the component supports overlap. No search over D.
    Int pivot(u32 rank)const{
        std::array<u8,K> order{};
        for(unsigned j=0;j<K;j++){
            auto at=j;
            while(at&&center[order[at-1]]>center[j]){
                order[at]=order[at-1];--at;
            }
            order[at]=u8(j);
        }
        for(auto j:order){
            auto w=(mass[j]+mass[K+j])*budget;
            if(rank<w)return j;
            rank-=w;
        }
        throw std::runtime_error("missing bracket");
    }
    std::pair<Int,Cumulative> inverse(u32 rank)const{
        require(rank<total,"rank outside arithmetic range");
        if(rank>=total-escape)return {domain,{total-escape,escape}};
        #ifdef DENSITY_FULL_BRACKET
        Int left=domain,right=0;
        for(unsigned k=0;k<K;k++)if(mass[k]+mass[k+K]){
            left=std::min(left,lower[k]);right=std::max(right,lower[k]+width);
        }
        require(left<right,"empty envelope");
        Int mid=left+(right-left)/2;
#else
        unsigned j=unsigned(pivot(rank));auto mid=center[j],left=lower[j],right=left+width;
#endif
        for(;;){
            auto c=span(mid);
            if(rank<c.before)right=mid;
            else if(rank>=c.before+c.mass)left=mid+1;
            else return {mid,c};
            require(left<right,"empty quantile bracket");
            mid=left+(right-left)/2;
        }
    }
    // A fixed budget of integer credit is distributed over all generating
    // causes of the observed symbol. The escape has its own support.
    Weights learn(Int x,u32 denom,unsigned policy)const{
        Weights out{};
        if(x==domain){out[T-1]=unit;return out;}
        require(denom,"observation outside predictive support");
        u32 peak=0,winner=0,sum=0,members=0;
        for(unsigned j=0;j<K;j++){
            auto a=center[j]==x?mass[j]*budget:0u;
            auto off=u64(x-lower[j]);auto b=off<width?mass[j+K]*(law?(*law)[j].bins(off):1u):0u;
            out[j]=a;out[j+K]=b;
            if(a>peak){peak=a;winner=j;}
            if(b>peak){peak=b;winner=j+K;}
            members+=u32(a>0)+u32(b>0);
        }
        require(peak,"no credited cause");
        if(members==1||policy==1){
            out.fill(0);out[winner]=unit;return out;
        }
        if(policy==2){
            for(auto& v:out)if(v)v=1;
            denom=members;
        }
        // Round a cumulative posterior, so the budget is exact. The
        // per-component error in units is less than one.
        u32 at=0;
        for(auto& v:out)if(v){
            at+=v;
            u32 next=(at*unit+denom/2)/denom;
            v=next-sum;sum=next;
        }
        require(sum==unit&&at==denom,"posterior normalization");
        return out;
    }
};
struct Encoder:Nibble::Encoder{
    void take(Cumulative c,u32 total){
        require(c.mass&&c.before+c.mass<=total,"encoding interval");
        auto pulse=extent/total;pos+=c.before*pulse;extent=c.mass*pulse;
        while(extent<(1u<<24)){extent<<=8;move();}
    }
    Buffer finish(){
        for(unsigned i=0;i<5;i++)move();
        return std::move(out);
    }
};
struct Decoder:Nibble::Decoder{
    explicit Decoder(View v):Nibble::Decoder(v){}
    u32 rank(u32 total)const{return pos/(extent/total);}
    void take(Cumulative c,u32 total){
        auto pulse=extent/total;pos-=c.before*pulse;extent=c.mass*pulse;
        require(pos<extent,"decoding interval");
        while(extent<(1u<<24)){extent<<=8;pos=pos*256+src.get();}
    }
    void finish(){src.end();require(!pos,"range suffix");}
};
struct Learner {
    Counts global;
    std::vector<Counts> local;
    unsigned memo=0;
    Densities bank;
    explicit Learner(const Config& cfg):local(cfg.context?512:1),bank(cfg){}
    unsigned index(u32 label,unsigned mode)const{
        if(!mode)return 0;
        unsigned x=mode==1?label:mode==2?memo:(label*71u)^memo;
        return (x*2654435761u)>>23;
    }
    Distribution predict(const Points& p,unsigned ix,const Config& cfg,unsigned chosen=0)const{
        const auto& y=local[ix];Weights w{};
        for(unsigned j=0;j<T;j++){
            auto v=cfg.learn==3?0u:global.count[j]+(cfg.context?8u*y.count[j]:0u);
            w[j]=(j>=K&&j<2*K&&cfg.span==0)?0u:v+(j==T-1?4u:1u);
        }
        if(cfg.learn==4){
            unsigned choose=chosen;
            for(unsigned j=0;j<K;j++)if(j!=choose)w[j]=w[K+j]=0;
        }
        Distribution a;a.init(p,w,1u<<cfg.span,cfg.bias,(cfg.shape&&cfg.span)?&bank:nullptr);return a;
    }
    void see(const Distribution& d,Int x,Cumulative c,unsigned ix,const Config& cfg){
        auto v=d.learn(x,c.mass,cfg.learn);
        if(d.law&&x!=domain)for(unsigned j=0;j<K;j++)if(v[K+j])bank.push(j,unsigned(x-d.lower[j]),v[K+j],d.width);
        global.update(v,256u<<cfg.decay);local[ix].update(v,256u<<cfg.decay);
        unsigned imax=0;
        for(unsigned j=1;j<T;j++)if(v[j]>v[imax])imax=j;
        memo=imax;
    }
};

struct Axis {
    const Ledger& d;
    std::vector<Int> last,head;
    explicit Axis(const Ledger& src):d(src),last(src.rows(),-1),head(src.rows(),-1){}
    void record(const Column& c){
        for(unsigned j=0;j<c.size();j++){
            auto t=c.row[j];Int x=c.values[j];
            last[t]=x;if(head[t]<0)head[t]=x;
        }
    }
    Int read(u32 t,unsigned scheme)const{
        if(scheme==1)return head[t];
        if(scheme==2)return -1;
        return last[t];
    }
};
struct Signal{
    struct Rec{Int x=0,side=-1,slope=0,first=0;bool ready=false;};
    struct Entry{Int key=-1,x=0,step=0;};
    Int past=0,past2=0,anchor=-1;
    std::vector<Rec> layout;
    std::vector<Entry> memo;
    explicit Signal(size_t slots):layout(std::min<size_t>(slots,4096)),memo(4096){}
    auto at(u32 z){return z%layout.size();}
    static unsigned index(Int v){return (u64(v)*0x9e3779b97f4a7c15ull)>>52;}
    Points get(u32 z,Int y,unsigned style){
        const auto& a=layout[at(z)];const auto& t=memo[index(y)];
        auto side=y<0?a.x:y;
        auto trend=reduce(2*past-past2);auto line=reduce(a.x+a.slope);
        auto keyed=y>=0&&t.key==y;
        auto constlag=a.ready&&y>=0?reduce(y+a.first):a.x;
        auto ahead=keyed?reduce(t.x+t.step):line;
        auto shift=y<0||anchor<0?past:reduce(past+y-anchor);
        auto within=y<0||a.side<0?a.x:reduce(a.x+y-a.side);
        Points p{past,a.x,trend,side,shift,keyed?t.x:a.x,within,0};
        switch(style){
            case 1:p[2]=line;p[7]=constlag;break;
            case 2:p[2]=line;p[7]=ahead;break;
            case 3:p[7]=constlag;break;
            case 4:p[2]=constlag;p[7]=ahead;break;
            case 5:p[2]=reduce(past+1);p[7]=line;break;
            case 6:p[2]=line;p[7]=reduce(past+1);p[6]=ahead;break;
            case 7:p[7]=ahead;break;
            case 8:p[2]=line;break;
            default:require(style==0,"signal profile");
        }
        return p;
    }
    void record(u32 z,Int y,Int x){
        auto& a=layout[at(z)];
        if(y>=0&&!a.ready){a.first=x-y;a.ready=true;}
        a.slope=x-a.x;a.x=x;a.side=y;
        if(y>=0){
            auto& t=memo[index(y)];auto step=t.key==y?x-t.x:0;
            t={y,x,step};
        }
        past2=past;past=x;anchor=y;
    }
};
inline unsigned best_origin(const std::array<u64,K>& cost){
    return std::min_element(cost.begin(),cost.end())-cost.begin();
}
inline unsigned one(const Axis& axes,const Column& c,unsigned n,const Config& opt){
    std::array<u64,K> cost{};Signal h(axes.d.dictionary.size());
    for(unsigned i=0;i<n;i++){
        auto t=c.row[i],z=axes.d.labels[t];Int y=axes.read(t,opt.side),x=c.values[i];
        auto a=h.get(z,y,opt.style);
        for(unsigned k=0;k<K;k++)cost[k]+=2*std::bit_width(1+symbol(x,a[k]))-1;
        h.record(z,y,x);
    }
    return best_origin(cost);
}
struct Outside {
    // Work only on actual exceptions. Each forecast depends on the
    // preceding exceptions, never on a hidden component of this one.
    std::array<u64,K> cost{};
    unsigned best=0;Int raw=0,prev=0;
    void observe(const Points& p,Int x){
        for(unsigned j=0;j<K;j++){
            u64 v=symbol(x,p[j]);
            cost[j]=cost[j]-(cost[j]>>3)+(2*std::bit_width(v+1)-1);
        }
        best=best_origin(cost);prev=raw;raw=x;
    }
    Int prediction(unsigned j,const Points& p)const{
        if(j<K)return p[j];
        if(j==K)return p[best];
        if(j==K+1)return raw;
        if(j==K+2)return reduce(raw*2-prev);
        return 0;
    }
};
struct Tail {
    static constexpr unsigned forms=K+4;
    std::vector<std::array<u64,forms>> alternatives;
    std::array<u64,forms> cost{};
    Outside tracker;
    void add(const Points& p,Int x,unsigned scheme){
        auto& a=alternatives.emplace_back();
        unsigned end=scheme?forms:K;
        for(unsigned j=0;j<end;j++){
            a[j]=symbol(x,tracker.prediction(j,p));
            cost[j]+=2*std::bit_width(1+a[j])-1;
        }
        if(scheme)tracker.observe(p,x);
    }
    void emit(Buffer& out,const Config& cfg)const{
        auto n=alternatives.size();putnum(out,n);
        if(!n)return;
        unsigned end=cfg.escape?forms:K;
        unsigned j=std::min_element(cost.begin(),cost.begin()+end)-cost.begin();
        Column subset;subset.row.resize(std::min<size_t>(cfg.trial,n));subset.values.resize(subset.size());
        size_t best=~size_t(0);u8 kind=0;
        auto offer=[&](unsigned test){
            for(unsigned i=0;i<subset.size();i++)subset.values[i]=alternatives[i][test];
            size_t price=0;auto code=choose(subset,cfg,&price);
            if(price<best){best=price;j=test;kind=code;}
        };
        unsigned initial=j;offer(initial);
        if(cfg.escape>=2&&n>=36){
            // The pilot screens out alternatives tied with the initial gamma score.
            for(unsigned k=0;k<end;k++)if(k!=initial){
                if(cost[k]==cost[initial])continue;
                if(cfg.escape==2&&k!=K&&k!=K+1&&k!=K+3)continue;
                if(cfg.escape==3&&cost[k]*3>cost[initial]*4&&k!=K+3)continue;
                offer(k);
            }
        }
        out.push_back(j);
        Column u;u.row.resize(n);u.values.reserve(n);
        for(auto& a:alternatives)u.values.push_back(a[j]);
        write_wire(out,u,kind);
    }
};
inline Buffer mixture(const Axis& axes,const Column& c,unsigned n,const Config& opt,unsigned given=K){
    unsigned fixed=opt.learn==4?(given<K?given:one(axes,c,std::min(n,opt.trial),opt)):0;
    Signal h(axes.d.dictionary.size());Learner L(opt);Tail tail;
    Encoder en;
    for(unsigned i=0;i<n;i++){
        u32 t=c.row[i],z=axes.d.labels[t];Int y=axes.read(t,opt.side),x=c.values[i];
        auto p=h.get(z,y,opt.style);auto ix=L.index(z,opt.context);
        auto d=L.predict(p,ix,opt,fixed);auto r=d.span(x);
        bool outside=!r.mass;
        if(outside){
            r={d.total-d.escape,d.escape};
            tail.add(p,x,opt.escape);
        }
        en.take(r,d.total);L.see(d,outside?domain:x,r,ix,opt);
        h.record(z,y,x);
    }
    Buffer out;
    if(opt.learn==4)out.push_back(fixed);
    auto body=en.finish();putnum(out,body.size());append(out,body);
    tail.emit(out,opt);
    return out;
}
struct Receiver{
    Signal h;
    Learner law;
    unsigned fixed=0;
    Decoder dec;
    Column residual;
    unsigned ref=0;Outside tracker;
    u32 cursor=0;unsigned shift=0;
    Receiver(Reader& rd,const Ledger& d,Column& c,const Config& opt):
        h(d.dictionary.size()),law(opt),fixed(opt.learn==4?rd.get():0),dec(rd.take(rd.count(rd.left()))){
        shift=opt.span;require(fixed<K,"origin");auto n=c.size();
        residual.row.resize(rd.count(n));
        if(residual.size()){
            ref=rd.get();require(ref<Tail::forms,"tail centre");read_wire(rd,residual);
        }
        c.values.resize(n);
    }
    Int advance(u32 z,Int y,Config opt){
        opt.span=shift;
        auto p=h.get(z,y,opt.style);auto ix=law.index(z,opt.context);
        auto d=law.predict(p,ix,opt,fixed);auto [x,r]=d.inverse(dec.rank(d.total));
        dec.take(r,d.total);law.see(d,x,r,ix,opt);
        if(x==domain){
            require(cursor<residual.size(),"tail size");
            x=reduce(tracker.prediction(ref,p)+unfold(residual.values[cursor++]));
            if(ref>=K)tracker.observe(p,x);
            require(!d.span(x).mass,"noncanonical exception");
        }
        h.record(z,y,x);return x;
    }
    void finish(){dec.finish();require(cursor==residual.size(),"tail suffix");}
};
inline void unmix(Reader& rd,const Axis& axes,Column& c,const Config& opt){
    Receiver r(rd,axes.d,c,opt);
    for(unsigned i=0;i<c.size();i++){
        auto t=c.row[i],z=axes.d.labels[t];
        c.values[i]=r.advance(z,axes.read(t,opt.side),opt);
    }
    r.finish();
}
inline void emit(Buffer& bytes,const Axis& axes,const Column& c,const Config& cfg){
    put_width(bytes,c);
    unsigned n=std::min<size_t>(cfg.trial,c.size());
    size_t base=0;auto standard=choose(c,cfg,&base);
    if(!cfg.whole&&n>=48&&(cfg.force||base>n/24)){
        Config model=cfg;
        Buffer best;size_t paid=~size_t(0);
        auto offer=[&](unsigned shift){
            auto param=cfg;param.span=shift;
            for(unsigned single=cfg.elite?0u:K;single<(cfg.elite?K:K+1);single++){
                auto tape=mixture(axes,c,n,param,single);
                auto price=estimate(tape)+4;
                if(price<paid){paid=price;best.swap(tape);model=param;}
            }
        };
        offer(cfg.span);
        if(cfg.adapt&&cfg.span){
            offer(0);
            if(cfg.adapt>=2&&cfg.span!=6)offer(6);
            if(cfg.adapt>=3&&cfg.span!=1)offer(1);
        }
        if(cfg.force||paid*100<base*cfg.charge){
            if(c.size()>n)best=mixture(axes,c,c.size(),model,cfg.elite?unsigned(best.front()):K);
            if(cfg.verify&&!cfg.force){
                Buffer plain;write_wire(plain,c,standard);
                auto a=estimate(best),b=estimate(plain);
                if(cfg.verify>=2&&std::min(a,b)>=256&&a*5>4*b&&b*5>4*a){
                    a=xpack(best,1).size();b=xpack(plain,1).size();
                }
                if(100*a>=cfg.charge*b){
                    bytes.push_back(0);append(bytes,plain);return;
                }
            }
            bytes.push_back(1+model.span);append(bytes,best);return;
        }
    }
    bytes.push_back(0);write_wire(bytes,c,standard);
}
inline void parse(Reader& rd,const Axis& axes,Column& c,Config cfg){
    take_width(rd,c);auto choice=rd.get();require(choice<=8,"channel type");
    if(choice){cfg.span=choice-1;unmix(rd,axes,c,cfg);}else read_wire(rd,c);
}
// Supply each hole with its actual physical predecessor. Computed at
// encoding from the input and at decoding from the recovered row prefix.
inline Int select(u32 j,Int last,Int first,Int carry,unsigned type){
    if(type==1)return first;
    if(type==2)return -1;
    if(type==3)return j?last:carry;
    return last;
}
inline void row_encode(Buffer& out,Ledger& d,const Axis& wall,const Config& cfg){
    std::array<std::vector<Int>,space> ref;
    std::array<u32,space> at{};
    for(unsigned j=0;j<d.num;j++)ref[j].resize(d.col[j].size());
    for(unsigned t=0;t<d.rows();t++){
        auto& path=d.route[d.labels[t]];Int prev=-1,first=-1;
        for(unsigned j=0;j<path.size();j++){
            auto k=path[j];auto i=at[k]++;
            ref[k][i]=select(j,prev,first,wall.last[t],cfg.side);
            prev=d.col[k].values[i];if(!j)first=prev;
        }
    }
    Axis axes(d);Config option=cfg;option.side=0;
    for(unsigned k=0;k<d.num;k++){
        auto& c=d.col[k];require(at[k]==c.size(),"row schedule");
        for(unsigned j=0;j<c.size();j++)axes.last[c.row[j]]=ref[k][j];
        emit(out,axes,c,option);
    }
}
inline void row_decode(Reader& rd,Ledger& d,const Axis& wall,const Config& cfg){
    std::array<std::optional<Receiver>,space> active;
    std::array<u32,space> at{};
    for(unsigned k=0;k<d.num;k++){
        auto& c=d.col[k];take_width(rd,c);auto kind=rd.get();
        require(kind<=8,"channel choice");
        if(kind){auto p=cfg;p.span=kind-1;active[k].emplace(rd,d,c,p);}else read_wire(rd,c);
    }
    for(unsigned t=0;t<d.rows();t++){
        auto z=d.labels[t];auto& path=d.route[z];Int prev=-1,first=-1;
        for(unsigned j=0;j<path.size();j++){
            auto k=path[j];auto i=at[k]++;auto& a=d.col[k].values[i];
            if(active[k])a=active[k]->advance(z,select(j,prev,first,wall.last[t],cfg.side),cfg);
            prev=Int(a);if(!j)first=prev;
        }
    }
    for(unsigned j=0;j<d.num;j++){
        require(at[j]==d.col[j].size(),"decoded row schedule");
        if(active[j])active[j]->finish();
    }
}
inline Buffer forward(View raw,Config cfg){
    Buffer out;auto compact=pack_intervals(raw,out,cfg.intervals);if(!compact.empty())raw=View(compact);
    Civil wall;auto body=wall.prepare(raw,cfg.timeview);if(wall.marker)raw=View(body);
    Ledger d;d.take(raw,true,cfg.bundle,cfg.lex,cfg.hex,cfg.calendar);d.fold_stable(cfg.dormant);
    d.write(out,2,cfg.header,cfg.ids);
    for(auto tag:{cfg.roles,cfg.span,cfg.learn,cfg.context,cfg.side,cfg.reverse,cfg.decay,cfg.bias,cfg.shape,cfg.style})out.push_back(u8(tag));
    d.allocate(cfg.roles,false);wall.write(out);Axis shared(d);
    auto process=[&](Column& c){emit(out,shared,c,cfg);shared.record(c);};
    for(auto& c:wall.channel)if(c.size())process(c);
    if(d.num&&cfg.reverse==2)row_encode(out,d,shared,cfg);
    else for(unsigned i=0;i<d.num;i++)process(d.col[cfg.reverse?d.num-1-i:i]);
    return out;
}
inline bool valid(const Config& c){return c.roles>0&&c.roles<=8&&c.span<=7&&c.learn<=4&&c.context<=3&&c.side<=3&&c.reverse<=2&&c.decay<=4&&c.bias<=2&&c.shape<=2&&c.style<=8;}
inline Buffer back(View bytes,size_t n){
    Reader rd{bytes};auto rle=rd.get();require(rle<=1,"repeat signal");View lens;auto size=n;
    if(rle){size=rd.count(n);lens=rd.take(rd.count(n));}
    Ledger d;d.read(rd,size);
    Config cfg;cfg.roles=rd.get();cfg.span=rd.get();cfg.learn=rd.get();cfg.context=rd.get();cfg.side=rd.get();cfg.reverse=rd.get();cfg.decay=rd.get();cfg.bias=rd.get();cfg.shape=rd.get();cfg.style=rd.get();
    require(valid(cfg),"distribution");d.allocate(cfg.roles,true);
    Civil wall;wall.read(rd,size,d.rows());Axis axes(d);
    auto process=[&](Column& c){parse(rd,axes,c,cfg);axes.record(c);};
    for(auto& c:wall.channel)if(c.size())process(c);
    if(d.num&&cfg.reverse==2)row_decode(rd,d,axes,cfg);
    else for(unsigned i=0;i<d.num;i++)process(d.col[cfg.reverse?d.num-1-i:i]);
    rd.end();auto sparse=d.bytes(wall.rest);if(wall.marker)sparse=wall.restore(sparse,size);
    if(rle)return duplicate(sparse,lens,n);
    return sparse;
}
inline std::optional<Config> recognize(Key id){
    Config c;
    auto flag=[&](char x,unsigned& where){
        if(id.size()>=3&&id[0]==x&&id[1]>='0'&&id[1]<='9'&&id[2]=='_'){
            where=unsigned(id[1]-'0');id.remove_prefix(3);
        }
    };
    flag('t',c.escape);flag('k',c.style);flag('f',c.shape);flag('e',c.decay);flag('b',c.bias);flag('a',c.adapt);flag('m',c.ids);flag('d',c.reverse);flag('v',c.verify);flag('s',c.side);flag('c',c.context);flag('w',c.span);flag('l',c.learn);flag('r',c.roles);
    if(id=="mix"){}
    else if(id=="hard")c.learn=1;
    else if(id=="equal")c.learn=2;
    else if(id=="uniform")c.learn=3;
    else if(id=="winner")c.learn=4;
    else if(id=="elite"){c.learn=4;c.elite=1;}
    else if(id=="atom")c.span=0;
    else if(id=="plain")c.whole=1;
    else if(id=="force")c.force=1;
    else if(id=="loose")c.charge=110;
    else if(id=="medium")c.charge=88;
    else if(id=="near")c.charge=95;
    else if(id=="tight")c.charge=75;
    else if(id=="fast")c.trial=768;
    else if(id=="quick")c.trial=1024;
    else if(id=="half")c.trial=1536;
    else if(id=="full")c.trial=4096;
    else return {};
    if(c.escape>4||!valid(c)||c.ids>1||c.adapt>3||c.verify>2)return {};
    return c;
}
}

namespace logs {
inline Buffer calibrated(View v){
    lzma_options_lzma p;
    require(!lzma_lzma_preset(&p,3),"preset");
    p.lc=2;p.lp=0;p.pb=0;p.mode=LZMA_MODE_NORMAL;
    p.depth=16;p.nice_len=48;p.mf=LZMA_MF_BT3;
    lzma_filter f[2]={{LZMA_FILTER_LZMA2,&p},{LZMA_VLI_UNKNOWN,nullptr}};
    Buffer out(lzma_stream_buffer_bound(v.size()));size_t n=0;
    auto rc=lzma_stream_buffer_encode(f,LZMA_CHECK_CRC64,nullptr,v.data(),v.size(),out.data(),&n,out.size());
    require(rc==LZMA_OK,"XZ backend");out.resize(n);
    return out;
}
inline std::optional<Encoded> variant(Key id,View raw){
    bool alt=id.starts_with("z_");if(alt)id.remove_prefix(2);
    if(id=="matched")return Encoded{2,calibrated(raw)};
    auto c=density::recognize(id);if(!c)return {};
    auto input=density::forward(raw,*c);
    if(alt)return Encoded{density::type_z,zpack(input,9)};
    Buffer b;putnum(b,input.size());append(b,calibrated(input));
    return Encoded{density::type_x,std::move(b)};
}
inline Buffer inverse(u8 method,View coded,size_t raw){
    if(method==density::type_z)return density::back(zexpand(coded,limit),raw);
    require(method==density::type_x,"unknown density frame");
    Reader rd{coded};size_t n=rd.count(limit);
    auto original=xunpack(rd.take(rd.left()),n);
    return density::back(original,raw);
}
}
