#define _GNU_SOURCE 1
#include <security/pam_appl.h>
#include <sys/socket.h>
#include <unistd.h>
#include <poll.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <array>
static char password[129];
static int conversation(int n,const pam_message** m,pam_response** result,void*){
 if(n<1||n>4)return PAM_CONV_ERR;
 auto*r=static_cast<pam_response*>(calloc(n,sizeof(pam_response)));if(!r)return PAM_BUF_ERR;
 for(int i=0;i<n;++i){if(m[i]->msg_style==PAM_PROMPT_ECHO_OFF)r[i].resp=strdup(password);else if(m[i]->msg_style!=PAM_TEXT_INFO&&m[i]->msg_style!=PAM_ERROR_MSG){for(int j=0;j<n;++j)free(r[j].resp);free(r);return PAM_CONV_ERR;}}
 *result=r;return PAM_SUCCESS;
}
int main(){
 ucred peer{};socklen_t size=sizeof(peer);if(getsockopt(0,SOL_SOCKET,SO_PEERCRED,&peer,&size)||peer.uid!=996)return 1;
 size_t used=0;bool complete=false;
 while(used<sizeof(password)){pollfd p{0,POLLIN,0};if(poll(&p,1,3000)<=0)break;char c;ssize_t n=read(0,&c,1);if(n!=1||c==0)break;if(c=='\n'){complete=true;break;}if(used>=sizeof(password)-1)break;password[used++]=c;}
 bool ok=false;if(complete&&used){pam_handle_t*p=nullptr;pam_conv conv{conversation,nullptr};int status=pam_start("zuno-unlock","zuno",&conv,&p);if(status==PAM_SUCCESS)status=pam_authenticate(p,PAM_DISALLOW_NULL_AUTHTOK);if(status==PAM_SUCCESS)status=pam_acct_mgmt(p,0);ok=status==PAM_SUCCESS;if(p)pam_end(p,status);}
 explicit_bzero(password,sizeof password);if(!ok)sleep(2);const char*reply=ok?"OK\n":"DENIED\n";write(1,reply,strlen(reply));return 0;
}
