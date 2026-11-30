#pragma once
#include <string>
#include <string_view>
#include <cctype>

// An owned map key can be compared with name|texture without constructing a
// temporary string. Never retain caller pointers (material addresses are reused).
struct FRp9MaterialKeyView
{
    std::string_view Name, Texture;
    bool Pair = false;
    FRp9MaterialKeyView(const std::string& s) : Name(s) {}
    FRp9MaterialKeyView(const char* s) : Name(s ? s : "") {}
    FRp9MaterialKeyView(const char* name, const char* texture)
        : Name(name ? name : ""), Texture(texture ? texture : ""), Pair(true) {}
    size_t size() const { return Name.size() + (Pair ? 1 + Texture.size() : 0); }
    unsigned char operator[](size_t i) const {
        return i < Name.size() ? Name[i] : i == Name.size() ? '|' : Texture[i-Name.size()-1];
    }
};
inline unsigned char Rp9MaterialLower(unsigned char c)
{
    return c >= 'A' && c <= 'Z' ? c + ('a'-'A') : c < 128 ? c : (unsigned char)std::tolower(c);
}
struct FRp9MaterialKeyLess
{
    using is_transparent = void;
    bool operator()(FRp9MaterialKeyView a, FRp9MaterialKeyView b) const {
        const size_t n = a.size() < b.size() ? a.size() : b.size();
        for(size_t i=0;i<n;++i) {
            const auto x=Rp9MaterialLower(a[i]), y=Rp9MaterialLower(b[i]);
            if(x!=y)return x<y;
        }
        return a.size()<b.size();
    }
};
inline bool Rp9MaterialContains(const char* text, const char* word)
{
    if(!text)return false;
    for(;*text;++text) {
        const char *a=text,*b=word;
        while(*a && *b && Rp9MaterialLower((unsigned char)*a)==(unsigned char)*b){++a;++b;}
        if(!*b)return true;
    }
    return false;
}
