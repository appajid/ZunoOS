#pragma once
#include <string>
#include <chrono>
class Portal {
 int socket_{-1};
 std::chrono::steady_clock::time_point deadline_{};
public:
 std::string status="Press O to open a document";
 unsigned opened{};
 bool changed{};
 explicit Portal(bool enabled=true); ~Portal();
 int fd() const {return socket_;}
 int timeout() const;
 void request(); void pump(); void choose(bool accept);
private: void finish(const std::string& result); void save();
};
