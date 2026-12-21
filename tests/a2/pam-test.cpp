#define PAM_SM_AUTH
#define PAM_SM_ACCOUNT
#define PAM_SM_SESSION
#include <security/pam_modules.h>
#include <unistd.h>
#include <fcntl.h>
#include <cstring>
static bool option(int n,const char** a,const char* value){for(int i=0;i<n;++i)if(!strcmp(a[i],value))return true;return false;}
static void log(const char* s){int fd=open("/run/zuno-a2/audit",O_WRONLY|O_APPEND|O_CREAT|O_NOFOLLOW|O_CLOEXEC,0600);if(fd>=0){write(fd,s,strlen(s));close(fd);}}
static void cleanup(pam_handle_t*,void*,int status){log(status==PAM_SUCCESS?"HANDLE_END_OK\n":"HANDLE_END_FAILURE\n");}
extern "C" {
int pam_sm_authenticate(pam_handle_t*,int,int,const char**){return PAM_SUCCESS;}
int pam_sm_acct_mgmt(pam_handle_t*,int,int,const char**){return PAM_SUCCESS;}
int pam_sm_setcred(pam_handle_t*,int flags,int n,const char** a){if(flags&PAM_DELETE_CRED){log("DELETE\n");return PAM_SUCCESS;}log("ESTABLISH\n");return option(n,a,"credfail")?PAM_CRED_ERR:PAM_SUCCESS;}
int pam_sm_open_session(pam_handle_t* handle,int,int n,const char** a){if(pam_set_data(handle,"a2-session-audit",nullptr,cleanup)!=PAM_SUCCESS)return PAM_SYSTEM_ERR;log("OPEN\n");return option(n,a,"openfail")?PAM_SESSION_ERR:PAM_SUCCESS;}
int pam_sm_close_session(pam_handle_t*,int,int n,const char** a){log("CLOSE\n");return option(n,a,"closefail")?PAM_SESSION_ERR:PAM_SUCCESS;}
}
