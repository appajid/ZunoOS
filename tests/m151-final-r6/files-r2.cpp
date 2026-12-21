#include "desktop.hpp"
#include <linux/input-event-codes.h>
#include <filesystem>
#include <fstream>
#include <stdexcept>
#include <iostream>
#include <unistd.h>
#include <sys/stat.h>
namespace fs=std::filesystem;
static int checks;
static void check(bool yes,const char* name){if(!yes)throw std::runtime_error(name);++checks;std::cout<<"M10_FS_PASS "<<name<<'\n';}
static std::string read(const fs::path&p){std::ifstream f(p,std::ios::binary);return {std::istreambuf_iterator<char>(f),{}};}
int main(){char pattern[]="/tmp/zuno-m10-files-XXXXXX";char*root=mkdtemp(pattern);if(!root)return 2;fs::path p=root;
 try{
 for(int i=0;i<90;++i){char n[20];snprintf(n,sizeof n,"entry-%03d.txt",i);std::ofstream(p/n)<<"original";}
 std::ofstream(p/".hidden")<<"private";fs::create_symlink("/etc/passwd",p/"symlink");
 {
 Desktop d(root);d.key(KEY_1,"",true);d.key(KEY_END,"",false);check(d.selection==89,"all 90 entries reachable; hidden and symlink entries excluded");d.key(KEY_PAGEUP,"",false);check(d.selection==77,"page up moves a full page");
 d.key(KEY_HOME,"",false);d.key(KEY_ENTER,"",false);check(d.editor=="original","keyboard opens selected note");d.name="copy.txt";d.editor="Caf\xc3\xa9 \xe6\x97\xa5\xe6\x9c\xac\xe8\xaa\x9e\n";d.key(KEY_S,"",true);check(read(p/"copy.txt")==d.editor,"save preserves UTF-8 bytes");struct stat st{};stat((p/"copy.txt").c_str(),&st);check((st.st_mode&0777)==0600,"new note mode is private");
 std::string saved=d.editor;d.key(KEY_1,"",true);d.key(KEY_HOME,"",false);d.key(KEY_ENTER,"",false);check(d.editor==saved,"reopened UTF-8 preview preserves original bytes");d.editor="must not overwrite";d.key(KEY_S,"",true);check(read(p/"copy.txt")!="must not overwrite","save refuses overwrite");d.name="../escape.txt";d.key(KEY_S,"",true);check(d.status.starts_with("Operation rejected"),"path traversal refused");
 d.key(KEY_1,"",true);d.key(KEY_END,"",false);d.key(KEY_ENTER,"",false);int before=d.selection;d.editor="must not overwrite selected note";d.key(KEY_S,"",true);check(d.selection==before&&before>12,"rejected save preserves selection beyond first page");check(read(p/"entry-089.txt")=="original","rejected save preserves selected note bytes");
 d.key(KEY_1,"",true);d.key(KEY_HOME,"",false);d.key(KEY_DELETE,"",false);check(!fs::exists(p/"copy.txt"),"keyboard Trash removes selected file");std::ofstream(p/"copy.txt")<<"collision";d.key(KEY_Z,"",true);check(read(p/"copy.txt")=="collision"&&d.status.starts_with("Restore unavailable"),"undo refuses destination collision");fs::remove(p/"copy.txt");d.key(KEY_Z,"",true);check(read(p/"copy.txt").starts_with("Caf"),"undo succeeds after collision removed");d.key(KEY_Z,"",true);check(d.status.starts_with("Restore unavailable"),"undo is consumed only once");
 d.key(KEY_F6,"",false);check(d.page==13&&!d.theme,"wallpaper shortcut opens library without changing saved dimming");d.key(KEY_F7,"",false);d.click(300,330,1024,768);check(d.theme,"explicit dimming selection applies before persistence check");d.key(KEY_2,"",true);check(d.launch_settings,"keyboard Settings entry");
 d.key(KEY_1,"",true);d.key(KEY_F2,"",false);check(d.field==0,"F2 focuses name");d.key(KEY_TAB,"",false);check(d.field==1,"Tab focuses text");d.key(KEY_TAB,"",false);check(d.field==-1,"Tab returns to file list");
 d.key(KEY_N,"",true);d.name="new-folder";d.key(KEY_G,"",true);check(fs::is_directory(p/"new-folder"),"keyboard creates folder");d.key(KEY_ESC,"",false);d.key(KEY_HOME,"",false);d.key(KEY_ENTER,"",false);d.name="nested.txt";d.editor="nested";d.key(KEY_S,"",true);check(read(p/"new-folder/nested.txt")=="nested","note inside folder");d.key(KEY_DELETE,"",false);check(!fs::exists(p/"new-folder/nested.txt"),"nested Trash");d.key(KEY_BACKSPACE,"",false);d.key(KEY_Z,"",true);check(read(p/"new-folder/nested.txt")=="nested","undo retains original directory across navigation");
 for(int i=0;i<20;++i){d.key(KEY_F6,"",false);}d.key(KEY_F8,"",false);check(d.page==6,"activity view reachable after bounded history overflow");
 cairo_surface_t*surface=cairo_image_surface_create(CAIRO_FORMAT_ARGB32,1024,768);cairo_t*c=cairo_create(surface);d.draw(c,1024,768,surface);check(cairo_status(c)==CAIRO_STATUS_SUCCESS,"activity renders");d.key(KEY_1,"",true);d.editor=std::string("invalid ")+char(0xff);d.draw(c,1024,768,surface);check(cairo_status(c)==CAIRO_STATUS_SUCCESS,"invalid UTF-8 sanitized for display");cairo_destroy(c);cairo_surface_destroy(surface);
 }
 {Desktop d(root);check(d.theme,"appearance survives Desktop reconstruction");}
 for(int i=90;i<600;++i){std::ofstream(p/("bulk-"+std::to_string(i)))<<"x";}
 {Desktop d(root);d.key(KEY_1,"",true);d.key(KEY_END,"",false);check(d.selection==511,"directory listing remains bounded at 512");}
 std::cout<<"M10_FILES_VERIFIED checks="<<checks<<'\n';fs::remove_all(p);return 0;
 }catch(const std::exception&e){std::cerr<<"M10_FILES_FAIL "<<e.what()<<'\n';fs::remove_all(p);return 1;}
}
