#define _GNU_SOURCE 1
#include "desktop.hpp"
#include "installer-file.hpp"
#include "session-request.hpp"
#include "skin.hpp"
#include "text-render.hpp"
#include "wallpaper-layout.hpp"
#include "system-report.hpp"
#include "accessibility-sink.hpp"
#include "recent.hpp"
#include "quick.hpp"
#include <linux/input-event-codes.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <dirent.h>
#include <unistd.h>
#include <algorithm>
#include <cstdio>
#include <cstring>
#include <cerrno>
#include <ctime>
#if defined(__x86_64__)
static constexpr int legacy_windows_actions=4;
#elif defined(__aarch64__)
// The optional runtime is published before the shell starts.
static int legacy_windows_actions=access("/run/zuno-fex/ready",R_OK)==0?4:0;
#else
static constexpr int legacy_windows_actions=0;
#endif
struct NativeApp {
    const char *name, *request, *pin, *package;
    int x, width, y;
    bool supported() const { return access(pin,R_OK)==0; }
    bool installed() const { return access(package,F_OK)==0; }
};
static constexpr NativeApp native_apps[]={
    {"Mousepad","MOUSEPAD","/usr/lib/zunoos/mousepad.pin","/state/zuno-native/mousepad.squashfs",40,200,240},
    {"Net","NET","/usr/lib/zunoos/net.pin","/state/zuno-native/net.squashfs",460,145,240},
    {"Gnumeric","GNUMERIC","/usr/lib/zunoos/gnumeric.pin","/state/zuno-native/gnumeric.squashfs",40,180,443},
    {"AbiWord","ABIWORD","/usr/lib/zunoos/abiword.pin","/state/zuno-native/abiword.squashfs",460,145,443},
    {"Drawing","DRAWING","/usr/lib/zunoos/drawing.pin","/state/zuno-native/drawing.squashfs",40,180,491},
    {"Geany","GEANY","/usr/lib/zunoos/geany.pin","/state/zuno-native/geany.squashfs",460,145,491},
    {"Xarchiver","XARCHIVER","/usr/lib/zunoos/xarchiver.pin","/state/zuno-native/xarchiver.squashfs",40,180,539}
};
static int native_action_count(){
    int count=0;
    for(const auto &app:native_apps) if(app.supported()) count+=1+int(app.installed());
    return count;
}
static std::string hex(const std::string&s){const char*t="0123456789abcdef";std::string r;for(unsigned char c:s){r+=t[c>>4];r+=t[c&15];}return r;}
// ASCII case folding is locale independent; other UTF-8 bytes match exactly.
static bool matches(const std::string& name,const std::string& query){auto fold=[](unsigned char c){return c>='A'&&c<='Z'?c+('a'-'A'):int(c);};return std::search(name.begin(),name.end(),query.begin(),query.end(),[&](unsigned char a,unsigned char b){return fold(a)==fold(b);})!=name.end();}
static void erase_character(std::string& value){if(value.empty())return;size_t i=value.size()-1;while(i>0&&(static_cast<unsigned char>(value[i])&0xc0)==0x80)--i;value.erase(i);}
static bool safe(const std::string&s){return !s.empty()&&s[0]!='.'&&s.size()<=80&&s!="."&&s!=".."&&s!=".Trash"&&std::all_of(s.begin(),s.end(),[](unsigned char c){return (c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9')||c=='_'||c=='-'||c=='.'||c==' ';});}
// Keep document bytes intact; sanitize only the rendered UTF-8 view.
static std::string clean(const std::string&s){std::string r;for(size_t i=0;i<s.size();){unsigned char c=s[i];if(c<128){r+=c>=32?char(c):(c=='\n'?'\n':' ');++i;continue;}
 unsigned n=c>=0xc2&&c<=0xdf?2:c>=0xe0&&c<=0xef?3:c>=0xf0&&c<=0xf4?4:0;unsigned cp=n?c&((1u<<(7-n))-1):0;bool valid=n&&i+n<=s.size();
 for(unsigned j=1;valid&&j<n;++j){unsigned char d=s[i+j];if((d&0xc0)!=0x80)valid=false;else cp=(cp<<6)|(d&63);}
 valid=valid&&cp>= (n==2?0x80u:n==3?0x800u:0x10000u)&&cp<=0x10ffff&&!(cp>=0xd800&&cp<=0xdfff);
 if(valid){r.append(s,i,n);i+=n;}else{r+='?';++i;}}return r;}

// Fixed-name, bounded preference I/O through the personal-directory capability.
static bool read_preference(int root,const char* key){int f=openat(root,key,O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);if(f<0)return false;struct stat st{};char b[2]{};bool valid=fstat(f,&st)==0&&S_ISREG(st.st_mode)&&st.st_size==1&&read(f,b,sizeof b)==1;close(f);return valid&&b[0]=='1';}
static bool write_state(int root,const char* key,const std::string& bytes,unsigned& serial){
 if(bytes.empty()||bytes.size()>zuno_recent::max_bytes){return false;}
 if(root<0){return false;}
 struct stat st{};
 if(fstatat(root,key,&st,AT_SYMLINK_NOFOLLOW)==0){if(!S_ISREG(st.st_mode)){return false;}}
 else if(errno!=ENOENT){return false;}
 std::string temp;int f=-1;
 for(int i=0;i<16;++i){
  temp=".zuno-pref-"+std::to_string(getpid())+"-"+std::to_string(++serial);
  f=openat(root,temp.c_str(),O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);
  if(f>=0){break;}if(errno!=EEXIST){return false;}
 }
 if(f<0){return false;}
 size_t off=0;while(off<bytes.size()){ssize_t n=write(f,bytes.data()+off,bytes.size()-off);if(n<0&&errno==EINTR){continue;}if(n<=0){break;}off+=size_t(n);}
 bool ok=off==bytes.size()&&fsync(f)==0;
 if(close(f)<0){ok=false;}
 if(ok){ok=renameat(root,temp.c_str(),root,key)==0;}
 if(!ok){unlinkat(root,temp.c_str(),0);return false;}
 return fsync(root)==0;
}

static int read_wallpaper(int root){int f=openat(root,".wallpaper",O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);if(f<0)return 0;struct stat st{};char b[2]{};bool ok=fstat(f,&st)==0&&S_ISREG(st.st_mode)&&st.st_nlink==1&&st.st_uid==geteuid()&&(st.st_mode&0777)==0600&&st.st_size==1&&read(f,b,2)==1;close(f);return ok&&b[0]>='0'&&b[0]<='9'?b[0]-'0':0;}
static bool write_preference(int root,const char* key,bool value,unsigned& serial){return write_state(root,key,std::string(1,value?'1':'0'),serial);}
static std::string read_recent_state(int root){
 int f=openat(root,".recent-files",O_RDONLY|O_NONBLOCK|O_NOFOLLOW|O_CLOEXEC);if(f<0){return {};}
 struct stat st{};std::string bytes;
 if(fstat(f,&st)==0&&S_ISREG(st.st_mode)&&st.st_size>=6&&st.st_size<=off_t(zuno_recent::max_bytes)){
  bytes.resize(size_t(st.st_size));size_t off=0;
  while(off<bytes.size()){ssize_t n=read(f,bytes.data()+off,bytes.size()-off);if(n<0&&errno==EINTR){continue;}if(n<=0){break;}off+=size_t(n);}
  char extra{};if(off!=bytes.size()||read(f,&extra,1)!=0){bytes.clear();}
 }
 close(f);return bytes;
}

Desktop::Desktop(const char* root,const char* controls):controls_path_(controls){std::printf("ZUNO_M108 PAGE_SIZE bytes=%ld\n",sysconf(_SC_PAGESIZE));dir_=open(root,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);if(dir_<0)status="Personal storage unavailable";else{list();wallpaper_id_=read_wallpaper(dir_);theme=read_preference(dir_,".appearance");light=read_preference(dir_,".color-scheme");zuno_recent::decode(read_recent_state(dir_),recent_);}std::printf("ZUNO_M103 LOADED light=%d wallpaper=%d\n",light,theme);std::fflush(stdout);input_.request();}
Desktop::~Desktop(){if(undo_parent_>=0)close(undo_parent_);if(socket_>=0)close(socket_);if(dir_>=0)close(dir_);for(int fd:parents_)close(fd);}
int Desktop::timeout()const{int a=socket_<0?-1:std::max(0,int(std::chrono::duration_cast<std::chrono::milliseconds>(deadline_-std::chrono::steady_clock::now()).count())),b=input_.timeout();int t=a<0?b:b<0?a:std::min(a,b);if((install_pending_||removal_pending_||update_waiting()) && socket_<0){int delay=std::max(0,int(std::chrono::duration_cast<std::chrono::milliseconds>(next_install_check_-std::chrono::steady_clock::now()).count()));return t<0?delay:std::min(t,delay);}return t;}
void Desktop::request(const std::string&s){if(socket_>=0){status="An operation is still running";return;}update_request_=s.substr(0,s.find('\t'));removal_query_=s.starts_with("REMOVESTATE\t");removal_submit_=!removal_query_&&(s.ends_with("\tremove-keep")||s.ends_with("\tremove-delete"));installer_query_=s=="NPPSTATE"||s=="ZIPSTATE"||s=="APKSTATE";installer_submit_=s=="NPP\tguided"||s=="WINDOWS\tguided"||s=="APK\tinstall";quick_valid=false;quick_network.clear();quick_audio.clear();status_request_=s=="STATUS";system_request_=s=="SYSTEM";if(system_request_){system_valid_=false;system_={};}if(controls_path_.size()>=sizeof(sockaddr_un{}.sun_path)){status="Desktop controls path invalid";return;}socket_=socket(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC|SOCK_NONBLOCK,0);sockaddr_un a{};a.sun_family=AF_UNIX;std::strcpy(a.sun_path,controls_path_.c_str());
 if(socket_<0||connect(socket_,reinterpret_cast<sockaddr*>(&a),sizeof a)<0){if(socket_>=0)close(socket_);socket_=-1;status="Desktop controls unavailable";return;}
 std::string wire=session_request(s)+"\n";if(send(socket_,wire.data(),wire.size(),MSG_NOSIGNAL)!=ssize_t(wire.size())){close(socket_);socket_=-1;status="Request could not be sent";return;}
 response_.clear();deadline_=std::chrono::steady_clock::now()+std::chrono::seconds(70);status="Working...";changed=true;
 // Never log request bodies: Wi-Fi requests contain credentials.
 std::printf("ZUNO_DESKTOP CONTROL_REQUEST page=%d\n",page);std::fflush(stdout);
}
void Desktop::pump(){input_.pump();if(input_.changed){input_.changed=false;changed=true;}if(socket_<0){
 if(removal_pending_ && std::chrono::steady_clock::now()>=next_install_check_){
    next_install_check_=std::chrono::steady_clock::now()+std::chrono::seconds(1);
    request("REMOVESTATE\t"+removal_task());
    if(socket_<0)removal_pending_=false;
    return;
 }
 // Only while the user is looking at the update page. No background polling.
 if(update_waiting()&&!install_pending_&&!removal_pending_&&std::chrono::steady_clock::now()>=next_install_check_){
    next_install_check_=std::chrono::steady_clock::now()+std::chrono::seconds(3);
    request("UPDATECHECK\t"+selected_bundle_);
    if(socket_>=0)status="Update in progress";
    else update_poll_=false;
    return;
 }
 if(install_pending_&&std::chrono::steady_clock::now()>=next_install_check_){next_install_check_=std::chrono::steady_clock::now()+std::chrono::seconds(1);request(npp_selected_?"NPPSTATE":apk_selected_?"APKSTATE":"ZIPSTATE");if(socket_<0)install_pending_=false;}return;}char b[2048];bool expired=std::chrono::steady_clock::now()>=deadline_;auto n=expired?-1:recv(socket_,b,sizeof b,MSG_DONTWAIT);if(n>0){response_.append(b,n);if(response_.size()>16384){status="Oversized response rejected";if(system_request_){system_valid_=false;system_={};}close(socket_);socket_=-1;changed=true;}return;}
 if(n==0||expired||(n<0&&errno!=EAGAIN&&errno!=EWOULDBLOCK)){bool ok=!expired&&n==0&&response_.starts_with("OK\n");status=expired?"Operation timed out":(ok?"Operation completed":"Operation unavailable");if(!system_request_&&!response_.empty()&&!expired){auto newline=response_.find('\n');if(newline!=std::string::npos){info=clean(response_.substr(newline+1));if(!ok)status=info.substr(0,120);}}
 if(system_request_){system_valid_=false;system_={};if(ok){auto body=response_.substr(3);if(!body.empty()&&body.back()=='\n')body.pop_back();system_valid_=zuno_system::decode(body,system_);}status=system_valid_?"System details refreshed":"System details unavailable";std::printf("ZUNO_M148 SYSTEM_SNAPSHOT valid=%d arch=%s kernel=%s version=%s slot=%s update=%s source=%s total=%llu available=%llu\n",system_valid_,system_.arch.c_str(),system_.kernel.c_str(),system_.version.c_str(),system_.slot.c_str(),system_.update.c_str(),system_.source.c_str(),system_.total,system_.available);std::fflush(stdout);}
 update_reply(ok);
 if(update_request_=="WINRUNTIME")runtime_reply(ok);
 if(removal_submit_||removal_query_){
    removal_pending_=ok&&(removal_submit_||response_.starts_with("OK\nRemoving"));
    if(removal_pending_){
        status="Removing application…";
        next_install_check_=std::chrono::steady_clock::now()+std::chrono::seconds(1);
    }else if(ok&&response_.starts_with("OK\nRemoved")){
        (removing_==Removal::Editor?npp_installed_:removing_==Removal::Android?apk_installed_:zip_installed_)=false;
        page=4; focus_page_=-1; focus_visible_=false;
        status=delete_app_data_?"Application and saved data removed":"Application removed. Saved data kept.";
        std::puts("ZUNO_GUIDED REMOVED");std::fflush(stdout);
    }
 }
 if(installer_submit_){install_pending_=ok;if(ok){status=npp_selected_?"Installing Notepad++…":apk_selected_?"Installing Notepad…":"Installing 7-Zip…";next_install_check_=std::chrono::steady_clock::now()+std::chrono::seconds(1);}}
 if(installer_query_){
    install_pending_=ok&&response_.starts_with("OK\nInstalling");
    bool& installed=npp_selected_?npp_installed_:apk_selected_?apk_installed_:zip_installed_;
    installed=ok&&response_.starts_with("OK\nInstalled");
    if(install_pending_)status=npp_selected_?"Installing Notepad++…":apk_selected_?"Installing Notepad…":"Installing 7-Zip…";
    else if(installed){status=npp_selected_?"Notepad++ installed":apk_selected_?"Notepad installed":"7-Zip installed";{std::puts("ZUNO_GUIDED INSTALLED");std::fflush(stdout);}}
    else if(ok)status="Installation did not finish. You can retry.";
    if(!install_pending_)unlink(npp_selected_?zuno_installer::npp.staged:apk_selected_?zuno_installer::apk.staged:zuno_installer::exe.staged);
 }
 if(ok&&status_request_)npp_installed_=response_.find("\nFEX editor installed\n")!=std::string::npos;
 if(ok&&status_request_)apk_installed_=response_.find("\nAndroid Notepad installed\n")!=std::string::npos;
 if(ok&&status_request_)zip_installed_=response_.starts_with("OK\n7-Zip installed\n");
 if(ok&&status_request_){quick_valid=zuno_quick::snapshot(info,quick_network,quick_audio);if(!quick_valid)status="Status response incomplete";}
 close(socket_);socket_=-1;changed=true;std::printf("ZUNO_DESKTOP CONTROL_REPLY ok=%d\n",ok);std::printf("ZUNO_M105 SNAPSHOT valid=%d status_request=%d\n",quick_valid,status_request_);std::fflush(stdout);}}
void Desktop::list(bool reset){std::string previous=selection>=0&&selection<int(names_.size())?names_[selection]:"";int old_selection=selection;names_.clear();dirs_.clear();if(reset){selection=0;first_=0;}if(dir_<0)return;int copy=openat(dir_,".",O_RDONLY|O_DIRECTORY|O_CLOEXEC);DIR*d=fdopendir(copy);if(!d){if(copy>=0)close(copy);return;}std::vector<std::pair<std::string,bool>> rows;unsigned scanned=0;
 while(auto*e=readdir(d)){if(++scanned>4096){status="Directory scan capped at 4096 entries";break;}std::string n=e->d_name;if(n.empty()||n[0]=='.'||!matches(n,query))continue;struct stat st{};if(fstatat(dir_,n.c_str(),&st,AT_SYMLINK_NOFOLLOW)<0||(!S_ISDIR(st.st_mode)&&!S_ISREG(st.st_mode)))continue;rows.push_back({n,S_ISDIR(st.st_mode)});if(rows.size()==512){status="Listing capped at 512 entries";break;}}closedir(d);std::sort(rows.begin(),rows.end(),[](const auto&a,const auto&b){return a.second!=b.second?a.second>b.second:a.first<b.first;});for(auto&r:rows){names_.push_back(r.first);dirs_.push_back(r.second);}if(!reset){auto it=std::find(names_.begin(),names_.end(),previous);selection=it!=names_.end()?int(it-names_.begin()):std::clamp(old_selection,0,std::max(0,int(names_.size())-1));}first_=std::clamp(first_,0,std::max(0,int(names_.size())-rows_));changed=true;
}
std::string Desktop::relative_name(const std::string& file)const{std::string result;for(const auto& p:path_){result+=p+"/";}return result+file;}
static bool read_file_preview(int directory,const std::string& file,std::string& result){
 int f=openat(directory,file.c_str(),O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);struct stat st{};
 if(f<0||fstat(f,&st)<0||!S_ISREG(st.st_mode)){if(f>=0){close(f);}return false;}
 char bytes[8192];ssize_t n;do{n=read(f,bytes,sizeof bytes);}while(n<0&&errno==EINTR);close(f);if(n<0){return false;}result.assign(bytes,size_t(n));return true;
}
// Recovery uses existing flat Trash entries, not a new persistent metadata index.
static std::string recovery_basename(const std::string& entry){
 size_t start=0;
 for(int i=0;i<3;++i){auto end=entry.find('-',start);if(end==std::string::npos||end==start||!std::all_of(entry.begin()+start,entry.begin()+end,[](unsigned char c){return c>='0'&&c<='9';}))return "Recovered item";start=end+1;}
 auto name=entry.substr(start);return safe(name)?name:"Recovered item";
}
void Desktop::select_trash(int index){
 trash_selection_=std::clamp(index,0,std::max(0,int(trash_entries_.size())-1));
 if(trash_entries_.empty()){trash_selection_=-1;trash_name_.clear();}else trash_name_=recovery_basename(trash_entries_[trash_selection_]);
 trash_preview_.clear();
 if(trash_selection_>=0){if(trash_selection_<trash_first_)trash_first_=trash_selection_;if(trash_selection_>=trash_first_+12)trash_first_=trash_selection_-11;}
 changed=true;
}
void Desktop::list_trash(){
 std::string previous=trash_selection_>=0&&trash_selection_<int(trash_entries_.size())?trash_entries_[trash_selection_]:"";
 auto proposed=trash_name_;trash_entries_.clear();trash_dirs_.clear();trash_preview_.clear();trash_first_=0;
 int fd=openat(root_fd(),".Trash",O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);
 if(fd<0){trash_selection_=-1;trash_name_.clear();status=errno==ENOENT?"Trash is empty":"Trash storage unavailable";changed=true;return;}
 DIR* dir=fdopendir(fd);if(!dir){close(fd);trash_selection_=-1;trash_name_.clear();status="Trash storage unavailable";changed=true;return;}
 std::vector<std::pair<std::string,bool>> entries;unsigned scanned=0;bool capped=false;
 while(auto*e=readdir(dir)){
  if(++scanned>4096){capped=true;break;}std::string n=e->d_name;if(n.empty()||n[0]=='.')continue;
  struct stat st{};if(fstatat(fd,n.c_str(),&st,AT_SYMLINK_NOFOLLOW)<0||(!S_ISREG(st.st_mode)&&!S_ISDIR(st.st_mode)))continue;
  entries.push_back({n,S_ISDIR(st.st_mode)});if(entries.size()==128){capped=true;break;}
 }
 closedir(dir);std::sort(entries.begin(),entries.end());for(const auto&e:entries){trash_entries_.push_back(e.first);trash_dirs_.push_back(e.second);}
 auto it=std::find(trash_entries_.begin(),trash_entries_.end(),previous);int selected=it==trash_entries_.end()?0:int(it-trash_entries_.begin());select_trash(selected);
 if(!previous.empty()&&it!=trash_entries_.end())trash_name_=proposed;
 status=capped?"Trash listing capped (128 items / 4096 scanned)":trash_entries_.empty()?"Trash is empty":"Restore keeps files in Personal; existing names are never replaced";
 std::printf("ZUNO_M108 TRASH_LIST count=%zu capped=%d\n",trash_entries_.size(),capped);std::fflush(stdout);changed=true;
}
void Desktop::show_trash(){page=11;field=-1;pending_power.clear();trash_focus_=0;trash_keyboard_=false;list_trash();std::printf("ZUNO_M108 TRASH_OPEN count=%zu\n",trash_entries_.size());std::fflush(stdout);}
void Desktop::preview_trash(){
 trash_preview_.clear();bool ok=false;
 if(trash_selection_>=0&&trash_selection_<int(trash_entries_.size())){
  int fd=openat(root_fd(),".Trash",O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);
  if(fd>=0){std::string bytes;struct stat st{};const auto&n=trash_entries_[trash_selection_];
   if(fstatat(fd,n.c_str(),&st,AT_SYMLINK_NOFOLLOW)==0&&S_ISDIR(st.st_mode)){trash_preview_="Folder. Restore moves it and its contents to Personal.";ok=true;}
   else if(read_file_preview(fd,n,bytes)){trash_preview_=clean(bytes);ok=true;}
   close(fd);
  }
 }
 status=ok?"Read-only Trash preview (first 8 KiB)":"Trash item unavailable";changed=true;
 std::printf("ZUNO_M108 TRASH_PREVIEW ok=%d\n",ok);std::fflush(stdout);
}
void Desktop::recover_trash(){
 bool moved=false,durable=false;std::string entry;
 if(trash_selection_>=0&&trash_selection_<int(trash_entries_.size())&&safe(trash_name_)){
  entry=trash_entries_[trash_selection_];int fd=openat(root_fd(),".Trash",O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);struct stat st{};
  if(fd>=0){if(fstatat(fd,entry.c_str(),&st,AT_SYMLINK_NOFOLLOW)==0&&(S_ISREG(st.st_mode)||S_ISDIR(st.st_mode))){moved=renameat2(fd,entry.c_str(),root_fd(),trash_name_.c_str(),RENAME_NOREPLACE)==0;if(moved){bool a=fsync(fd)==0;bool b=fsync(root_fd())==0;durable=a&&b;}}close(fd);}
 }
 if(moved){if(entry==undo_entry_){if(undo_parent_>=0)close(undo_parent_);undo_parent_=-1;undo_entry_.clear();undo_name_.clear();}list_trash();trash_selection_=-1;trash_name_.clear();trash_preview_.clear();trash_focus_=0;status=durable?"Restored to Personal":"Restored; storage sync incomplete";}
 else status="Restore rejected: select an item and a valid unused name";
 changed=true;std::printf("ZUNO_M108 TRASH_RESTORE moved=%d durable=%d count=%zu\n",moved,durable,trash_entries_.size());std::fflush(stdout);
}
bool Desktop::trash_key(unsigned k,const std::string& text,bool ctrl,bool shift){
 if(page!=11)return false;
 if(k==KEY_F5||k==KEY_F6||k==KEY_F7||k==KEY_F8||k==KEY_F9||(ctrl&&(k==KEY_1||k==KEY_2)))return false;
 if(k==KEY_ESC){if(trash_focus_==1)trash_focus_=0;else activate(0);return true;}
 if(k==KEY_TAB){trash_focus_=(trash_focus_+(shift?3:1))%4;trash_keyboard_=true;}
 else if(trash_focus_==1){if(ctrl)return true;if(k==KEY_BACKSPACE)erase_character(trash_name_);else if(k==KEY_ENTER)trash_focus_=2;else if(!text.empty()&&clean(text)==text&&std::none_of(text.begin(),text.end(),[](unsigned char c){return c<32||c==127;})&&trash_name_.size()+text.size()<=80)trash_name_+=text;trash_keyboard_=true;}
 else if(!ctrl&&trash_focus_==0&&(k==KEY_UP||k==KEY_DOWN||k==KEY_PAGEUP||k==KEY_PAGEDOWN||k==KEY_HOME||k==KEY_END)){
  int next=k==KEY_HOME?0:k==KEY_END?int(trash_entries_.size())-1:trash_selection_+(k==KEY_UP?-1:k==KEY_DOWN?1:k==KEY_PAGEUP?-12:12);select_trash(next);trash_keyboard_=true;
 }
 else if(!ctrl&&(k==KEY_ENTER||k==KEY_SPACE)){if(trash_focus_==0)preview_trash();else if(trash_focus_==2)recover_trash();else if(trash_focus_==3)list_trash();trash_keyboard_=true;}
 changed=true;std::printf("ZUNO_M108 TRASH_FOCUS item=%d selected=%d\n",trash_focus_,trash_selection_);std::fflush(stdout);return true;
}
bool Desktop::preview_file(int directory,const std::string& file){
 std::string bytes;if(!read_file_preview(directory,file,bytes)){return false;}
 name=file;editor=bytes;preview=clean(editor);status="Text preview (first 8 KiB)";changed=true;return true;
}
bool Desktop::commit_recent(const std::vector<std::string>& paths){std::string bytes;if(!zuno_recent::encode(paths,bytes)||!write_state(root_fd(),".recent-files",bytes,preference_serial_)){return false;}recent_=paths;recent_selection_=std::clamp(recent_selection_,0,std::max(0,int(recent_.size())-1));changed=true;return true;}
bool Desktop::remember(const std::string& path){
 if(!zuno_recent::valid_path(path)){return false;}auto next=recent_;next.erase(std::remove(next.begin(),next.end(),path),next.end());next.insert(next.begin(),path);if(next.size()>zuno_recent::limit){next.resize(zuno_recent::limit);}return commit_recent(next);
}
bool Desktop::update_recent(const std::string& old_path,const std::string& new_path){
 std::vector<std::string> next;for(auto p:recent_){if(p==old_path||p.starts_with(old_path+"/")){if(new_path.empty()){continue;}p=new_path+p.substr(old_path.size());}if(zuno_recent::valid_path(p)&&std::find(next.begin(),next.end(),p)==next.end()){next.push_back(p);}}
 return next==recent_||commit_recent(next);
}
void Desktop::show_recent(){recent_preview_.clear();recent_opened_path_.clear();status="Select a recent file to preview";page=8;field=-1;pending_power.clear();changed=true;recent_selection_=std::clamp(recent_selection_,0,std::max(0,int(recent_.size())-1));std::printf("ZUNO_M104 RECENT_VIEW count=%zu\n",recent_.size());std::fflush(stdout);}
void Desktop::clear_recent(){bool ok=commit_recent({});if(ok){recent_preview_.clear();recent_opened_path_.clear();}status=ok?"Recent list cleared (files kept)":"Recent list could not be cleared";changed=true;std::printf("ZUNO_M104 RECENT_CLEAR ok=%d count=%zu\n",ok,recent_.size());std::fflush(stdout);}
void Desktop::open_recent(){
 if(recent_selection_<0||recent_selection_>=int(recent_.size())){status="No recent file selected";return;}
 recent_preview_.clear();recent_opened_path_.clear();const std::string path=recent_[recent_selection_];std::vector<std::string> parts;size_t at=0;
 while(at<path.size()){auto end=path.find('/',at);if(end==std::string::npos){end=path.size();}parts.push_back(path.substr(at,end-at));at=end+1;}
 std::vector<int> opened;int start=fcntl(root_fd(),F_DUPFD_CLOEXEC,3);bool ok=start>=0&&zuno_recent::valid_path(path);if(start>=0){opened.push_back(start);}
 for(size_t i=0;ok&&i+1<parts.size();++i){int f=openat(opened.back(),parts[i].c_str(),O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);if(f<0){ok=false;}else{opened.push_back(f);}}
 std::string bytes;if(ok){ok=read_file_preview(opened.back(),parts.back(),bytes);}
 if(!ok){for(int f:opened){close(f);}auto next=recent_;next.erase(next.begin()+recent_selection_);bool saved=commit_recent(next);status=saved?"Recent file unavailable; entry removed":"Recent file unavailable; history not saved";std::printf("ZUNO_M104 RECENT_OPEN ok=0 count=%zu\n",recent_.size());std::fflush(stdout);changed=true;return;}
 for(int f:opened){close(f);}recent_preview_=clean(bytes);recent_opened_path_=path;status="Read-only recent preview (first 8 KiB)";if(!remember(path)){status+="; history not saved";}else{recent_selection_=0;}std::printf("ZUNO_M104 RECENT_OPEN ok=1 count=%zu depth=%zu\n",recent_.size(),parts.size()-1);std::fflush(stdout);changed=true;
}
void Desktop::open_file(){
 if(dir_<0||selection<0||selection>=int(names_.size())){return;}const auto n=names_[selection];
 if(dirs_[selection]){if(parents_.size()>=32){status="Folder depth limit (32)";return;}int f=openat(dir_,n.c_str(),O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);if(f>=0){parents_.push_back(dir_);path_.push_back(n);dir_=f;query.clear();field=-1;preview.clear();list(true);}return;}
 if(zuno_installer::executable(n)||zuno_installer::android(n)){
    if(install_pending_){status="An installation is in progress";return;}
    apk_selected_=zuno_installer::android(n);
    npp_selected_=false;
    std::vector<char> bytes;
    bool approved=(apk_selected_||legacy_windows_actions) &&
        zuno_installer::read_verified(dir_,n,bytes,apk_selected_?zuno_installer::apk:zuno_installer::exe);
#if defined(__aarch64__)
    if(!approved&&!apk_selected_&&legacy_windows_actions){
        npp_selected_=approved=zuno_installer::read_verified(dir_,n,bytes,zuno_installer::npp);
    }
#endif
    if(!approved){status=apk_selected_?"This Android installer is unsupported":"This Windows installer is unsupported";{std::puts("ZUNO_GUIDED UNSUPPORTED");std::fflush(stdout);}return;}
    installer_name_=n;cancel_focus_=false;page=16;field=-1;status="Ready";changed=true;{std::puts("ZUNO_GUIDED REVIEW");std::fflush(stdout);}return;
 }
 if(!preview_file(dir_,n)){status="Cannot open this file";return;}if(!remember(relative_name(n))){status+="; recent list not saved";}std::printf("ZUNO_M110 DOCUMENT_OPEN bytes=%zu\n",editor.size());std::fflush(stdout);
}
void Desktop::confirm_installer(){
 if(install_pending_||socket_>=0)return;
 std::vector<char> bytes;
 const auto& package=npp_selected_?zuno_installer::npp:apk_selected_?zuno_installer::apk:zuno_installer::exe;
 if(!zuno_installer::read_verified(dir_,installer_name_,bytes,package)){status="Installer changed. Reopen the file.";return;}
 if(!zuno_installer::stage(bytes,package)){status="Could not prepare installer";return;}
 request(npp_selected_?"NPP\tguided":apk_selected_?"APK\tinstall":"WINDOWS\tguided");
 if(socket_>=0){install_pending_=true;status=npp_selected_?"Installing Notepad++…":apk_selected_?"Installing Notepad…":"Installing 7-Zip…";{std::puts("ZUNO_GUIDED CONFIRMED");std::fflush(stdout);}}
}
void Desktop::file_action(int action){if(dir_<0)return;std::string old_path=selection>=0&&selection<int(names_.size())?relative_name(names_[selection]):"";int r=-1;if(action==0){open_file();return;}if(action==1){if(parents_.empty()){status="Already in personal storage";return;}close(dir_);dir_=parents_.back();parents_.pop_back();path_.pop_back();query.clear();field=-1;list(true);return;}
 if(action==2&&safe(name))r=mkdirat(dir_,name.c_str(),0700);
 if(action==3&&safe(name)&&selection>=0&&selection<int(names_.size()))r=renameat2(dir_,names_[selection].c_str(),dir_,name.c_str(),RENAME_NOREPLACE);
 if(action==4&&selection>=0&&selection<int(names_.size())){int root=parents_.empty()?dir_:parents_.front();mkdirat(root,".Trash",0700);int trash=openat(root,".Trash",O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);if(trash>=0){
 std::string n=std::to_string(time(nullptr))+"-"+std::to_string(getpid())+"-"+std::to_string(++trash_serial_)+"-"+names_[selection];int parent=fcntl(dir_,F_DUPFD_CLOEXEC,3);
 if(parent>=0){r=renameat2(dir_,names_[selection].c_str(),trash,n.c_str(),RENAME_NOREPLACE);if(r==0){if(undo_parent_>=0)close(undo_parent_);undo_parent_=parent;undo_name_=names_[selection];undo_entry_=n;fsync(trash);}else close(parent);}close(trash);}}

 int save_error = 0;
 if (action == 5 && safe(name)) {
     int fd = openat(dir_, name.c_str(), O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0600);
     if (fd < 0) {
         save_error = errno;
     } else {
         size_t offset = 0;
         while (offset < editor.size()) {
             ssize_t written = write(fd, editor.data() + offset, editor.size() - offset);
             if (written < 0 && errno == EINTR) continue;
             if (written <= 0) {
                 save_error = written < 0 ? errno : EIO;
                 break;
             }
             offset += static_cast<size_t>(written);
         }
         if (!save_error && fsync(fd) < 0) save_error = errno;
         if (close(fd) < 0 && !save_error) save_error = errno;
         if (save_error) unlinkat(dir_, name.c_str(), 0);
         else r = 0;
     }
 }
 bool directory_sync_failed = r == 0 && fsync(dir_) < 0;
 if (directory_sync_failed) r = -1;
 bool history_ok=true;if(r==0&&action==3){history_ok=update_recent(old_path,relative_name(name));}if(r==0&&action==4){history_ok=update_recent(old_path,"");}
 if(r==0&&(action==2||action==3||action==5))query.clear();
 status=r==0?"File operation completed":"Operation rejected (name invalid or destination exists)";
 if (action == 5 && directory_sync_failed) status = "File created. Could not confirm it was saved to disk.";
 else if (save_error == ENOSPC || save_error == EDQUOT) status = "Storage is full. Free some space and save again.";
 else if (save_error && save_error != EEXIST) status = "Could not save the file.";
 if(!history_ok){status+="; recent list not saved";}notify();list();if(r==0&&(action==3||action==5))focus_file(name);std::printf("ZUNO_DESKTOP FILE_ACTION kind=%d ok=%d\n",action,r==0);std::fflush(stdout);
}
void Desktop::focus_file(const std::string& target){auto it=std::find(names_.begin(),names_.end(),target);if(it!=names_.end()){selection=int(it-names_.begin());reveal();}}
void Desktop::notify(){if(notices_.size()==8)notices_.erase(notices_.begin());notices_.push_back(status.substr(0,120));changed=true;}
void Desktop::reveal(){selection=std::clamp(selection,0,std::max(0,int(names_.size())-1));if(selection<first_)first_=selection;if(selection>=first_+rows_)first_=selection-rows_+1;std::printf("ZUNO_M10 FILE_SELECTION index=%d first=%d rows=%d\n",selection,first_,rows_);std::fflush(stdout);}
void Desktop::restore_trash(){int r=-1;int root=parents_.empty()?dir_:parents_.front();int trash=openat(root,".Trash",O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
 if(trash>=0&&undo_parent_>=0){r=renameat2(trash,undo_entry_.c_str(),undo_parent_,undo_name_.c_str(),RENAME_NOREPLACE);if(r==0){fsync(trash);fsync(undo_parent_);close(undo_parent_);undo_parent_=-1;}}if(trash>=0)close(trash);
 if(r==0)query.clear();
 status=r==0?"Last Trash restored":"Restore unavailable or original name exists";notify();list();if(r==0)focus_file(undo_name_);std::printf("ZUNO_M10 TRASH_RESTORE ok=%d\n",r==0);std::fflush(stdout);}
void Desktop::search_refresh(){auto started=std::chrono::steady_clock::now();status="Ready";list();reveal();name=names_.empty()?"":names_[selection];auto us=std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now()-started).count();std::printf("ZUNO_M102 SEARCH bytes=%zu matches=%zu scan_us=%lld\n",query.size(),names_.size(),static_cast<long long>(us));std::fflush(stdout);}
void Desktop::search_key(unsigned k,const std::string&t,bool ctrl){
 if(k==KEY_ESC){query.clear();field=-1;search_refresh();return;}
 if(k==KEY_ENTER||k==KEY_TAB){field=-1;return;}
 if(ctrl||k==KEY_DELETE)return; // Search typing must never save, rename or Trash a document.
 if(k==KEY_BACKSPACE){erase_character(query);search_refresh();return;}
 if(!t.empty()&&static_cast<unsigned char>(t[0])>=32&&t[0]!=127&&query.size()+t.size()<=64){query+=t;search_refresh();}
}
void Desktop::set_light(bool value){bool ok=write_preference(root_fd(),".color-scheme",value,preference_serial_);if(ok)light=value;status=ok?"Desktop appearance saved":"Appearance could not be saved";notify();std::printf("ZUNO_M103 PREFERENCE kind=color light=%d wallpaper=%d ok=%d\n",light,theme,ok);std::fflush(stdout);}
void Desktop::set_wallpaper(bool value){bool ok=write_preference(root_fd(),".appearance",value,preference_serial_);if(ok)theme=value;status=ok?"Wallpaper changed":"Wallpaper could not be saved";notify();std::printf("ZUNO_M103 PREFERENCE kind=wallpaper light=%d wallpaper=%d ok=%d\n",light,theme,ok);std::fflush(stdout);}
void Desktop::show_languages(){language_menu_=!language_menu_;menu_open_=false;language_focus_=input_.selected;input_.request();changed=true;std::printf("ZUNO_INPUT_MENU open=%d page=%d field=%d\n",language_menu_,page,field);std::fflush(stdout);}
void Desktop::show_wallpapers(){page=13;field=-1;pending_power.clear();wallpaper_focus_=wallpaper_id_;changed=true;}
void Desktop::select_wallpaper(int id){if(id<0||id>=zuno_wallpapers::count)return;if(!zuno_wallpapers::selected(id)){status="Wallpaper unavailable; previous choice retained";return;}bool ok=write_state(root_fd(),".wallpaper",std::string(1,char('0'+id)),preference_serial_);if(ok)wallpaper_id_=id;status=ok?"Wallpaper saved":"Wallpaper could not be saved";changed=true;std::printf("ZUNO_M151_WALLPAPER_SAVE id=%d ok=%d\n",id,ok);std::fflush(stdout);}
void Desktop::wallpaper(){show_wallpapers();}
void Desktop::show_appearance(){focus_page_=-1;focus_visible_=false;page=7;field=-1;pending_power.clear();changed=true;std::printf("ZUNO_M103 APPEARANCE_OPEN light=%d wallpaper=%d\n",light,theme);std::fflush(stdout);}
void Desktop::refresh_system(){request("SYSTEM");changed=true;}
void Desktop::save_system_report(){
 if(socket_>=0||!system_valid_){status="Refresh valid System details before saving";changed=true;return;}
 std::string saved;auto result=zuno_report::save(root_fd(),system_,saved);
 status=result==zuno_report::Result::saved?"Saved in Personal: "+saved:result==zuno_report::Result::full?"Report names 001-128 are in use; no file changed":"System report could not be saved; no existing file changed";
 changed=true;std::printf("ZUNO_M1410 REPORT_SAVED ok=%d file=%s bytes=%zu\n",result==zuno_report::Result::saved,saved.c_str(),result==zuno_report::Result::saved?zuno_report::format(system_).size():size_t(0));std::fflush(stdout);
}
void Desktop::leave_system(){page=system_return_;field=system_field_;focus_page_=-1;focus_visible_=false;changed=true;std::printf("ZUNO_M148 SYSTEM_RETURN page=%d\n",page);std::fflush(stdout);}
void Desktop::show_updates(){
 if(socket_>=0){status="Wait for the current request";return;}
 page=18;field=-1;changed=true;
 if(update_view_==UpdateView::progress){update_poll_=true;request("UPDATECHECK\t"+selected_bundle_);return;}
 update_view_=UpdateView::choose;update_index_=0;update_files_.clear();request("UPDATEFILES");
}
void Desktop::update_action(){
 if(socket_>=0)return;
 switch(update_view_){
 case UpdateView::choose:
    if(update_files_.empty()){show_updates();return;}
    selected_bundle_=update_files_.at(update_index_);update_view_=UpdateView::confirm;status="Review the selected file";break;
 case UpdateView::confirm:request("UPDATE\t"+selected_bundle_+"\tCONFIRM");break;
 case UpdateView::progress:update_poll_=true;request("UPDATECHECK\t"+selected_bundle_);break;
 case UpdateView::ready:activate(6);break;
 }
 changed=true;
}
void Desktop::update_reply(bool ok){
 if(update_request_=="UPDATEFILES" && ok){
    update_files_.clear();size_t start=3;
    while(start<response_.size()){
       auto end=response_.find('\n',start);if(end==std::string::npos)break;
       if(end>start)update_files_.push_back(response_.substr(start,end-start));
       start=end+1;
    }
    update_index_=0;status=update_files_.empty()?"No update bundles in this folder":"Choose an update bundle";
    std::printf("ZUNO_UPDATE_UI FILES count=%zu\n",update_files_.size());
 }else if(update_request_=="UPDATE" && ok){
    update_view_=UpdateView::progress;update_poll_=true;status="Update submitted. Keep ZunoOS running.";
    next_install_check_=std::chrono::steady_clock::now()+std::chrono::seconds(3);
    std::puts("ZUNO_UPDATE_UI SUBMITTED");
 }else if(update_request_=="UPDATECHECK"){
    if(ok && response_.starts_with("OK\nReady\n")){
       update_view_=UpdateView::ready;status="Update verified. Restart when ready.";
       std::puts("ZUNO_UPDATE_UI READY");
    }else if(ok){status="Update in progress";std::puts("ZUNO_UPDATE_UI WORKING");}
    else if(response_.find("Update refused or failed")!=std::string::npos){
       update_view_=UpdateView::choose;std::puts("ZUNO_UPDATE_UI REFUSED");
    }else update_poll_=false; // Unclear answer: stop asking and leave the button.
 }
 std::fflush(stdout);
}
void Desktop::show_runtime(){
    if(page==19||install_pending_||removal_pending_||socket_>=0)return;
    close_menu();
    pending_power.clear();
    page=19;field=-1;focus_page_=-1;focus_visible_=false;
    runtime_confirm_=runtime_primary_=false;
    runtime_state_.clear();
    changed=true;
    request("WINRUNTIME\tstatus");
}
void Desktop::runtime_reply(bool ok){
    runtime_confirm_=runtime_primary_=false;
    if(ok){
        runtime_state_=response_.substr(3,response_.find('\n',3)-3);
        status="Ready";
#if defined(__aarch64__)
        if(runtime_state_=="removed"){legacy_windows_actions=0;zip_installed_=false;npp_installed_=false;}
#endif
    }else{
        runtime_state_.clear();
    }
    std::printf("ZUNO_F7_PANEL %s\n",ok?runtime_state_.c_str():"unavailable");
    std::fflush(stdout);
}
void Desktop::runtime_action(bool primary){
    if(socket_>=0)return;
    bool done=runtime_state_=="staged"||runtime_state_=="removed";
    if(!primary){
        if(runtime_confirm_){runtime_confirm_=false;runtime_primary_=false;std::puts("ZUNO_F7_CANCEL");}
        else activate(0);
    }else if(done)activate(6);
    else if(runtime_state_.empty())request("WINRUNTIME\tstatus");
    else if(!runtime_confirm_){
        runtime_confirm_=true;runtime_primary_=false;
        std::puts("ZUNO_F7_REVIEW");
    }else{
        runtime_confirm_=false;
        request(runtime_state_=="active"?"WINRUNTIME\tremove\tCONFIRM":"WINRUNTIME\tinstall\tCONFIRM");
    }
    std::fflush(stdout);
}
void Desktop::show_system(){if(page==12){leave_system();return;}system_return_=page;system_field_=field;page=12;field=-1;pending_power.clear();focus_page_=-1;focus_visible_=false;system_valid_=false;system_={};refresh_system();std::printf("ZUNO_M148 SYSTEM_OPEN\n");std::fflush(stdout);}
void Desktop::show_quick(){focus_page_=-1;focus_visible_=false;if(page==9){page=quick_return_;changed=true;return;}quick_return_=page;page=9;field=-1;pending_power.clear();quick_valid=false;quick_network.clear();quick_audio.clear();request("STATUS");changed=true;std::printf("ZUNO_M105 QUICK_OPEN return=%d\n",quick_return_);std::fflush(stdout);}
void Desktop::quick_action(int action){
 if(action>=0&&action<3){request("VOLUME\t"+std::to_string((action+1)*25));}
 else if(action==3)request("MUTE");else if(action==4)request("STATUS");
 else if(action==5)activate(3);else if(action==6)activate(4);else if(action==7)show_appearance();
 else if(action==8){launch_settings=true;}else if(action==9)set_light(!light);
 std::printf("ZUNO_M105 ACTION id=%d\n",action);std::fflush(stdout);
}
void Desktop::network_action(int action){
 if(action==0){
  bool valid_interface=!interface.empty()&&interface!="."&&interface!=".."&&interface.size()<=32&&std::all_of(interface.begin(),interface.end(),[](unsigned char c){return (c>='a'&&c<='z')||(c>='A'&&c<='Z')||(c>='0'&&c<='9')||(c&&std::strchr("_.:-",c));});
  auto valid_text=[](const std::string& value){return clean(value)==value&&std::none_of(value.begin(),value.end(),[](unsigned char c){return c<32||c==127;});};
  if(!valid_interface||ssid.empty()||ssid.size()>32||secret.size()<8||secret.size()>63||!valid_text(ssid)||!valid_text(secret)){status="Use a valid interface, 1-32 byte SSID and 8-63 byte WPA2 password";changed=true;return;}
  bool busy=socket_>=0;request("WIFI\t"+interface+"\t"+hex(ssid)+"\t"+hex(secret));bool accepted=!busy&&socket_>=0;if(accepted)secret.clear();
  std::printf("ZUNO_M107 NETWORK action=0 accepted=%d\n",accepted);
 }else if(action==1){request("DISCONNECT");std::printf("ZUNO_M107 NETWORK action=1\n");}
 else if(action==2){request("STATUS");std::printf("ZUNO_M107 NETWORK action=2\n");}
 std::fflush(stdout);
}
void Desktop::audio_action(int action){if(action==0){volume=std::clamp(volume,0,100);request("VOLUME\t"+std::to_string(volume));}else if(action==1)request("MUTE");else if(action==2)request("STATUS");std::printf("ZUNO_M107 AUDIO action=%d target=%d\n",action,volume);std::fflush(stdout);}
bool Desktop::panel_key(unsigned k,const std::string& text,bool ctrl,bool shift){
 if(page!=2&&page!=3)return false;
 if(k==KEY_F1||k==KEY_F5||k==KEY_F6||k==KEY_F7||k==KEY_F8||k==KEY_F9||(ctrl&&(k==KEY_1||k==KEY_2)))return false;
 if(focus_page_!=page){bool restore=page==2&&field>=2&&field<=4;focus_page_=page;focus_=restore?field-2:0;focus_visible_=restore;}
 int count=page==2?6:3;
 if(k==KEY_ESC){if(field>=2){field=-1;focus_visible_=false;}else activate(0);return true;}
 bool editing=page==2&&field>=2&&field<=4;
 if(k==KEY_TAB||(!editing&&(k==KEY_UP||k==KEY_DOWN))){if(k==KEY_TAB&&!focus_visible_)focus_=shift?count-1:0;else focus_=(focus_+((k==KEY_TAB?shift:k==KEY_UP)?-1:1)+count)%count;focus_visible_=true;field=page==2&&focus_<3?focus_+2:-1;}
 else if(editing){
  if(ctrl)return true;
  auto*value=field==2?&interface:field==3?&ssid:&secret;size_t cap=field==4?63:32;
  if(k==KEY_ENTER){focus_=(focus_+1)%count;field=focus_<3?focus_+2:-1;focus_visible_=true;}
  else if(k==KEY_BACKSPACE)erase_character(*value);
  else if(!text.empty()&&clean(text)==text&&std::none_of(text.begin(),text.end(),[](unsigned char c){return c<32||c==127;})&&value->size()+text.size()<=cap)*value+=text;
  changed=true;return true;
 }else if(page==3&&focus_==0&&!ctrl&&(k==KEY_LEFT||k==KEY_RIGHT||k==KEY_HOME||k==KEY_END)){volume=k==KEY_HOME?0:k==KEY_END?100:std::clamp(volume+(k==KEY_LEFT?-5:5),0,100);focus_visible_=true;std::printf("ZUNO_M107 AUDIO_TARGET value=%d\n",volume);std::fflush(stdout);return true;}
 else if(!ctrl&&(k==KEY_ENTER||k==KEY_SPACE)){focus_visible_=true;if(page==2){if(focus_<3)field=focus_+2;else network_action(focus_-3);}else audio_action(focus_);return true;}
 else if(!ctrl&&!editing&&(k==KEY_HOME||k==KEY_END)){focus_=k==KEY_HOME?0:count-1;field=page==2&&focus_<3?focus_+2:-1;focus_visible_=true;}
 else return true;
 changed=true;std::printf("ZUNO_M107 FOCUS page=%d item=%d field=%d\n",page,focus_,field);std::fflush(stdout);return true;
}
std::string Desktop::removal_task() const {
 return std::string(removing_==Removal::Editor?"NPP":removing_==Removal::Android?"APK":"WINDOWS")+(delete_app_data_?"\tremove-delete":"\tremove-keep");
}
void Desktop::review_removal(Removal app){
 if(socket_>=0||install_pending_||removal_pending_)return;
 removing_=app;delete_app_data_=false;removal_focus_=0;page=17;field=-1;status="Ready";changed=true;
 std::puts("ZUNO_GUIDED REMOVE_REVIEW");std::fflush(stdout);
}
void Desktop::removal_action(int item){
 if(removal_pending_||socket_>=0)return;
 removal_focus_=item;
 if(item==0||item==1)delete_app_data_=item==1;
 else if(item==2)activate(5);
 else if(item==3){request(removal_task());removal_pending_=socket_>=0;}
 changed=true;
}
void Desktop::windows_action(int item){
 // An explicit app action takes precedence over the Apps page's read-only status refresh.
 if (item != legacy_windows_actions + 4 && socket_ >= 0 && status_request_) {
     close(socket_);
     socket_ = -1;
     status_request_ = false;
     response_.clear();
 }

 int index=legacy_windows_actions+7+2*int(apk_installed_);
 for(const auto &app:native_apps){
    if(!app.supported())continue;
    const bool installed=app.installed();
    if(item==index || (installed && item==index+1)){
        const char *task=item==index?(installed?"launch":"install"):"remove";
        std::printf("ZUNO_NATIVE_%s %s\n",app.request,task);std::fflush(stdout);
        request(std::string(app.request)+"\t"+task);return;
    }
    index+=1+int(installed);
 }
 if(item==legacy_windows_actions+4){request("STATUS");return;}
 if(item==legacy_windows_actions+5){request("ANDROID\tlaunch");return;}
 if(item==legacy_windows_actions+6){request("ANDROID\tstop");return;}
 if(item==legacy_windows_actions+7&&apk_installed_){
    std::puts("ZUNO_GUIDED APK_ICON");std::fflush(stdout);request("APK\tlaunch");return;
 }
 if(apk_installed_&&item==legacy_windows_actions+8){review_removal(Removal::Android);return;}
 if(item<0||item>=legacy_windows_actions+4)return;
 if(item<legacy_windows_actions&&item>0&&!zip_installed_)return;
#if defined(__aarch64__)
 if(item==0&&legacy_windows_actions){activate(1);status="Double-click the 7-Zip installer in Files";return;}
#endif
 if(item==3&&legacy_windows_actions){review_removal(Removal::Zip);return;}
 if(item<legacy_windows_actions){if(item==1&&zip_installed_){std::puts("ZUNO_GUIDED ICON");std::fflush(stdout);}const char*t[]={"install","launch","stop","uninstall"};request(std::string("WINDOWS\t")+t[item]);}
#if defined(__aarch64__)
 else if(legacy_windows_actions){
    switch(item-legacy_windows_actions){
        case 0:activate(1);status="Double-click the Notepad++ executable in Files";break;
        case 1:if(npp_installed_){std::puts("ZUNO_F14 EDITOR_ICON");std::fflush(stdout);request("NPP\tlaunch");}break;
        case 2:if(npp_installed_)request("NPP\tstop");break;
        case 3:if(npp_installed_){review_removal(Removal::Editor);return;}request("STATUS");break;
    }
 }else status="Enable Windows support in Settings first";
#else
 else{const char*t[]={"prepare","launch","stop","remove"};request(std::string("NOTEPAD\t")+t[item-legacy_windows_actions]);}
#endif
 std::printf("ZUNO_M11 APP_ACTION item=%d\n",item);std::fflush(stdout);
}
int Desktop::focus_count()const{return page==12?4:page==4?legacy_windows_actions+7+2*int(apk_installed_)+native_action_count():page==0?6:page==9?10:page==7?5:page==5?5:page==2?6:page==3?3:0;}
void Desktop::show_help(){if(page==10){page=help_return_;field=help_field_;}else{help_return_=page;help_field_=field;help_sheet_=0;page=10;field=-1;pending_power.clear();}changed=true;std::printf("ZUNO_M106 GUIDE page=%d sheet=%d\n",page,help_sheet_);std::fflush(stdout);}
void Desktop::focus_activate(){int item=focus_;std::printf("ZUNO_M106 ACTIVATE page=%d item=%d\n",page,item);std::fflush(stdout);
 if(page==0)activate(item+1);
 else if(page==12){if(item==0)refresh_system();else if(item==1)leave_system();else if(item==2)save_system_report();else show_updates();}
 else if(page==9)quick_action(item);
 else if(page==4)windows_action(item);
 else if(page==7){if(item<2)set_light(item==0);else if(item<4)set_wallpaper(item==3);else launch_settings=true;}
 else if(page==5){if(item<3){const char*actions[]={"suspend","reboot","poweroff"};pending_power=actions[item];}else if(item==3){if(!pending_power.empty()){request("POWER\t"+pending_power+"\tCONFIRM");pending_power.clear();}}else pending_power.clear();}
}
bool Desktop::focus_key(unsigned k,bool shift){int count=focus_count();if(!count)return false;
 if(focus_page_!=page){focus_page_=page;focus_=0;focus_visible_=false;}
 if(k==KEY_TAB||k==KEY_LEFT||k==KEY_RIGHT||k==KEY_UP||k==KEY_DOWN||k==KEY_HOME||k==KEY_END){
  if(k==KEY_TAB&&!focus_visible_)focus_=shift?count-1:0;else if(k==KEY_HOME)focus_=0;else if(k==KEY_END)focus_=count-1;
  else focus_=(focus_+((k==KEY_TAB?shift:(k==KEY_LEFT||k==KEY_UP))?-1:1)+count)%count;
  focus_visible_=true;std::printf("ZUNO_M106 FOCUS page=%d item=%d\n",page,focus_);std::fflush(stdout);return true;}
 if(k==KEY_ENTER||k==KEY_SPACE){focus_visible_=true;focus_activate();return true;}return false;
}
void Desktop::activate(int index){int old_page=page;status="Ready";field=-1;pending_power.clear();if(index==0){page=0;status="Ready";}else if(index==1){page=1;list();}else if(index==2){launch_settings=true;}else if(index==3){page=2;request("STATUS");}else if(index==4){page=3;request("STATUS");}else if(index==5){page=4;request("STATUS");}else if(index==6)page=5;if(old_page!=page){focus_page_=-1;focus_visible_=false;}changed=true;std::printf("ZUNO_DESKTOP PAGE id=%d\n",page);std::fflush(stdout);}
void Desktop::activate_menu(int item){menu_open_=false;changed=true;switch(item){case 0:show_system();break;case 1:show_quick();break;case 2:show_recent();break;case 3:page=6;field=-1;pending_power.clear();break;case 4:show_appearance();break;case 5:show_help();break;case 6:show_notifications=true;break;case 7:show_trash();break;case 8:wallpaper();break;case 9:activate(6);break;case 10:logout_requested=true;break;}}
void Desktop::click(double x,double y,int w,int h,uint32_t event_ms){changed=true;focus_page_=-1;focus_visible_=false;
 if(page==19&&y>=358&&y<400){
    if(x>=60&&x<236)runtime_action(false);
    if(x>=252&&x<472)runtime_action(true);
    return;
 }
 if(page==19&&socket_>=0)return;
 if(page!=1||x<28||x>=260||y<134||y>=134+rows_*28)last_click_path_.clear();
 if(page==17){
    if(y>=215&&y<257){if(x>=40&&x<230)removal_action(0);else if(x>=240&&x<440)removal_action(1);}
    if(y>=310&&y<352){if(x>=40&&x<185)removal_action(2);else if(x>=195&&x<395)removal_action(3);}
    return;
 }
 if(page==16){
 if(y>=242&&y<284){if(x>=40&&x<210){if(selected_installed()&&!install_pending_)activate(5);else confirm_installer();}else if(x>=226&&x<370&&!install_pending_){page=1;status="Ready";}}
 return;}
 if(language_menu_){if(y>=0&&y<32&&x>=w-118&&x<w-64){language_menu_=false;return;}int left=w-352;if(x>=left&&x<left+320&&y>=42&&y<222){input_.request(int((y-42)/30));language_menu_=false;return;}if(x>=left&&x<left+320&&y>=234&&y<268){launch_keyboard_settings=true;launch_settings=true;}language_menu_=false;return;}
 if(menu_open_){if(x>=144&&x<424&&y>=36&&y<388)activate_menu(int((y-36)/32));else menu_open_=false;return;}
 if(y>=0&&y<32){if(x>=140&&x<212){language_menu_=false;menu_open_=true;menu_selection_=0;return;}if(x>=w-190&&x<w-154){activate(3);return;}if(x>=w-154&&x<w-118){page=15;field=-1;pending_power.clear();status="Bluetooth is not configured";return;}if(x>=w-118&&x<w-64){show_languages();return;}if(x>=w-48&&x<w-8){set_light(!light);return;}if(x<135)activate(0);return;}

 if(page==10){if(y>=h-160&&y<h-118){if(x>=40&&x<200){show_help();}else if(x>=220&&x<400){help_sheet_=(help_sheet_+1)%3;std::printf("ZUNO_M106 GUIDE_SHEET sheet=%d\n",help_sheet_);std::fflush(stdout);}}return;}

 if(y>=h-76&&y<h-20){int left=(w-364)/2;int i=int((x-left)/52);if(x>=left&&x<left+364)activate(i);return;}
 if(page==18){
 if(update_view_==UpdateView::choose && !update_files_.empty() && x>=40&&x<w-40&&y>=165&&y<165+int(update_files_.size())*44){update_index_=int((y-165)/44);update_action();}
 else if(y>=540&&y<582&&x>=40&&x<320)update_action();
 else if(y>=540&&y<582&&x>=340&&x<540){page=12;refresh_system();}
 return;}
 if(page==12){if(x>=40&&x<300&&y>=600&&y<642){show_updates();return;}if(y>=540&&y<582){if(x>=40&&x<240)refresh_system();else if(x>=260&&x<460)leave_system();else if(x>=480&&x<720)save_system_report();}return;}
 if(page==0)return;

 if(page==13){zuno_wallpapers::GalleryLayout grid(w,h);wallpaper_columns_=grid.columns;for(int i=0;i<zuno_wallpapers::count;++i){int xx=grid.x(i),yy=grid.y(i);if(x>=xx&&x<xx+grid.card_width&&y>=yy&&y<yy+grid.card_height){wallpaper_focus_=i;select_wallpaper(i);return;}}return;}
 if(page==11){trash_keyboard_=false;if(x>=40&&x<380&&y>=180&&y<516){int next=trash_first_+int((y-180)/28);if(next<int(trash_entries_.size()))select_trash(next);trash_focus_=0;}else if(x>=410&&x<w-40&&y>=h-230&&y<h-190){trash_focus_=1;trash_keyboard_=true;}else if(y>=h-160&&y<h-118){if(x>=40&&x<200){trash_focus_=0;preview_trash();}else if(x>=220&&x<400){recover_trash();}else if(x>=420&&x<600){trash_focus_=3;list_trash();}}}
 else if(page==1){if(w>=1000&&x>=780&&x<960&&y>=h-160&&y<h-118){show_trash();return;}if(x>=280&&x<w-32&&y>=84&&y<124){if(x>=w-76&&!query.empty()){query.clear();search_refresh();}field=5;return;}if(x<260&&y>=134&&y<134+rows_*28){int i=first_+int((y-134)/28);if(i<int(names_.size())){selection=i;name=names_[i];field=-1;auto path=relative_name(name);
 if(!event_ms)event_ms=uint32_t(std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now().time_since_epoch()).count());
 bool twice=path==last_click_path_ && event_ms-last_click_ms_<=500;
 if(zuno_installer::executable(name)||zuno_installer::android(name)){std::printf("ZUNO_GUIDED FILE_CLICK count=%d\n",twice?2:1);std::fflush(stdout);}
 last_click_ms_=event_ms;last_click_path_=twice?"":path;if(twice)open_file();}return;}if(x>=630&&y>=h-160&&y<h-122){restore_trash();return;}if(x>=280&&y>=150&&y<190){field=0;return;}if(x>=280&&y>=210&&y<h-185){field=1;return;}if(y>=h-160&&y<h-122){int i=int((x-32)/95);if(x>=32&&i<6)file_action(i);}}
 else if(page==2){if(x>=40&&x<w-40){for(int i=0;i<3;++i){if(y>=170+i*60&&y<210+i*60){field=i+2;focus_=i;focus_page_=2;focus_visible_=true;}}if(y>=350&&y<392){for(int i=0;i<3;++i){if(x>=40+i*180&&x<200+i*180){field=-1;focus_=i+3;focus_page_=2;network_action(i);}}}}}
 else if(page==3){if(x>=60&&x<w-60&&y>=180&&y<230){volume=std::clamp(int((x-60)*100/(w-120)),0,100);focus_=0;focus_page_=3;audio_action(0);}else if(y>=260&&y<302){if(x>=40&&x<260){focus_=1;focus_page_=3;audio_action(1);}else if(x>=w/2&&x<w/2+220){focus_=2;focus_page_=3;audio_action(2);}}}
 else if(page==4){
    if(apk_installed_&&x>=670&&x<818&&y>=330&&y<372){windows_action(legacy_windows_actions+8);return;}
    int index=legacy_windows_actions+7+2*int(apk_installed_);
    for(const auto &app:native_apps){
        if(!app.supported())continue;
        const bool installed=app.installed();
        const int remove_x=app.x+app.width+10;
        if(y>=app.y && y<app.y+42 && x>=app.x&&x<app.x+app.width){windows_action(index);return;}
        if(installed && y>=app.y && y<app.y+42 && x>=remove_x&&x<remove_x+app.width){windows_action(index+1);return;}
        index+=1+int(installed);
    }
 if(x>=40&&x<610){int i=int((x-40)/145);if(i<4&&x<40+145*i+135){if(y>=190&&y<232&&legacy_windows_actions)windows_action(i);else if(y>=320&&y<362)windows_action(legacy_windows_actions+i);}}if(y>=395&&y<437){for(int i=0;i<3+int(apk_installed_);++i)if(x>=40+210*i&&x<(i==3?810:240+210*i))windows_action(legacy_windows_actions+4+i);}}
 else if(page==9){if(y>=180&&y<222&&x>=40&&x<400){int i=int((x-40)/120);if(x<40+i*120+110)quick_action(i);}else if(y>=240&&y<282&&x>=40&&x<400){quick_action(x<210?3:4);}else if(y>=320&&y<362&&x>=40&&x<400){quick_action(x<210?5:6);}else if(y>=380&&y<422&&x>=40&&x<400){quick_action(x<210?7:8);}else if(y>=450&&y<492&&x>=40&&x<400){quick_action(9);}}
 else if(page==8){if(y>=180&&y<180+38*int(recent_.size())&&x>=40&&x<380){recent_selection_=int((y-180)/38);recent_preview_.clear();recent_opened_path_.clear();}else if(y>=h-160&&y<h-118){if(x>=40&&x<240){clear_recent();}else if(x>=260&&x<460){open_recent();}}}
 else if(page==7){if(y>=185&&y<227&&x>=40&&x<380)set_light(x<220);else if(y>=310&&y<352&&x>=40&&x<380)set_wallpaper(x>=220);else if(y>=410&&y<452&&x>=40&&x<300)launch_settings=true;else if(y>=510&&y<552&&x>=40&&x<300)show_wallpapers();}
 else if(page==5){if(y>=185&&y<240){int i=int((x-40)/180);const char*t[]={"suspend","reboot","poweroff"};if(x>=40&&i<3)pending_power=t[i];}else if(y>=300&&y<350){if(x<300&&!pending_power.empty()){request("POWER\t"+pending_power+"\tCONFIRM");pending_power.clear();}else pending_power.clear();}}
}
void Desktop::key(unsigned k,const std::string&t,bool ctrl,bool shift,bool alt){changed=true;last_click_path_.clear();
 if(page==19){
    if(k==KEY_ESC)runtime_action(false);
    else if(k==KEY_TAB||k==KEY_LEFT||k==KEY_RIGHT)runtime_primary_=!runtime_primary_;
    else if(k==KEY_SPACE||k==KEY_ENTER)runtime_action(runtime_primary_);
    return;
 }
 if(page==17){
    if(removal_pending_)return;
    if(k==KEY_ESC)removal_action(2);
    else if(k==KEY_TAB||k==KEY_LEFT||k==KEY_RIGHT)removal_focus_=(removal_focus_+((k==KEY_LEFT||(k==KEY_TAB&&shift))?3:1))%4;
    else if(k==KEY_ENTER||k==KEY_SPACE)removal_action(removal_focus_);
    return;
 }
 if(page==16){if(install_pending_)return;if(k==KEY_ESC){page=1;status="Ready";}else if(k==KEY_TAB||k==KEY_LEFT||k==KEY_RIGHT)cancel_focus_=!cancel_focus_;
 else if(k==KEY_ENTER||k==KEY_SPACE){if(cancel_focus_)page=1;else if(selected_installed())activate(5);else confirm_installer();}
 return;
 }
 if(alt&&k==KEY_F){language_menu_=false;menu_open_=!menu_open_;menu_selection_=0;return;}
 if(menu_open_){if((k>=KEY_F1&&k<=KEY_F10)||k==KEY_F11||k==KEY_F12){menu_open_=false;}else{if(k==KEY_ESC)menu_open_=false;else if(k==KEY_UP||k==KEY_DOWN||k==KEY_TAB)menu_selection_=(menu_selection_+(k==KEY_UP||(k==KEY_TAB&&shift)?10:1))%11;else if(k==KEY_HOME)menu_selection_=0;else if(k==KEY_END)menu_selection_=10;else if(k==KEY_ENTER||k==KEY_SPACE)activate_menu(menu_selection_);return;}}

 if(language_menu_){if(k==KEY_ESC){language_menu_=false;return;}if(k==KEY_UP||k==KEY_LEFT||k==KEY_DOWN||k==KEY_RIGHT||k==KEY_TAB)language_focus_=(language_focus_+(k==KEY_UP||k==KEY_LEFT||(k==KEY_TAB&&shift)?6:1))%7;else if(k==KEY_HOME)language_focus_=0;else if(k==KEY_END)language_focus_=6;else if(k==KEY_ENTER||k==KEY_SPACE){if(language_focus_<6)input_.request(language_focus_);else{launch_keyboard_settings=true;launch_settings=true;}language_menu_=false;}return;}

 if(page==13){if(k==KEY_ESC){show_appearance();return;}if(!ctrl){if(k==KEY_LEFT||k==KEY_UP||k==KEY_TAB||k==KEY_RIGHT||k==KEY_DOWN){int delta=k==KEY_LEFT||(k==KEY_TAB&&shift)?-1:k==KEY_UP?-wallpaper_columns_:k==KEY_DOWN?wallpaper_columns_:1;wallpaper_focus_=(wallpaper_focus_+delta+10)%10;}else if(k==KEY_HOME)wallpaper_focus_=0;else if(k==KEY_END)wallpaper_focus_=9;else if(k==KEY_ENTER||k==KEY_SPACE)select_wallpaper(wallpaper_focus_);else if(k==KEY_F6){show_appearance();}else if(k<KEY_F1||k>KEY_F12)return;if(k<KEY_F1||k>KEY_F12)return;}}
 if(k==KEY_F12&&page!=10){show_system();return;}
 if(page==18){
    if(k==KEY_ESC){if(update_view_==UpdateView::confirm){show_updates();}else{page=12;refresh_system();}return;}
    if(socket_>=0)return;
    if(update_view_==UpdateView::choose&&!update_files_.empty()){
       int last=int(update_files_.size())-1;
       if(k==KEY_UP)update_index_=std::max(0,update_index_-1);
       if(k==KEY_DOWN)update_index_=std::min(last,update_index_+1);
       if(k==KEY_HOME)update_index_=0;
       if(k==KEY_END)update_index_=last;
    }
    if(k==KEY_ENTER||k==KEY_SPACE)update_action();
    else if(k==KEY_R&&update_view_!=UpdateView::confirm)show_updates();
    return;
 }
 if(page==12){if(!ctrl&&k==KEY_U){show_updates();return;}if(k==KEY_ESC){leave_system();return;}if(!ctrl&&k==KEY_R){refresh_system();return;}if(!ctrl&&k==KEY_S){save_system_report();return;}}
 if(k==KEY_F1){show_help();return;}
 if(page==10){if(k==KEY_ESC){show_help();}else if(k==KEY_TAB||k==KEY_PAGEDOWN||k==KEY_PAGEUP||k==KEY_LEFT||k==KEY_RIGHT){help_sheet_=(help_sheet_+((k==KEY_LEFT||k==KEY_PAGEUP||(k==KEY_TAB&&shift))?2:1))%3;std::printf("ZUNO_M106 GUIDE_SHEET sheet=%d\n",help_sheet_);std::fflush(stdout);}return;}
 if(k==KEY_F4){show_trash();return;}
 if(trash_key(k,t,ctrl,shift))return;
 if(panel_key(k,t,ctrl,shift))return;
 if(!ctrl&&focus_key(k,shift))return;

 if(k==KEY_F5){show_quick();return;}
 if(page==9&&!ctrl){if(k==KEY_ESC){page=quick_return_;return;}int action=k==KEY_1?0:k==KEY_2?1:k==KEY_3?2:k==KEY_M?3:k==KEY_R?4:k==KEY_N?5:k==KEY_A?6:k==KEY_P?7:k==KEY_S?8:k==KEY_T?9:-1;if(action>=0){quick_action(action);return;}}
 if(k==KEY_F9){show_recent();return;}
 if(k==KEY_F7){show_appearance();return;}
 if(page==7&&!ctrl&&(k==KEY_L||k==KEY_D)){set_light(k==KEY_L);return;}
 if(k==KEY_F8){page=6;field=-1;pending_power.clear();std::printf("ZUNO_M10 NOTICES count=%zu\n",notices_.size());std::fflush(stdout);return;}
 if(ctrl&&k==KEY_1){activate(1);return;}if(ctrl&&k==KEY_2){pending_power.clear();launch_settings=true;return;}if(k==KEY_F6){wallpaper();return;}
 if(page==8&&!ctrl){if(k==KEY_UP||k==KEY_DOWN||k==KEY_HOME||k==KEY_END){if(k==KEY_HOME){recent_selection_=0;}else if(k==KEY_END){recent_selection_=int(recent_.size())-1;}else{recent_selection_+=k==KEY_UP?-1:1;}recent_selection_=std::clamp(recent_selection_,0,std::max(0,int(recent_.size())-1));recent_preview_.clear();recent_opened_path_.clear();return;}if(k==KEY_ENTER){open_recent();return;}}
 if(page==1&&ctrl&&k==KEY_F){field=5;return;}
 if(page==1&&field==5){search_key(k,t,ctrl);return;}
 if(page==1&&ctrl){if(k==KEY_S){file_action(5);return;}if(k==KEY_Z){restore_trash();return;}if(k==KEY_N){name.clear();editor.clear();field=0;return;}if(k==KEY_G){file_action(2);return;}if(k==KEY_R){file_action(3);return;}}
 if(page==1&&k==KEY_F2){if(selection>=0&&selection<int(names_.size()))name=names_[selection];field=0;return;}
 if(page==1&&k==KEY_TAB){field=field==-1?0:field==0?1:-1;return;}
 if(page==1&&field<0){if(k==KEY_DELETE){file_action(4);return;}if(k==KEY_BACKSPACE){file_action(1);return;}
  if(k==KEY_UP||k==KEY_DOWN||k==KEY_PAGEUP||k==KEY_PAGEDOWN||k==KEY_HOME||k==KEY_END){if(k==KEY_HOME)selection=0;else if(k==KEY_END)selection=int(names_.size())-1;else selection+=(k==KEY_UP?-1:k==KEY_DOWN?1:k==KEY_PAGEUP?-rows_:rows_);reveal();if(!names_.empty())name=names_[selection];return;}}
if(k==KEY_ESC){if(field>=0){field=-1;return;}pending_power.clear();page=0;return;}if(field>=0){std::string*p=field==0?&name:field==1?&editor:field==2?&interface:field==3?&ssid:&secret;size_t cap=field==1?8192:field==4?63:80;
 if(k==KEY_BACKSPACE){if(!p->empty()){size_t i=p->size()-1;while(i>0&&(static_cast<unsigned char>((*p)[i])&0xc0)==0x80)--i;p->erase(i);}}else if(k==KEY_TAB){field=(field==2||field==3)?field+1:0;}else if(k==KEY_ENTER&&field==1&&p->size()<cap)*p+='\n';else if(!ctrl&&!t.empty()&&p->size()+t.size()<=cap&&clean(t)==t&&std::none_of(t.begin(),t.end(),[](unsigned char c){return c<32||c==127;}))*p+=t;return;}
 if(k==KEY_ENTER){if(page==0)launch_settings=true;else if(page==1)open_file();}else if(k==KEY_UP&&page==1)selection=std::max(0,selection-1);else if(k==KEY_DOWN&&page==1)selection=std::min(std::max(0,int(names_.size())-1),selection+1);
}
void Desktop::draw(cairo_t*c,int w,int h,cairo_surface_t*logo){
 auto*menu_ax=zuno::ax::capture;if(menu_open_||language_menu_)zuno::ax::capture=nullptr;
 const auto&skin=zuno_skin::palette(light);
 auto box=[&](double x,double y,double a,double b,double r,double,double){auto colour=r==.18||r==.16?skin.selected:r==.20?skin.selected:r==.12?skin.raised:skin.surface;zuno_skin::panel(c,x,y,a,b,colour,skin.border,a<250?8:14);};
 auto text=[&](double x,double y,int sz,const std::string&s,bool muted=false){cairo_select_font_face(c,"DejaVu Sans",CAIRO_FONT_SLANT_NORMAL,CAIRO_FONT_WEIGHT_NORMAL);cairo_set_font_size(c,sz);zuno_skin::source(c,muted?skin.muted:skin.text);std::string v=clean(s);std::replace(v.begin(),v.end(),'\n',' ');zuno_text::draw(c,x,y,sz,v);if(zuno::ax::capture)zuno::ax::capture->label(x,y,sz,v);};
 auto button=[&](int x,int y,int bw,const char*t){if(zuno::ax::capture)zuno::ax::capture->button(x,y,bw,42,t);zuno_skin::panel(c,x,y,bw,42,skin.button,skin.border,10);text(x+12,y+27,16,t);};
 auto lines=[&](int x,int y,int size,const std::string&s,int max){zuno_skin::source(c,skin.text);auto value=clean(s);zuno_text::lines(c,x,y,size,value,w-x-40,max);if(zuno::ax::capture)zuno::ax::capture->label(x,y,size,value);};
 if(page==0)zuno_skin::image_wallpaper(c,w,h,light,theme,wallpaper_id_);else zuno_skin::wallpaper(c,w,h,light,theme);
 if(zuno::ax::capture&&page==2)zuno::ax::capture->protect(40,290,w-80,40);
 zuno_skin::source(c,skin.surface);cairo_rectangle(c,0,0,w,32);cairo_fill(c);
 cairo_save(c);cairo_translate(c,16,7);cairo_scale(c,18./cairo_image_surface_get_width(logo),18./cairo_image_surface_get_height(logo));cairo_set_source_surface(c,logo,0,0);cairo_paint(c);cairo_restore(c);
 text(46,23,18,"ZunoOS");text(156,22,14,"File");auto clock=zuno_skin::clock();cairo_select_font_face(c,"DejaVu Sans",CAIRO_FONT_SLANT_NORMAL,CAIRO_FONT_WEIGHT_NORMAL);cairo_set_font_size(c,12);cairo_text_extents_t ce{};cairo_text_extents(c,clock.short_label.c_str(),&ce);text(w-214-ce.width-ce.x_bearing,21,12,clock.short_label);
 zuno_skin::mode_icon(c,w-40,4,light,skin.text);zuno_skin::icon(c,2,w-184,6,22,skin.text);zuno_skin::status_icon(c,0,w-148,5,skin.text);zuno_skin::status_icon(c,1,w-112,5,skin.text);text(w-85,21,10,input_.available?zuno_input::codes[input_.selected]:"--");
 if(zuno::ax::capture){zuno::ax::capture->button(w-190,0,36,32,"Network");zuno::ax::capture->button(w-154,0,36,32,"Bluetooth");zuno::ax::capture->button(w-118,0,54,32,"Input languages");zuno::ax::capture->button(140,0,72,32,"File menu");zuno::ax::capture->button(w-48,0,40,32,light?"Switch to Dark mode":"Switch to Light mode");}
 if(page!=0){const char*titles[]={"Home","Files","Network","Audio","Applications","Power","Activity","Appearance","Recent files","Quick Settings","Keyboard guide","Trash bin","System","Wallpapers","Settings","Bluetooth","Install application","Remove application","System update","Windows apps"};text(40,114,28,titles[page]);}

 if(page==19){
    bool active=runtime_state_=="active",removed=runtime_state_=="removed";
    bool done=removed||runtime_state_=="staged",working=socket_>=0;
    const char*headline=working?"Checking Windows support…":runtime_confirm_?
        (active?"Remove Windows support?":"Install Windows support?"):
        done?(removed?"Removal scheduled":"Installation complete"):
        active?"Windows support is on":runtime_state_=="absent"?"Windows support is off":
        runtime_state_=="repair"?"Windows support needs repair":"Could not complete the request";
    text(40,151,16,"System Settings   /   Optional features",true);
    zuno_skin::panel(c,40,180,w-80,245,skin.surface,skin.border,14);
    text(60,223,23,headline);
    text(60,264,16,done?(removed?"Restart to finish removal and free 233 MiB.":"Restart to enable Windows apps."):
        active?"Close Windows apps before removing support.":
        "Attach the ZunoOS Windows support package (233 MiB).");
    text(60,297,16,"Your installed apps and saved files are kept.",true);
    if(!working){
        button(60,358,176,runtime_confirm_?"Cancel":"Done");
        button(252,358,220,done?"Power options":runtime_state_.empty()?"Refresh":
            active?(runtime_confirm_?"Remove":"Remove support…"):
            (runtime_confirm_?"Install":"Install support…"));
        int x=runtime_primary_?252:60,bw=runtime_primary_?220:176;
        zuno_skin::rounded(c,x,358,bw,42,10);zuno_skin::source(c,skin.accent);
        cairo_set_line_width(c,2);cairo_stroke(c);
        if(zuno::ax::capture)zuno::ax::capture->focus(x,358,bw,42);
    }
 }
 if(page==18){
    bool choose=update_view_==UpdateView::choose;
    text(40,150,16,choose?"Files in the attached update folder":selected_bundle_);
    if(choose){
       for(size_t i=0;i<update_files_.size();++i){
          int y=165+44*int(i);
          zuno_skin::panel(c,40,y,w-80,40,i==size_t(update_index_)?skin.selected:skin.surface,skin.border,8);
          text(56,y+26,16,update_files_[i]);
          if(zuno::ax::capture)zuno::ax::capture->button(40,y,w-80,40,update_files_[i]);
       }
    }else{
       const char* message=update_view_==UpdateView::confirm?"Verify the signature and install to the inactive slot?":
          update_view_==UpdateView::ready?"Update verified. Your next boot will try the updated slot.":"Checking and installing. This can take a few minutes.";
       text(40,215,16,message);
       if(update_view_==UpdateView::progress)text(40,245,14,update_poll_?"This page updates by itself. Do not turn off the computer.":"Automatic checking stopped. Select Check progress to try again.",true);
    }
    const char* action=choose?(update_files_.empty()?"Refresh files":"Review selected file"):update_view_==UpdateView::confirm?"Install signed update":update_view_==UpdateView::ready?"Open power menu":"Check progress";
    button(40,540,280,action);button(340,540,200,"Back");
 }
 if(page==15){text(40,160,18,"Bluetooth is not configured on this preview.");text(40,198,15,"Device discovery and pairing are not available yet.",true);text(40,240,14,"Escape returns to Home.",true);}
 if(page==13){text(32,146,14,"Choose a wallpaper. Your selection is saved automatically.",true);zuno_wallpapers::GalleryLayout grid(w,h);wallpaper_columns_=grid.columns;for(int i=0;i<zuno_wallpapers::count;++i){int xx=grid.x(i),yy=grid.y(i);zuno_skin::panel(c,xx,yy,grid.card_width,grid.card_height,i==wallpaper_id_?skin.selected:skin.surface,skin.border,10);auto*thumb=zuno_wallpapers::thumbnail(i);if(thumb){cairo_save(c);cairo_translate(c,xx+(grid.card_width-grid.image_width())/2,yy+8);cairo_scale(c,grid.image_width()/160.0,grid.image_height()/90.0);cairo_set_source_surface(c,thumb,0,0);cairo_paint(c);cairo_restore(c);}text(xx+8,yy+grid.card_height-20,13,zuno_wallpapers::titles[i]);if(zuno::ax::capture)zuno::ax::capture->button(xx,yy,grid.card_width,grid.card_height,std::string(zuno_wallpapers::titles[i])+(i==wallpaper_id_?", selected":""));if(i==wallpaper_focus_){zuno_skin::rounded(c,xx+2,yy+2,grid.card_width-4,grid.card_height-4,9);zuno_skin::source(c,skin.accent);cairo_set_line_width(c,2);cairo_stroke(c);}}text(32,grid.caption_y,13,"Arrow keys: browse   Enter: apply   Esc: appearance",true);}
 if(page==12){text(40,154,15,"Managed Alpha for virtual machines",true);int right=w/2+10;box(40,185,w/2-50,310,.08,.16,.20);box(right,185,w/2-50,310,.08,.16,.20);
  if(system_valid_){text(62,218,14,"Architecture",true);text(62,250,22,system_.arch=="aarch64"?"ARM64":"x86-64");text(62,298,14,"Kernel",true);text(62,330,18,system_.kernel);text(62,378,14,"Booted system",true);text(62,410,20,system_.version+" | slot "+system_.slot);
   text(right+22,218,14,"Available / total memory",true);text(right+22,250,22,std::to_string(system_.available/1024)+" / "+std::to_string(system_.total/1024)+" MiB");text(right+22,298,14,"Last update request",true);std::string u=system_.update=="none"?"No request recorded":system_.update=="unavailable"?"Status unavailable":system_.update=="pending"?"Pending / check needed":system_.update=="ready"?"Ready request":"Failed request";text(right+22,330,18,u);if(system_.source!="-")text(right+22,365,15,"Requested from slot "+system_.source,true);
  }else{lines(62,225,17,"System details unavailable.\nRefresh when the current operation finishes.",4);}
  text(40,518,13,"Memory is a snapshot. Update details describe the last request, not restart approval.",true);button(40,540,200,"Refresh [R]");button(260,540,200,"Back [Esc]");button(480,540,240,"Save report [S]");button(40,600,260,"Choose update file [U]");
 }
 if(page==1){box(280,84,w-312,40,.12,.23,.28);cairo_save(c);cairo_rectangle(c,290,84,w-368,40);cairo_clip(c);text(292,110,14,query.empty()?"Search this folder  Ctrl+F":query,query.empty());cairo_restore(c);if(!query.empty())text(w-62,110,16,"x");
 cairo_save(c);cairo_rectangle(c,24,115,240,19);cairo_clip(c);std::string location="Personal";for(const auto& part:path_)location+=" / "+part;text(32,130,11,location,true);cairo_restore(c);
 box(24,134,240,h-320,.08,.16,.20);rows_=std::clamp((h-340)/28,3,24);reveal();for(int row=0;row<rows_&&first_+row<int(names_.size());++row){int i=first_+row;if(i==selection)box(28,134+row*28,232,28,.18,.34,.37);if(zuno::ax::capture)zuno::ax::capture->choice(28,134+row*28,232,28,names_[i],field<0&&selection==i);text(36,155+row*28,14,std::string(dirs_[i]?"+ ":"  ")+names_[i].substr(0,24));}text(32,h-182,12,std::to_string(names_.size())+(query.empty()?" items | PgUp / PgDn":" matches | PgUp / PgDn"),true);if(names_.empty())text(36,160,14,query.empty()?"No files":"No matches",true);
 box(280,150,w-312,40,.12,.23,.28);text(292,177,16,name);text(280,142,12,"File / folder name",true);box(280,210,w-312,h-400,.08,.16,.20);lines(292,235,14,editor,std::max(1,(h-430)/20));text(280,203,12,"Text preview / new note",true);
 const char*b[]={"Open","Up","Folder","Rename","Trash","Save new"};for(int i=0;i<6;++i)button(32+i*95,h-160,90,b[i]);if(w>=800)button(630,h-160,130,"Undo Trash");if(w>=1000)button(780,h-160,180,"Trash bin [F4]");text(280,h-182,12,"Tab: name / text / list | Ctrl+S: save | Ctrl+Z: undo Trash",true);}
 if(page==1&&field>=0&&field!=5){cairo_set_source_rgb(c,light?.04:.4,light?.38:.84,light?.44:.83);cairo_set_line_width(c,2);cairo_rectangle(c,280,field==0?150:210,w-312,field==0?40:h-400);cairo_stroke(c);}
 if(page==1&&field==5){cairo_set_source_rgb(c,light?.04:.4,light?.38:.84,light?.44:.83);cairo_set_line_width(c,2);cairo_rectangle(c,280,84,w-312,40);cairo_stroke(c);}
 if(page==2){const char*labels[]={"Interface","Network name (SSID)","Password (temporary)"};std::string vals[]={interface,ssid,std::string(secret.size(),'*')};for(int i=0;i<3;++i){text(40,160+i*60,14,labels[i],true);box(40,170+i*60,w-80,40,.12,.23,.28);text(54,197+i*60,18,vals[i]);}button(40,350,160,"Connect");button(220,350,160,"Disconnect");button(400,350,160,"Refresh");auto start=info.find("Network\n"),end=info.find("Audio\n");std::string network=start!=std::string::npos?info.substr(start+8,end==std::string::npos?end:end-start-8):info;lines(40,425,13,network,std::max(1,(h-550)/19));}
 if(page==3){text(40,155,16,"Requested output level (card 0 Master), not a measurement",true);box(60,180,w-120,50,.12,.23,.28);box(60,180,(w-120)*volume/100.,50,.20,.48,.50);text(76,212,20,std::to_string(volume)+"%  |  Arrows: adjust   Enter / Space: apply");button(40,260,220,"Mute / unmute");button(w/2,260,220,"Refresh");auto start=info.find("Audio\n"),end=info.find("Windows\n");std::string audio=start!=std::string::npos?info.substr(start+6,end==std::string::npos?end:end-start-6):info;lines(40,350,14,audio,std::max(1,(h-470)/20));}
 if(page==17){
    text(40,155,22,removing_==Removal::Editor?"Remove Notepad++":removing_==Removal::Android?"Remove Notepad":"Remove 7-Zip");
    text(40,194,16,removing_==Removal::Editor?"This choice applies only to Notepad++. Your 7-Zip files stay in place.":removing_==Removal::Android?"Choose what happens to notes stored in Notepad.":"Choose what happens to files in the 7-Zip workspace.");
    button(40,215,190,delete_app_data_?"Keep saved data":"✓ Keep saved data");
    button(240,215,200,delete_app_data_?"✓ Delete saved data":"Delete saved data");
    text(40,288,15,removing_==Removal::Editor&&delete_app_data_?"Delete the entire Notepad++ workspace, including documents and settings.":delete_app_data_?"Removing the app will permanently delete these saved items.":"Your saved items will be available after reinstalling.");
    button(40,310,145,"Cancel");button(195,310,200,removal_pending_?"Removing…":"Remove application");
    const int xx[]={40,240,40,195},yy[]={215,215,310,310},ww[]={190,200,145,200};
    cairo_set_source_rgb(c,.3,.66,.9);cairo_set_line_width(c,2);cairo_rectangle(c,xx[removal_focus_],yy[removal_focus_],ww[removal_focus_],42);cairo_stroke(c);
 }
 if(page==16){
 text(40,165,24,npp_selected_?"Notepad++":apk_selected_?"Notepad":"7-Zip");text(40,198,16,npp_selected_?"Version 8.9.9.1  ·  Windows x64  ·  Portable":apk_selected_?"Version 3.0.6  ·  Android":"Version 26.06  ·  Windows x64");
 button(40,242,170,install_pending_?"Installing…":selected_installed()?"Show in Apps":"Install");
 if(!install_pending_)button(226,242,144,"Back to Files");
 if(cancel_focus_&&!install_pending_)text(226,310,14,"Back to Files selected");
 }
 if(page==4){
 text(40,155,16,legacy_windows_actions?"7-Zip 26.06  ·  Windows x64":"Windows app support is unavailable",true);
#if defined(__aarch64__)
 const char*zip_action="Open Files";
#else
 const char*zip_action="Install 7-Zip";
#endif
 if(legacy_windows_actions){const char*b[]={zip_action,"Launch 7-Zip","Stop 7-Zip","Remove 7-Zip"};for(int i=0;i<4;++i){
 if(i==1&&zip_installed_){
    button(185,190,135,"");zuno_skin::rounded(c,193,195,34,32,6);cairo_set_source_rgb(c,.14,.33,.58);cairo_fill(c);
    cairo_set_source_rgb(c,1,1,1);zuno_text::draw(c,198,217,15,"7z");text(239,218,16,"7-Zip");
    if(zuno::ax::capture)zuno::ax::capture->choice(185,190,135,42,"Open 7-Zip",false);
 }else if(i==0||zip_installed_)button(40+145*i,190,135,b[i]);}}
 int status_y=475;
 for(const auto &app:native_apps){
     if(!app.supported())continue;
     status_y=std::max(status_y,app.y+67);
     const bool installed=app.installed();
     button(app.x,app.y,app.width,(std::string(installed?"Open ":"Install ")+app.name).c_str());
     if(installed)button(app.x+app.width+10,app.y,app.width,(std::string("Remove ")+app.name).c_str());
 }
 text(40,307,16,"Notepad++ 8.9.9.1",true);
#if defined(__aarch64__)
 if(legacy_windows_actions){
    button(40,320,135,"Open Files");
    if(npp_installed_){
        button(185,320,135,"");
        zuno_skin::rounded(c,193,325,30,32,6);cairo_set_source_rgb(c,.10,.49,.29);cairo_fill(c);
        cairo_set_source_rgb(c,1,1,1);zuno_text::draw(c,197,347,12,"N++");text(228,347,15,"Notepad++");
        if(zuno::ax::capture)zuno::ax::capture->choice(185,320,135,42,"Open Notepad++",false);
        button(330,320,135,"Stop editor");
    }
    button(475,320,135,npp_installed_?"Remove editor":"Refresh");
 }else text(40,346,15,"Enable Windows support in Settings to install Notepad++.",true);
#else
 {const char*b[]={"Prepare editor","Open editor","Stop editor","Remove editor"};for(int i=0;i<4;++i)button(40+145*i,320,135,b[i]);}
#endif
 button(40,395,200,"Refresh status");button(250,395,200,"Android Settings");button(460,395,200,"Stop Android");
 if(apk_installed_){
    button(670,330,148,"Remove Notepad");
    button(670,395,140,"");zuno_skin::rounded(c,679,400,32,31,6);cairo_set_source_rgb(c,.12,.46,.38);cairo_fill(c);
    cairo_set_source_rgb(c,1,1,1);for(int row=0;row<3;++row){cairo_rectangle(c,686,408+row*5,17-row*2,2);cairo_fill(c);}
    text(720,422,16,"Notepad");if(zuno::ax::capture)zuno::ax::capture->choice(670,395,140,42,"Open Notepad",false);
 }
 if(status_y<=h-160)lines(40,status_y,14,info,std::max(1,(h-status_y-135)/20));
#if defined(__aarch64__)
 if(npp_installed_)text(40,h-135,13,"Notepad++ opens C:\\work\\note.txt in its own workspace.",true);
#else
 text(40,h-135,13,"Editor documents on D: are kept when the editor is removed.",true);
#endif
 }
 if(page==5){button(40,185,160,"Suspend");button(220,185,160,"Restart");button(400,185,160,"Shut down");text(40,285,16,pending_power.empty()?"Choose an action to confirm it.":"Confirm: "+std::string(pending_power=="poweroff"?"Shut down":pending_power=="reboot"?"Restart":"Suspend"));button(40,300,240,"Confirm action");button(320,300,180,"Cancel");text(40,390,14,"Save your work first. Suspend still needs physical testing.",true);}
 if(page==9){text(40,155,15,"Set output level (card 0)",true);button(40,180,110,"25% [1]");button(160,180,110,"50% [2]");button(280,180,110,"75% [3]");button(40,240,160,"Mute toggle [M]");button(220,240,170,"Refresh [R]");button(40,320,160,"Network [N]");button(220,320,170,"Audio [A]");button(40,380,160,"Appearance [P]");button(220,380,170,"Settings [S]");button(40,450,350,light?"Switch to Dark [T]":"Switch to Light [T]");text(40,535,13,"F5 / Esc: return. Presets need working audio hardware.",true);
 box(430,150,w-470,h-330,.08,.16,.20);text(446,180,16,quick_valid?"Last explicit status snapshot":"Status unavailable / refresh needed",true);
 if(quick_valid){text(446,217,15,"Network");lines(446,245,12,quick_network,4);text(446,345,15,"Audio");lines(446,373,12,quick_audio,6);}else{lines(446,225,14,"Refresh to read current network and audio.\nRequested levels are not verified output.\nNo background polling.",4);}}
 if(page==8){text(40,155,14,"Opened previews in personal storage. Select, then Open preview or press Enter.",true);for(size_t i=0;i<recent_.size();++i){if(int(i)==recent_selection_)box(40,180+int(i)*38,340,34,.18,.34,.37);cairo_save(c);cairo_rectangle(c,48,180+int(i)*38,320,34);cairo_clip(c);text(52,203+int(i)*38,14,recent_[i]);cairo_restore(c);}if(recent_.empty())text(48,205,16,"No recently opened files",true);box(410,180,w-450,h-370,.08,.16,.20);cairo_save(c);cairo_rectangle(c,420,180,w-470,34);cairo_clip(c);text(422,203,13,recent_opened_path_.empty()?"Read-only preview":recent_opened_path_,true);cairo_restore(c);lines(422,239,14,recent_preview_,std::max(1,(h-430)/20));button(40,h-160,200,"Clear recent list");button(260,h-160,200,"Open preview");text(40,h-180,12,"Up / Down: select. Clearing this list keeps your files.",true);}
 if(page==7){text(40,155,16,"Choose a desktop color scheme",true);button(40,185,160,"Light  [L]");button(220,185,160,"Dark  [D]");text(40,255,16,light?"Selected: Light":"Selected: Dark");text(40,290,16,"Wallpaper",true);button(40,310,160,"Original");button(220,310,160,"Dimmed");text(40,380,14,theme?"Selected: Dimmed":"Selected: Original",true);button(40,410,260,"System Settings");button(40,510,260,"Wallpaper library");text(40,485,14,"F7: appearance   F6: switch wallpaper",true);
 if(w>=1000){zuno_skin::panel(c,460,175,w-500,310,skin.surface,skin.border,18);text(484,210,18,"Your desktop",false);cairo_save(c);cairo_rectangle(c,484,232,w-548,172);cairo_clip(c);cairo_translate(c,484,232);zuno_skin::image_wallpaper(c,w-548,172,light,theme,wallpaper_id_);zuno_skin::panel(c,12,12,w-572,18,skin.surface,skin.border,6);zuno_skin::panel(c,(w-700)/2,132,152,26,skin.surface,skin.border,9);cairo_restore(c);text(484,443,14,light?"Zuno Light":"Zuno Dark");text(484,468,12,"Changes are saved automatically.",true);}
 auto mark=[&](int x,int y,int bw){zuno_skin::rounded(c,x-3,y-3,bw+6,48,13);zuno_skin::source(c,skin.accent);cairo_set_line_width(c,2);cairo_stroke(c);};mark(light?40:220,185,160);mark(theme?220:40,310,160);}
 if(page==6){text(40,155,14,"Recent local file and appearance actions. Cleared when this session ends.",true);for(size_t i=0;i<notices_.size();++i)text(48,205+int(i)*38,16,notices_[notices_.size()-i-1]);if(notices_.empty())text(48,205,16,"No recent actions");}
 if(page==11){text(40,155,14,"Recovery to Personal only. Rename if needed; existing files are never overwritten.",true);
  box(40,180,340,336,.08,.16,.20);for(int row=0;row<12&&trash_first_+row<int(trash_entries_.size());++row){int i=trash_first_+row;if(i==trash_selection_)box(42,180+row*28,336,28,.18,.34,.37);cairo_save(c);cairo_rectangle(c,48,180+row*28,322,28);cairo_clip(c);text(52,201+row*28,14,std::string(trash_dirs_[i]?"+ ":"  ")+recovery_basename(trash_entries_[i]));cairo_restore(c);}if(trash_entries_.empty())text(52,207,16,"Trash is empty",true);
  text(40,540,12,std::to_string(trash_entries_.size())+" items | PgUp / PgDn",true);cairo_save(c);cairo_rectangle(c,410,158,w-450,20);cairo_clip(c);text(412,174,12,trash_selection_>=0?"Stored item: "+trash_entries_[trash_selection_]:"Select an item",true);cairo_restore(c);box(410,180,w-450,h-460,.08,.16,.20);lines(422,208,14,trash_preview_,std::max(1,(h-500)/20));text(410,h-240,12,"Restore name (Personal root)",true);box(410,h-230,w-450,40,.12,.23,.28);text(422,h-203,16,trash_name_);
  button(40,h-160,160,"Preview [Enter]");button(220,h-160,180,"Restore");button(420,h-160,180,"Refresh");text(40,h-180,12,"Tab / Shift+Tab: list, name, Restore, Refresh. No permanent deletion.",true);
  if(trash_keyboard_){int x=trash_focus_==1?410:trash_focus_==2?220:trash_focus_==3?420:40;int y=trash_focus_==0?180:trash_focus_==1?h-230:h-160;int bw=trash_focus_==0?340:trash_focus_==1?w-450:180;int bh=trash_focus_==0?336:trash_focus_==1?40:42;cairo_set_source_rgb(c,light?.04:.65,light?.3:.94,light?.36:.96);cairo_set_line_width(c,3);cairo_rectangle(c,x-3,y-3,bw+6,bh+6);cairo_stroke(c);}
 }
 if(page==10){text(40,155,16,help_sheet_==0?"1 / 3   Moving around":help_sheet_==1?"2 / 3   Files and desktop controls":"3 / 3   Network and Audio",true);
 const char*basic="Tab / Shift+Tab    Next / previous control\nArrows, Home, End    Choose a control\nEnter / Space    Activate the focused control\nF1    Open / close this guide\nF5    Quick Settings; F7    Appearance\nF8    Activity; F9    Recent files\nF12    System details (explicit snapshots)\nCtrl+1    Files; Ctrl+2    System Settings\nF4    Trash bin: preview and restore to Personal\nAlt+Tab    Switch application windows\nF10    Maximize / restore Settings (Fn may be needed)";
 const char*files="Files: Ctrl+F search; Esc clears search / leaves a field\nCtrl+N new note; Ctrl+S save a new file (no overwrite)\nCtrl+G new folder; F2 name field; Ctrl+R rename\nDelete moves selected item to Trash; Ctrl+Z immediate undo\nUp/Down, PgUp/PgDn, Home/End select; Enter previews\nBackspace goes to parent folder when no field is active\nQuick: 1/2/3 output presets; M mute; R refresh; T theme\nPower: choose an action, then separately focus Confirm\nF4 Trash bin: arrows select; Enter previews; Tab to name/Restore\nThis guide protects your draft; F1 / Esc returns to it";
 const char*panels="Network: Tab / Shift+Tab selects fields and actions\nType in Interface, SSID and the masked Password field\nEnter in a field advances; focus Connect to send\nWPA2 password: 8-63 bytes; SSID: 1-32 bytes\nBusy / unavailable before send keeps the password\nAccepted request clears password, not proof of connection\nAudio: Tab selects Requested level, Mute or Refresh\nLevel: Left/Right changes by 5; Home/End sets 0/100\nEnter / Space applies; unavailable hardware reports an error\nEsc leaves a Network field; Esc again returns Home";
 lines(48,210,17,help_sheet_==0?basic:help_sheet_==1?files:panels,12);button(40,h-160,160,"Close [F1/Esc]");button(220,h-160,180,"Next page");text(40,h-180,13,"Tab, arrows or PgUp/PgDn: switch guide page. Other guide keys do not edit files.",true);}
 if(zuno::ax::capture){auto*a=zuno::ax::capture;
  if(page==1){a->entry(280,84,w-312,40,"Search this folder",query,field==5,false);a->entry(280,150,w-312,40,"File or folder name",name,field==0,false);a->entry(280,210,w-312,h-400,"Note text",editor,field==1,false);}
  if(page==2){a->entry(40,170,w-80,40,"Network interface",interface,field==2,false);a->entry(40,230,w-80,40,"Network name",ssid,field==3,false);a->entry(40,290,w-80,40,"Network password","",field==4,true);}
  if(page==11)a->entry(410,h-230,w-450,40,"Restore name",trash_name_,trash_focus_==1,false);
 }
 if(page!=0&&focus_visible_&&focus_page_==page&&focus_count()){
  int x=40,y=0,bw=160,bh=42;
  if(page==0){x=(w-364)/2+(focus_+1)*52;y=h-76;bw=48;bh=56;}
  else if(page==12){x=focus_==1?260:focus_==2?480:40;y=focus_==3?600:540;bw=focus_==3?260:focus_==2?240:200;}
  else if(page==9){if(focus_<3){x=40+focus_*120;y=180;bw=110;}else if(focus_==9){y=450;bw=350;}else{int i=focus_-3;x=i%2?220:40;y=i<2?240:i<4?320:380;bw=i%2?170:160;}}
  else if(page==7){if(focus_<4){x=focus_%2?220:40;y=focus_<2?185:310;}else{y=410;bw=260;}}
  else if(page==2){if(focus_<3){y=170+focus_*60;bw=w-80;bh=40;}else{x=40+(focus_-3)*180;y=350;bw=160;}}
  else if(page==3){if(focus_==0){x=60;y=180;bw=w-120;bh=50;}else{x=focus_==1?40:w/2;y=260;bw=220;}}
  else if(page==4){int native_index=legacy_windows_actions+7+2*int(apk_installed_);if(focus_>=native_index){x=40+210*(focus_-native_index);y=240;bw=200;}else if(apk_installed_&&focus_==legacy_windows_actions+8){x=670;y=330;bw=148;}else if(focus_>=legacy_windows_actions+4){x=40+210*(focus_-legacy_windows_actions-4);y=395;bw=200;}else{int i=focus_<legacy_windows_actions?focus_:focus_-legacy_windows_actions;x=40+i*145;y=focus_<legacy_windows_actions?190:320;bw=135;}}
  else if(page==5){if(focus_<3){x=40+focus_*180;y=185;}else{x=focus_==3?40:320;y=300;bw=focus_==3?240:180;}}
  cairo_set_source_rgb(c,light?.04:.65,light?.3:.94,light?.36:.96);cairo_set_line_width(c,3);cairo_rectangle(c,x-3,y-3,bw+6,bh+6);cairo_stroke(c);if(zuno::ax::capture)zuno::ax::capture->focus(x,y,bw,bh);
 }
 if(page!=0)text(32,h-100,13,status.substr(0,std::max(10,int((w-64)/8))),true);
 int left=(w-364)/2;cairo_save(c);zuno_skin::rounded(c,left-10,h-80,384,64,20);cairo_set_source_rgba(c,skin.surface.r,skin.surface.g,skin.surface.b,light?.72:.78);cairo_fill_preserve(c);cairo_set_source_rgba(c,1,1,1,light?.65:.23);cairo_set_line_width(c,1);cairo_stroke(c);zuno_skin::rounded(c,left-10,h-80,384,64,20);cairo_clip(c);auto*gloss=cairo_pattern_create_linear(0,h-80,0,h-42);cairo_pattern_add_color_stop_rgba(gloss,0,1,1,1,light?.30:.18);cairo_pattern_add_color_stop_rgba(gloss,1,1,1,1,0);cairo_set_source(c,gloss);cairo_rectangle(c,left-10,h-80,384,38);cairo_fill(c);cairo_pattern_destroy(gloss);cairo_restore(c);
 const char*d[]={"Home","Files","Settings","Network","Audio","Apps","Power"};
 for(int i=0;i<7;++i){
  if(zuno::ax::capture)zuno::ax::capture->button(left+i*52,h-76,48,56,d[i]);
  bool active=(i==0&&page==0)||(i==1&&page==1)||(i>=3&&page==i-1);
  if(page!=0&&active)box(left+i*52,h-76,48,56,.16,.30,.34);
  int id=i==0?6:i==1?0:i==2?1:i-1;
  zuno_skin::colourful_icon(c,id,left+i*52+(page==0?4:8),h-(page==0?72:74),page==0?40:32);
  if(page!=0){cairo_select_font_face(c,"DejaVu Sans",CAIRO_FONT_SLANT_NORMAL,CAIRO_FONT_WEIGHT_NORMAL);cairo_set_font_size(c,11);cairo_text_extents_t label{};cairo_text_extents(c,d[i],&label);text(left+i*52+24-label.width/2-label.x_bearing,h-26,11,d[i]);}
  else if(active){zuno_skin::source(c,skin.accent);cairo_new_sub_path(c);cairo_arc(c,left+i*52+24,h-22,2,0,6.283185307);cairo_fill(c);}
 }
 if(page==0&&focus_visible_&&focus_page_==0){int x=left+(focus_+1)*52;zuno_skin::rounded(c,x-2,h-78,52,60,12);zuno_skin::source(c,skin.accent);cairo_set_line_width(c,2);cairo_stroke(c);if(zuno::ax::capture)zuno::ax::capture->focus(x,h-76,48,56);zuno_skin::panel(c,x-18,h-123,88,30,skin.surface,skin.border,9);text(x-8,h-102,13,d[focus_+1]);}
 if(language_menu_){zuno::ax::capture=menu_ax;int left=w-352;zuno_skin::panel(c,left,36,320,238,skin.surface,skin.border,10);for(int i=0;i<6;++i){int yy=42+i*30;if(i==language_focus_)zuno_skin::panel(c,left+5,yy,310,29,skin.selected,skin.selected,5);if(input_.available&&input_.selected==i)text(left+12,yy+21,15,"✓");text(left+38,yy+21,14,std::string(zuno_input::native_names[i])+"  "+(i==0?"(US)":zuno_input::codes[i]));if(zuno::ax::capture){zuno::ax::capture->button(left,yy,320,30,zuno_input::names[i]);if(i==language_focus_)zuno::ax::capture->focus(left,yy,320,30);}}zuno_skin::source(c,skin.border);cairo_rectangle(c,left+10,228,300,1);cairo_fill(c);if(language_focus_==6)zuno_skin::panel(c,left+5,234,310,32,skin.selected,skin.selected,5);text(left+16,256,14,"Keyboard Settings…");if(zuno::ax::capture){zuno::ax::capture->button(left,234,320,34,"Keyboard Settings");if(language_focus_==6)zuno::ax::capture->focus(left,234,320,34);}}

 if(menu_open_){zuno::ax::capture=menu_ax;zuno_skin::panel(c,144,36,280,352,skin.surface,skin.border,10);const char*labels[]={"About ZunoOS","Quick Settings","Recent files","Activity","Appearance","Keyboard guide","Notifications","Trash bin","Wallpaper library","Power","Sign out"};const char*keys[]={"F12","F5","F9","F8","F7","F1","F3","F4","F6","",""};for(int i=0;i<11;++i){if(i==menu_selection_)zuno_skin::panel(c,149,38+i*32,270,28,skin.selected,skin.selected,5);std::string label=labels[i];if(i==6&&notification_count)label+=" ("+std::to_string(notification_count)+")";text(158,57+i*32,14,label);text(384,57+i*32,12,keys[i],true);if(zuno::ax::capture)zuno::ax::capture->button(144,36+i*32,280,32,label+" "+keys[i]);}if(zuno::ax::capture)zuno::ax::capture->focus(144,36+menu_selection_*32,280,32);}

}
