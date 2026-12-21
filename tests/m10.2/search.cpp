#include "desktop.hpp"
#include <linux/input-event-codes.h>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <unistd.h>
namespace fs=std::filesystem;
static int checks;
static void check(bool b,const char*s){if(!b)throw std::runtime_error(s);++checks;std::cout<<"M102_PASS "<<s<<'\n';}
static void search(Desktop&d,const std::string&q){d.key(KEY_F,"",true);d.key(KEY_ESC,"",false);d.key(KEY_F,"",true);d.key(0,q,false);}
int main(){char pattern[]="/tmp/zuno-m102-XXXXXX";auto root=mkdtemp(pattern);if(!root)return 2;fs::path p=root;
try{
 std::ofstream(p/"Alpha.txt")<<"alpha";std::ofstream(p/"beta.txt")<<"beta";std::ofstream(p/"Caf\xc3\xa9.txt")<<"utf8";std::ofstream(p/".private")<<"hidden";fs::create_symlink("/etc/passwd",p/"Alpha-link");fs::create_directory(p/"folder");std::ofstream(p/"folder/inside.txt")<<"inside";
 Desktop d(root);d.key(KEY_1,"",true);check(d.visible_count()==4,"regular visible files and folder only");
 search(d,"ALPHA");check(d.visible_count()==1&&d.query=="ALPHA","ASCII case insensitive filename search");check(d.name=="Alpha.txt","filtered selection synchronizes the name field");d.key(KEY_ENTER,"",false);d.key(KEY_ENTER,"",false);check(d.editor=="alpha","filtered Enter opens the actual matching file");
 search(d,"absent");check(d.visible_count()==0,"no match has an empty list");d.key(KEY_DELETE,"\x7f",false);check(d.query=="absent","Delete control input cannot enter the search query");d.key(KEY_S,"",true);d.key(KEY_R,"",true);d.key(KEY_G,"",true);d.key(KEY_DELETE,"",false);check(fs::exists(p/"Alpha.txt")&&!fs::exists(p/"New folder"),"search focus suppresses destructive and save shortcuts");d.key(KEY_ENTER,"",false);d.key(KEY_DELETE,"",false);check(fs::exists(p/"Alpha.txt"),"empty filtered selection cannot delete an old entry");
 d.key(KEY_F,"",true);d.key(KEY_ESC,"",false);check(d.query.empty()&&d.visible_count()==4&&d.field==-1,"Escape clears the filter and restores list focus");
 search(d,"Caf\xc3\xa9");check(d.visible_count()==1,"UTF-8 exact-byte matching");d.key(KEY_BACKSPACE,"",false);check(d.query=="Caf","Backspace removes one complete UTF-8 character");
 search(d,std::string(64,'x'));d.key(0,"y",false);check(d.query.size()==64,"query is bounded to 64 bytes");d.key(KEY_BACKSPACE,"",false);d.key(0,"\xc3\xa9",false);check(d.query.size()==63,"query cap does not split a multibyte input");
 search(d,"private");check(d.visible_count()==0,"hidden names remain excluded under search");search(d,"link");check(d.visible_count()==0,"symlinks remain excluded under search");search(d,"../Alpha");check(d.visible_count()==0,"query is a name filter, never a path traversal");
 search(d,"folder");d.key(KEY_ENTER,"",false);d.key(KEY_ENTER,"",false);check(d.folder_depth()==1&&d.query.empty()&&d.visible_count()==1,"entering a folder clears the old filter and updates the path");search(d,"inside");d.key(KEY_ENTER,"",false);d.key(KEY_BACKSPACE,"",false);check(d.folder_depth()==0&&d.query.empty()&&d.visible_count()==4,"going up clears a child filter and returns to parent");
 search(d,"Alpha");d.key(KEY_ENTER,"",false);d.key(KEY_F2,"",false);d.name="renamed.txt";d.key(KEY_R,"",true);check(fs::exists(p/"renamed.txt")&&d.query.empty(),"successful rename clears a now-stale filter");
 search(d,"beta");d.key(KEY_ENTER,"",false);d.key(KEY_DELETE,"",false);check(!fs::exists(p/"beta.txt")&&d.visible_count()==0,"Trash acts on the filtered target only");d.key(KEY_Z,"",true);check(fs::exists(p/"beta.txt")&&d.query.empty(),"Trash undo clears the filter and restores the file");
 search(d,"renamed");d.click(970,104,1024,768);check(d.query.empty()&&d.visible_count()==4,"pointer clear button restores all visible entries");
 cairo_surface_t*s=cairo_image_surface_create(CAIRO_FORMAT_ARGB32,1024,768);cairo_t*c=cairo_create(s);search(d,std::string(64,'w'));d.draw(c,1024,768,s);check(cairo_status(c)==CAIRO_STATUS_SUCCESS,"long search text is clipped and renders safely");cairo_destroy(c);cairo_surface_destroy(s);
 for(int i=0;i<600;++i){std::ofstream(p/("bulk-"+std::to_string(i)))<<"x";}
 std::ofstream(p/"zz-last-needle.txt")<<"needle";
 search(d,"zz-last-needle");check(d.visible_count()==1,"matching occurs before the 512-result cap");check(d.status=="Ready","a narrow search clears a stale result-cap warning");d.key(KEY_ENTER,"",false);d.key(KEY_ENTER,"",false);check(d.editor=="needle","late matching entry opens correctly");search(d,"");check(d.visible_count()==512,"unfiltered result count remains bounded");
 fs::path nested=p/"deep";fs::create_directory(nested);for(int i=0;i<33;++i){nested/="n";fs::create_directory(nested);}
 {Desktop deep((p/"deep").c_str());deep.key(KEY_1,"",true);for(int i=0;i<33;++i)deep.key(KEY_ENTER,"",false);check(deep.folder_depth()==32&&deep.status=="Folder depth limit (32)","folder capabilities are bounded at 32 levels");}
 std::cout<<"M102_SEARCH_VERIFIED checks="<<checks<<'\n';fs::remove_all(p);return 0;
}catch(const std::exception&e){std::cerr<<"M102_FAIL "<<e.what()<<'\n';fs::remove_all(p);return 1;}}
