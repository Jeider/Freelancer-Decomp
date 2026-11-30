#pragma once
#include <string>

// NebulaZone.get_nebula_definition_header and DataFolder.sync_templated_nebula
// share this reserved output directory. Classify once when loading the nebula.
inline bool PythonlancerNebulaFile(char const* File)
{
    if(!File) return false;
    std::string Path(File);
    for(char& C:Path) {
        if(C=='\\') C='/';
        else if(C>='A' && C<='Z') C=char(C-'A'+'a');
    }
    while(Path.compare(0,2,"./")==0) Path.erase(0,2);
    const std::string Prefix="solar/nebula_mod/generated/gen_";
    if(Path.compare(0,Prefix.size(),Prefix)!=0 || Path.size()<=Prefix.size()+4) return false;
    return Path.compare(Path.size()-4,4,".ini")==0 &&
        Path.find('/',Prefix.size())==std::string::npos && Path.find("..",Prefix.size())==std::string::npos;
}
