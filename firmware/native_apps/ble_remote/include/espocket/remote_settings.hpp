#pragma once
#include <algorithm>
#include <cstdint>
#include <map>
#include <sstream>
#include <string>
#include <string_view>
namespace espocket::remote {
// App data only. Pairing keys remain exclusively in the BLE Owner's bond store.
class Settings {
public:
    std::string selected;
    static bool valid_identity(std::string_view key)
    {
        if(key.size()!=19 || key[0]<'0' || key[0]>'3' || key[1]!=':') return false;
        for(size_t i=2;i<key.size();++i) {
            if((i-2)%3==2) { if(key[i]!=':') return false; }
            else if(!((key[i]>='0'&&key[i]<='9')||(key[i]>='a'&&key[i]<='f'))) return false;
        }
        return true;
    }
    uint8_t sensitivity(const std::string &identity) const
    {
        auto it=values_.find(identity); return it==values_.end()?2:it->second;
    }
    void set(const std::string &identity,uint8_t value)
    {
        if(valid_identity(identity) && (values_.contains(identity)||values_.size()<8)) values_[identity]=std::min<uint8_t>(value,4);
    }
    void forget(const std::string &identity) { values_.erase(identity); if(selected==identity) selected.clear(); }
    void load(std::string_view bytes)
    {
        selected.clear(); values_.clear(); if(bytes.size()>2048) return;
        std::istringstream in{std::string(bytes)}; std::string line;
        if(!std::getline(in,line)||line!="v1") return;
        while(std::getline(in,line)) {
            const auto split=line.find(' '); if(split==std::string::npos) continue;
            const auto key=line.substr(0,split), value=line.substr(split+1);
            if(key=="selected") { if(valid_identity(value)) selected=value; }
            else if(valid_identity(key)&&value.size()==1&&value[0]>='0'&&value[0]<='4') set(key,value[0]-'0');
        }
    }
    std::string save() const
    {
        std::string out="v1\n"; if(valid_identity(selected)) out+="selected "+selected+"\n";
        for(const auto &[key,value]:values_) out+=key+" "+char('0'+value)+"\n";
        return out;
    }
private:
    std::map<std::string,uint8_t> values_;
};
}
