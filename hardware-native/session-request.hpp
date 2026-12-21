#pragma once
#include <fstream>
#include <string>
// A non-secret generation fence, never a substitute for kernel peer credentials.
inline std::string session_request(const std::string& request){
 std::ifstream f("/run/zuno-login/active");std::string generation;std::getline(f,generation);
 if(generation.size()!=36)generation.clear();
 return generation+'\t'+request;
}
