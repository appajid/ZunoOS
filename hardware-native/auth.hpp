#pragma once
#include <string>
#include <chrono>
class Auth {
 int socket_{-1};std::chrono::steady_clock::time_point deadline_;std::string reply_;
 bool waiting_{},locking_{};void finish(bool);void disconnect();bool send_command(const std::string&);
public:
 bool done{},success{},logged_in{},lost{};~Auth();int fd()const{return socket_;}bool busy()const{return waiting_;}int timeout()const;void start(std::string&);void pump();void lock();void logout();
};
