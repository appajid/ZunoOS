#pragma once
#include <string>
namespace zuno_quick {
// The existing service emits fixed headings, with bounded command output.
inline bool snapshot(const std::string& text,std::string& network,std::string& audio){
 network.clear();audio.clear();if(text.size()>16381)return false;
 auto n=text.find("Network\n"),a=text.find("Audio\n"),w=text.find("Windows\n");
 if(n==std::string::npos||a==std::string::npos||w==std::string::npos||n>=a||a>=w||
 (n&&text[n-1]!='\n')||(a&&text[a-1]!='\n')||(w&&text[w-1]!='\n'))return false;
 network=text.substr(n+8,a-n-8);audio=text.substr(a+6,w-a-6);
 if(network.empty()||audio.empty()){network.clear();audio.clear();return false;}
 return true;
}
}
