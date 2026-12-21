#pragma once
#include <chrono>
#include <string>
class Control {
 int socket_{-1};
 std::chrono::steady_clock::time_point deadline_{};
public:
 bool changed{};
 std::string status="Choose Settings and press Enter";
 ~Control();
 int fd() const{return socket_;}
 int timeout() const;
 void request(bool launch);
 void pump();
private:void finish(const std::string&);
};
