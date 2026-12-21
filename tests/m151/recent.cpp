#include "desktop.hpp"
#include "recent.hpp"
#include <linux/input-event-codes.h>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>
namespace fs=std::filesystem;
static int checks;
static void check(bool b,const char*s){if(!b){throw std::runtime_error(s);}++checks;std::cout<<"M104_PASS "<<s<<'\n';}
static void put(const fs::path&p,const std::string&s){std::ofstream f(p,std::ios::binary);f<<s;}
static std::string get(const fs::path&p){std::ifstream f(p,std::ios::binary);return {std::istreambuf_iterator<char>(f),{}};}
static void open_named(Desktop&d,const std::string&s){d.key(KEY_1,"",true);d.key(KEY_F,"",true);d.key(KEY_ESC,"",false);d.key(KEY_F,"",true);d.key(0,s,false);d.key(KEY_ENTER,"",false);d.key(KEY_ENTER,"",false);}
static void seed(const fs::path&p,const std::vector<std::string>&paths){std::string bytes;if(!zuno_recent::encode(paths,bytes)){throw std::runtime_error("bad fixture");}put(p/".recent-files",bytes);}
static int fds(){int n=0;for(int i=0;i<256;++i){if(fcntl(i,F_GETFD)>=0){++n;}}return n;}
int main(){char pattern[]="/tmp/zuno-m104-XXXXXX";char*root=mkdtemp(pattern);if(!root){return 2;}fs::path p=root;
 try{
  std::vector<std::string> paths;std::string bytes;
  check(zuno_recent::encode({},bytes)&&bytes.size()==6&&zuno_recent::decode(bytes,paths)&&paths.empty(),"empty bounded codec round trip");
  check(zuno_recent::encode({"nested/Caf\xc3\xa9.txt","plain.txt"},bytes)&&zuno_recent::decode(bytes,paths)&&paths[0]=="nested/Caf\xc3\xa9.txt","UTF-8 paths round trip without conversion");
  for(const std::string& bad:{std::string("../escape"),std::string("/absolute"),std::string("a//b"),std::string("a/"),std::string(".Trash/a"),std::string("a/../b"),std::string("a\0b",3),std::string(256,'n')}){check(!zuno_recent::valid_path(bad),"unsafe or unbounded path rejected");}
  std::string deep;for(int i=0;i<33;++i){deep+="d/";}deep+="f";check(!zuno_recent::valid_path(deep),"depth beyond 32 directories rejected");check(!zuno_recent::valid_path(std::string(2049,'x')),"overall path byte bound enforced");
  check(!zuno_recent::encode({"same","same"},bytes),"duplicate paths rejected by encoder");check(!zuno_recent::encode(std::vector<std::string>(9,"x"),bytes),"record count bound enforced");
  zuno_recent::encode({"plain.txt"},bytes);std::string valid=bytes;
  for(const auto&bad:std::vector<std::string>{"bad",valid.substr(0,valid.size()-1),valid+"x",std::string("ZREC1")+char(9),std::string(zuno_recent::max_bytes+1,'x'),std::string("ZREC1")+char(1)+char(255)+char(255)}){check(!zuno_recent::decode(bad,paths)&&paths.empty(),"malformed metadata fails closed");}
  auto fresh=[&](const std::string&n){auto q=p/n;fs::create_directory(q);return q;};auto q=fresh("main");for(int i=0;i<12;++i){char n[30];snprintf(n,sizeof n,"doc-%02d.txt",i);put(q/n,"BODY_"+std::to_string(i));}
  {
   Desktop d(q.c_str());check(d.recent_count()==0&&!fs::exists(q/".recent-files"),"loading empty history makes no disk changes");d.key(KEY_F9,"",false);check(d.page==8,"F9 opens Recent");d.click(160,16,1024,768);d.click(200,116,1024,768);check(d.page==8,"File menu opens Recent");
   open_named(d,"doc-00.txt");check(d.recent_count()==1&&d.recent_path(0)=="doc-00.txt","successful preview records its relative path");struct stat st{};stat((q/".recent-files").c_str(),&st);check((st.st_mode&0777)==0600&&st.st_uid==getuid(),"history metadata is private and caller owned");check(get(q/".recent-files").find("BODY_")==std::string::npos,"document contents are absent from metadata");
   open_named(d,"doc-00.txt");check(d.recent_count()==1,"repeated opens are deduplicated");
   d.name="draft-name";d.editor="unsaved draft";auto previous_query=d.query;d.key(KEY_F9,"",false);d.key(KEY_ENTER,"",false);check(d.page==8&&d.recent_preview()=="BODY_0"&&d.editor=="unsaved draft"&&d.name=="draft-name"&&d.query==previous_query,"recent preview preserves current Files draft and location");
   for(int i=0;i<12;++i){char n[30];snprintf(n,sizeof n,"doc-%02d.txt",i);open_named(d,n);}check(d.recent_count()==8&&d.recent_path(0)=="doc-11.txt"&&d.recent_path(7)=="doc-04.txt","history retains eight most recent paths in order");
   {Desktop loaded(q.c_str());check(loaded.recent_count()==8&&loaded.recent_path(0)=="doc-11.txt","history survives desktop reconstruction");}
   int before=fds();for(int i=0;i<30;++i){d.key(KEY_F9,"",false);d.key(KEY_ENTER,"",false);}check(fds()==before,"reopening does not leak directory or file descriptors");
   d.click(100,628,1024,768);check(d.recent_count()==0&&d.recent_preview().empty()&&get(q/"doc-11.txt")=="BODY_11","Clear recent list preserves documents and clears preview");{Desktop loaded(q.c_str());check(loaded.recent_count()==0,"clear persists across reconstruction");}
   int leftover=0;for(const auto&e:fs::directory_iterator(q)){if(e.path().filename().string().starts_with(".zuno-pref-")){++leftover;}}check(leftover==0,"history writes leave no temporary state files");
  }
  {
   auto n=fresh("nested-case");fs::create_directory(n/"folder");put(n/"folder/Caf\xc3\xa9.txt","UTF8 preview");Desktop d(n.c_str());open_named(d,"folder");open_named(d,"Caf\xc3\xa9.txt");check(d.recent_count()==1&&d.recent_path(0)=="folder/Caf\xc3\xa9.txt","nested opens store root-relative UTF-8 paths");d.key(KEY_F9,"",false);d.key(KEY_ENTER,"",false);check(d.recent_preview()=="UTF8 preview"&&d.folder_depth()==1,"recent nested preview keeps current folder capability");
   d.key(KEY_1,"",true);d.key(KEY_BACKSPACE,"",false);d.key(KEY_HOME,"",false);d.key(KEY_F2,"",false);d.name="renamed-folder";d.key(KEY_R,"",true);check(d.recent_path(0)=="renamed-folder/Caf\xc3\xa9.txt","directory rename updates descendant recent paths");
   d.key(KEY_ESC,"",false);d.key(KEY_DELETE,"",false);check(d.recent_count()==0&&!fs::exists(n/"renamed-folder"),"directory Trash prunes descendant history");d.key(KEY_Z,"",true);check(fs::exists(n/"renamed-folder/Caf\xc3\xa9.txt")&&d.recent_count()==0,"Trash undo restores documents without inventing opens");
  }
  {
   auto n=fresh("rename");put(n/"old.txt","original");Desktop d(n.c_str());open_named(d,"old.txt");d.name="new.txt";d.key(KEY_R,"",true);check(d.recent_count()==1&&d.recent_path(0)=="new.txt","file rename updates the existing recent path");d.key(KEY_F9,"",false);d.key(KEY_ENTER,"",false);check(d.recent_preview()=="original","renamed recent path previews the same bytes");
   d.key(KEY_1,"",true);d.name=".recent-files";d.editor="overwrite";d.key(KEY_S,"",true);check(d.status.starts_with("Operation rejected"),"file creation cannot target internal hidden metadata");
  }
  auto outside=fresh("outside");put(outside/"secret.txt","PRIVATE_OUTSIDE");
  for(int kind=0;kind<5;++kind){
   auto n=fresh("unsafe-target-"+std::to_string(kind));std::string path="target";
   if(kind==0){fs::create_symlink(outside/"secret.txt",n/"target");}
   if(kind==1){fs::create_directory_symlink(outside,n/"target");path="target/secret.txt";}
   if(kind==2){mkfifo((n/"target").c_str(),0600);}
   if(kind==3){fs::create_directory(n/"target");}
   seed(n,{path});Desktop d(n.c_str());d.editor="draft";d.key(KEY_F9,"",false);alarm(3);d.key(KEY_ENTER,"",false);alarm(0);check(d.recent_count()==0&&d.recent_preview().empty()&&d.editor=="draft"&&d.folder_depth()==0,"unsafe or missing target pruned without external reads or draft changes");
  }
  {
   auto n=fresh("metadata-symlink");put(n/"note.txt","note");put(outside/"state","keep");fs::create_symlink(outside/"state",n/".recent-files");Desktop d(n.c_str());open_named(d,"note.txt");check(d.editor=="note"&&d.recent_count()==0&&get(outside/"state")=="keep"&&fs::is_symlink(n/".recent-files"),"symlink metadata refuses writes while normal preview still works");
  }
  {
   auto n=fresh("metadata-fifo");put(n/"note.txt","note");mkfifo((n/".recent-files").c_str(),0600);alarm(3);Desktop d(n.c_str());alarm(0);open_named(d,"note.txt");check(d.editor=="note"&&d.recent_count()==0&&fs::is_fifo(n/".recent-files"),"FIFO metadata cannot block startup or normal previews");
  }
  {
   auto n=fresh("metadata-blocked");put(n/"note.txt","note");seed(n,{"note.txt"});Desktop d(n.c_str());fs::remove(n/".recent-files");fs::create_directory(n/".recent-files");d.key(KEY_F9,"",false);d.click(100,628,1024,768);check(d.recent_count()==1&&get(n/"note.txt")=="note","failed clear retains history and file contents");
  }
  {
   auto n=fresh("oversized");put(n/"note.txt","note");put(n/".recent-files",std::string(zuno_recent::max_bytes+1,'x'));Desktop d(n.c_str());check(d.recent_count()==0,"oversized metadata ignored before allocation");open_named(d,"note.txt");check(d.recent_count()==1&&get(n/".recent-files").size()<zuno_recent::max_bytes,"valid open recovers malformed regular metadata");
  }
  {
   auto n=fresh("prefix");fs::create_directory(n/"a");fs::create_directory(n/"a-more");put(n/"a/x","x");put(n/"a-more/y","y");seed(n,{"a/x","a-more/y"});Desktop d(n.c_str());d.key(KEY_1,"",true);d.key(KEY_HOME,"",false);d.key(KEY_F2,"",false);d.name="b";d.key(KEY_R,"",true);check(d.recent_path(0)=="b/x"&&d.recent_path(1)=="a-more/y","rename matches path components rather than string prefixes");
  }
  {
   Desktop d(q.c_str());open_named(d,"doc-00.txt");d.key(KEY_F9,"",false);cairo_surface_t*logo=cairo_image_surface_create(CAIRO_FORMAT_ARGB32,8,8);cairo_surface_t*s=cairo_image_surface_create(CAIRO_FORMAT_ARGB32,1024,768);cairo_t*c=cairo_create(s);d.draw(c,1024,768,logo);check(cairo_status(c)==CAIRO_STATUS_SUCCESS,"Recent list renders in dark mode");d.key(KEY_F7,"",false);d.key(KEY_L,"",false);d.key(KEY_F9,"",false);d.key(KEY_ENTER,"",false);d.draw(c,1024,768,logo);check(cairo_status(c)==CAIRO_STATUS_SUCCESS,"Recent preview renders in light mode");cairo_destroy(c);cairo_surface_destroy(s);cairo_surface_destroy(logo);
  }
  std::cout<<"M104_RECENT_VERIFIED checks="<<checks<<'\n';fs::remove_all(p);return 0;
 }catch(const std::exception&e){std::cerr<<"M104_FAIL "<<e.what()<<'\n';fs::remove_all(p);return 1;}
}
