#include "notifications.hpp"
#include <poll.h>
int main(){Notifications n;n.connect();for(;;){n.pump();pollfd p{n.fd(),POLLIN,0};poll(&p,1,n.timeout());}}
