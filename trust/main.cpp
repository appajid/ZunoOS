// Qualification prototype; public trust is fixed in this read-only QA root.
#include <openssl/cms.h>
#include <openssl/buffer.h>
#include <openssl/pem.h>
#include <openssl/x509v3.h>
#include <openssl/evp.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <signal.h>
#include <fcntl.h>
#include <unistd.h>
#include <cerrno>
#include <ctime>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <string_view>
#include <vector>
#include <map>
#include <stdexcept>
#include <algorithm>
#include <array>
#include <filesystem>
#include <sstream>
#include <set>
#include <sys/file.h>
#ifndef TARGET_ARCH
#error TARGET_ARCH required
#endif
#ifdef ZUNO_MANAGED_ALPHA
#include "managed-alpha-pins.h"
#endif
static const std::string base="/usr/lib/zunoos/trust/update/";
struct Refusal:std::runtime_error{using runtime_error::runtime_error;};
static void require(bool b,const char* s){if(!b)throw Refusal(s);}
static std::string readfile(const std::string& p,size_t cap){
 int fd=open(p.c_str(),O_RDONLY|O_CLOEXEC|O_NOFOLLOW);require(fd>=0,"file-open");struct stat s{};require(!fstat(fd,&s)&&S_ISREG(s.st_mode)&&s.st_size>=0&&size_t(s.st_size)<=cap,"file-type-size");
 std::string out;char b[8192];ssize_t n;while((n=read(fd,b,sizeof b))>0){out.append(b,size_t(n));require(out.size()<=cap,"file-cap");}int r=close(fd);require(n==0&&r==0&&out.size()==size_t(s.st_size),"file-read");return out;
}
static std::string hash(const std::string& s){unsigned char d[32];unsigned int n=0;require(EVP_Digest(s.data(),s.size(),d,&n,EVP_sha256(),nullptr)==1&&n==32,"hash");char b[65];for(int i=0;i<32;i++)snprintf(b+2*i,3,"%02x",d[i]);return b;}
static bool version(const std::string& s){
 std::array<unsigned,3> n{};size_t p=0;
 for(size_t i=0;i<3;i++){size_t b=p;while(p<s.size()&&s[p]>='0'&&s[p]<='9')p++;if(p==b||p-b>6||(p-b>1&&s[b]=='0'))return false;n[i]=unsigned(std::stoul(s.substr(b,p-b)));if(i<2){if(p==s.size()||s[p++]!='.')return false;}}
 return p==s.size()&&n>=std::array<unsigned,3>{1,0,0};
}
static bool codesign(X509* c,bool leaf){
 EXTENDED_KEY_USAGE* e=static_cast<EXTENDED_KEY_USAGE*>(X509_get_ext_d2i(c,NID_ext_key_usage,nullptr,nullptr));bool ok=!leaf&&!e;
 if(e){for(int i=0;i<sk_ASN1_OBJECT_num(e);i++)if(OBJ_obj2nid(sk_ASN1_OBJECT_value(e,i))==NID_code_sign)ok=true;EXTENDED_KEY_USAGE_free(e);}
 if(leaf){ok=ok&&X509_check_ca(c)==0;uint32_t ku=X509_get_key_usage(c);ok=ok&&(ku==UINT32_MAX||(ku&KU_DIGITAL_SIGNATURE));}return ok;
}
#ifdef ZUNO_MANAGED_ALPHA
static std::string certificate_sha256(X509* cert) {
 unsigned char digest[EVP_MAX_MD_SIZE];
 unsigned int size=0;
 require(X509_digest(cert,EVP_sha256(),digest,&size)==1&&size==32,"certificate-digest");
 char text[65];
 for(unsigned int i=0;i<size;i++)snprintf(text+2*i,3,"%02x",digest[i]);
 return text;
}
static const ManagedAlphaPins& enrolled_pins(const std::string& trustbase) {
 if(trustbase==base)return managed_alpha_update;
 if(trustbase=="/usr/lib/zunoos/trust/rescue/")return managed_alpha_rescue;
 if(trustbase=="/usr/lib/zunoos/trust/bootstrap/")return managed_alpha_bootstrap;
 throw Refusal("unenrolled-trust-role");
}
#endif
static std::string cms(const std::string& doc,const std::string& sig,const std::string& /*profile*/,bool detached=true,const std::string& trustbase=base){
 std::string ca=readfile(trustbase+"ca.pem",65536),crl=readfile(trustbase+"crl.pem",262144);
 BIO* cb=BIO_new_mem_buf(ca.data(),int(ca.size()));X509* root=PEM_read_bio_X509(cb,nullptr,nullptr,nullptr);BIO_free(cb);require(root,"ca-parse");
#ifdef ZUNO_MANAGED_ALPHA
 const auto& pins=enrolled_pins(trustbase);
 require(certificate_sha256(root)==pins.ca,"managed-alpha-ca-pin");
#endif
 BIO* rb=BIO_new_mem_buf(crl.data(),int(crl.size()));X509_CRL* list=PEM_read_bio_X509_CRL(rb,nullptr,nullptr,nullptr);BIO_free(rb);require(list,"crl-parse");
 X509_STORE* store=X509_STORE_new();require(store&&X509_STORE_add_cert(store,root)==1&&X509_STORE_add_crl(store,list)==1,"store");X509_free(root);X509_CRL_free(list);
 require(X509_STORE_set_flags(store,X509_V_FLAG_CRL_CHECK|X509_V_FLAG_CRL_CHECK_ALL|X509_V_FLAG_X509_STRICT)==1,"store-flags");
 // CMS defaults to S/MIME. Chain/time/CRL verification stays mandatory; the
 // explicit leaf AND issuer codeSigning checks below replace that purpose.
 require(X509_STORE_set_purpose(store,X509_PURPOSE_ANY)==1,"purpose-init");
 const unsigned char* ptr=reinterpret_cast<const unsigned char*>(sig.data());const unsigned char* end=ptr+sig.size();CMS_ContentInfo* c=d2i_CMS_ContentInfo(nullptr,&ptr,long(sig.size()));require(c&&ptr==end&&CMS_is_detached(c)==(detached?1:0),"cms-format-detached");
 BIO* content=detached?BIO_new_mem_buf(doc.data(),int(doc.size())):nullptr;BIO* sink=BIO_new(BIO_s_mem());int verified=CMS_verify(c,nullptr,store,content,sink,CMS_BINARY);BIO_free(content);BUF_MEM* mem=nullptr;BIO_get_mem_ptr(sink,&mem);require(mem&&mem->length<=65536,"cms-content-cap");std::string authenticated(mem->data,mem->length);BIO_free(sink);X509_STORE_free(store);require(verified==1,"cms-chain-signature-time-crl");
 STACK_OF(CMS_SignerInfo)* infos=CMS_get0_SignerInfos(c);require(infos&&sk_CMS_SignerInfo_num(infos)==1,"cms-signer-count");
 X509_ALGOR* digest=nullptr;CMS_SignerInfo_get0_algs(sk_CMS_SignerInfo_value(infos,0),nullptr,nullptr,&digest,nullptr);const ASN1_OBJECT* obj=nullptr;X509_ALGOR_get0(&obj,nullptr,nullptr,digest);require(obj&&OBJ_obj2nid(obj)==NID_sha256,"cms-digest");
 STACK_OF(X509)* signers=CMS_get0_signers(c);require(signers&&sk_X509_num(signers)==1,"cms-signers");X509* leaf=sk_X509_value(signers,0);require(codesign(leaf,true),"cms-leaf-purpose");EVP_PKEY* key=X509_get0_pubkey(leaf);require(key&&EVP_PKEY_is_a(key,"RSA")&&EVP_PKEY_get_bits(key)>=4096,"cms-key-strength");sk_X509_free(signers);
#ifdef ZUNO_MANAGED_ALPHA
 require(certificate_sha256(leaf)==pins.leaf,"managed-alpha-leaf-pin");
#endif
 STACK_OF(X509)* certs=CMS_get1_certs(c);require(certs&&sk_X509_num(certs)<=8,"cms-cert-cap");for(int i=0;i<sk_X509_num(certs);i++){X509* cert=sk_X509_value(certs,i);if(X509_check_ca(cert)>0)require(codesign(cert,false),"cms-issuer-purpose");}sk_X509_pop_free(certs,X509_free);CMS_ContentInfo_free(c);return authenticated;
}

static std::string run(const std::string& exe,const std::vector<std::string>& args){
 int f[2];require(pipe(f)==0,"pipe");pid_t pid=fork();require(pid>=0,"fork");
 if(pid==0){dup2(f[1],STDOUT_FILENO);close(f[0]);close(f[1]);std::vector<char*> v;v.push_back(const_cast<char*>(exe.c_str()));for(const auto& a:args)v.push_back(const_cast<char*>(a.c_str()));v.push_back(nullptr);execv(exe.c_str(),v.data());_exit(127);}
 close(f[1]);std::string out;char b[4096];ssize_t n;while((n=read(f[0],b,sizeof b))>0){out.append(b,size_t(n));if(out.size()>65536){close(f[0]);kill(pid,SIGKILL);waitpid(pid,nullptr,0);throw Refusal("child-output-cap");}}close(f[0]);int st=0;require(n==0&&waitpid(pid,&st,0)==pid&&WIFEXITED(st)&&WEXITSTATUS(st)==0,"child-verification");return out;
}
static std::map<std::string,std::string> manifest(const std::string& text){
 std::istringstream lines(text);std::string line,section;std::map<std::string,std::string> fields;std::set<std::string> sections;
 while(std::getline(lines,line)){
  if(line.empty()){continue;}
  require(std::all_of(line.begin(),line.end(),[](unsigned char c){return c>=32&&c<=126&&c!='\\';}),"manifest-characters");
  if(line.front()=='['){require(line.back()==']',"manifest-section");section=line.substr(1,line.size()-2);require(sections.insert(section).second,"manifest-duplicate-section");continue;}
  size_t pos=line.find('=');require(pos!=std::string::npos&&!section.empty()&&pos>0,"manifest-entry");require(fields.emplace(section+"."+line.substr(0,pos),line.substr(pos+1)).second,"manifest-duplicate-key");
 }
 const std::set<std::string> allowed={"update.compatible","update.version","bundle.format","bundle.verity-hash","bundle.verity-salt","bundle.verity-size","image.rootfs.sha256","image.rootfs.size","image.rootfs.filename"};
 require(sections==std::set<std::string>{"update","bundle","image.rootfs"}&&fields.size()==allowed.size(),"manifest-field-set-hooks");for(const auto& k:allowed)require(fields.count(k),"manifest-field-set");return fields;
}
static uint64_t number(const std::string& s){require(!s.empty()&&s.size()<=12&&std::all_of(s.begin(),s.end(),[](char c){return c>='0'&&c<='9';})&&(s.size()==1||s[0]!='0'),"manifest-number");return std::stoull(s);}
static bool hex64(const std::string& s){return s.size()==64&&std::all_of(s.begin(),s.end(),[](char c){return (c>='0'&&c<='9')||(c>='a'&&c<='f');});}
#ifdef ZUNO_CA_REPLACEMENT
static const std::string bootstrap_base="/usr/lib/zunoos/trust/bootstrap/";

static std::string replacement_prefix(std::string_view role, const std::string& current_policy) {
 const auto next=readfile(bootstrap_base+"next-policy.sha256",65);
 require(next.size()==65&&next.back()=='\n'&&hex64(next.substr(0,64)),"bootstrap-policy-pin");
 const auto current=readfile(current_policy+"ca.pem",65536)+readfile(current_policy+"crl.pem",262144);
 return "ZUNO_CA_REPLACEMENT_V1\narch=" TARGET_ARCH "\nrole="+std::string(role)
        +"\nfrom-policy="+hash(current)+"\nto-policy="+next;
}

static std::string bootstrap_authorization(const std::string& path) {
 require(time(nullptr)>=1767225600,"unusable-clock");
 return cms("",readfile(path,65536),"fresh",false,bootstrap_base);
}

#ifndef ZUNO_RESCUE_VERIFIER
static void authorize_update_replacement(const std::string& signed_manifest) {
 const auto expected=replacement_prefix("update-ca",base)+"manifest-sha256="+hash(signed_manifest)+"\n";
 const auto approved=bootstrap_authorization("/state/inbox/ca-replacement.cms");
 require(approved==expected,"bootstrap-binding");
 printf("ZUNO_TRUST BOOTSTRAP_UPDATE_AUTHORIZED manifest_sha256=%s\n",hash(signed_manifest).c_str());
}
#else
static void authorize_rescue_replacement(const std::string& signature_path, const std::string& media_size) {
 require(number(media_size)>0&&number(media_size)<=4ULL*1024*1024*1024,"rescue-media-size");
 const auto prefix=replacement_prefix("rescue-media","/usr/lib/zunoos/trust/rescue/")
                   +"media-bytes="+media_size+"\nmedia-sha256=";
 const auto approved=bootstrap_authorization(signature_path);
 require(approved.starts_with(prefix)&&approved.size()==prefix.size()+65&&approved.back()=='\n',
         "bootstrap-binding");
 const auto digest=approved.substr(prefix.size(),64);
 require(hex64(digest),"bootstrap-media-digest");
 puts(digest.c_str());
}
#endif
#endif
struct FD{int fd;explicit FD(int f):fd(f){require(fd>=0,"file-open");}~FD(){close(fd);}};
static std::string at(int fd,off_t offset,size_t count){std::string s(count,'\0');size_t n=0;while(n<count){ssize_t r=pread(fd,s.data()+n,count-n,offset+off_t(n));require(r>0,"file-read");n+=size_t(r);}return s;}
static void verify(){
 require(geteuid()==0,"root-required");const std::string file="/state/rauc/local-candidate.raucb";
 struct stat parent{};require(lstat("/state/rauc",&parent)==0&&S_ISDIR(parent.st_mode)&&parent.st_uid==0&&(parent.st_mode&0022)==0,"staging-parent");
 FD lock(open("/state/rauc/trust-verification.lock",O_WRONLY|O_CREAT|O_CLOEXEC|O_NOFOLLOW,0600));require(flock(lock.fd,LOCK_EX|LOCK_NB)==0,"verification-busy");
 FD fd(open(file.c_str(),O_RDONLY|O_CLOEXEC|O_NOFOLLOW));struct stat st{};require(fstat(fd.fd,&st)==0&&S_ISREG(st.st_mode)&&st.st_uid==0&&st.st_nlink==1&&(st.st_mode&0777)==0600&&st.st_size>8&&uint64_t(st.st_size)<=512ULL*1024*1024,"staged-file");
 require(time(nullptr)>=1767225600,"unusable-clock");std::string tail=at(fd.fd,st.st_size-8,8);uint64_t n=0;for(unsigned char c:tail)n=(n<<8)|c;require(n>0&&n<=65536&&n<=uint64_t(st.st_size)-8,"signature-cap");
 std::string signed_text=cms("",at(fd.fd,st.st_size-8-off_t(n),size_t(n)),"fresh",false);auto m=manifest(signed_text);
#if defined(ZUNO_CA_REPLACEMENT) && !defined(ZUNO_RESCUE_VERIFIER)
 authorize_update_replacement(signed_text);
#endif
#ifdef ZUNO_MANAGED_ALPHA
 constexpr std::string_view compatible="zunoos-managed-alpha-" TARGET_ARCH "-update";
#else
 constexpr std::string_view compatible="zunoos-c1-" TARGET_ARCH "-qualification-update";
#endif
 require(m.at("update.compatible")==compatible,"architecture-domain-role");require(version(m.at("update.version")),"version-floor");require(m.at("bundle.format")=="verity"&&m.at("image.rootfs.filename")=="rootfs.squashfs","bundle-kind-hooks");
 require(hex64(m.at("bundle.verity-hash"))&&hex64(m.at("bundle.verity-salt"))&&hex64(m.at("image.rootfs.sha256")),"manifest-hashes");uint64_t combined=uint64_t(st.st_size)-8-n,tree=number(m.at("bundle.verity-size")),image=number(m.at("image.rootfs.size"));require(combined%4096==0&&tree>0&&tree%4096==0&&tree<combined&&image>0&&image<=512ULL*1024*1024,"verity-layout");uint64_t data=combined-tree;require(data%4096==0,"verity-data-size");
 run("/usr/bin/rauc",{"-c","/etc/rauc/system.conf","info",file});
 run("/usr/sbin/veritysetup",{"verify","--no-superblock","--hash-offset",std::to_string(data),"--data-blocks",std::to_string(data/4096),"--data-block-size","4096","--hash-block-size","4096","--hash","sha256","--salt",m.at("bundle.verity-salt"),file,file,m.at("bundle.verity-hash")});
 struct stat after{},named{};require(fstat(fd.fd,&after)==0&&lstat(file.c_str(),&named)==0&&after.st_dev==st.st_dev&&after.st_ino==st.st_ino&&after.st_size==st.st_size&&after.st_mtim.tv_sec==st.st_mtim.tv_sec&&after.st_mtim.tv_nsec==st.st_mtim.tv_nsec&&after.st_ctim.tv_sec==st.st_ctim.tv_sec&&after.st_ctim.tv_nsec==st.st_ctim.tv_nsec&&named.st_ino==st.st_ino&&named.st_dev==st.st_dev,"staged-file-changed");
 printf("ZUNO_TRUST VERIFIED manifest_sha256=%s payload_verity=1\n",hash(signed_text).c_str());
}
#ifdef ZUNO_RESCUE_VERIFIER
static void verify_rescue_pin(const std::string& signature_path) {
 require(time(nullptr)>=1767225600,"unusable-clock");
 const std::string pin=readfile("/etc/zunoos/install-source.pin",128);
 constexpr std::string_view prefix=TARGET_ARCH " ";
 require(pin.starts_with(prefix)&&pin.size()==prefix.size()+65&&pin.back()=='\n'
         &&hex64(pin.substr(prefix.size(),64)),"rescue-pin-format");
 const std::string doc="ZUNO_RESCUE_PIN_V1\n"+pin;
 const std::string signature=readfile(signature_path,65536);
 require(cms(doc,signature,"fresh",true,"/usr/lib/zunoos/trust/rescue/")==doc,
         "rescue-pin-content");
 printf("ZUNO_TRUST RESCUE_PIN_VERIFIED arch=%s sha256=%s\n",TARGET_ARCH,hash(doc).c_str());
}
#endif

int main(int argc,char** argv) {
 try {
#ifdef ZUNO_RESCUE_VERIFIER
#ifdef ZUNO_CA_REPLACEMENT
  if(argc==4&&std::string_view(argv[1])=="verify-rescue-replacement") {
   authorize_rescue_replacement(argv[2],argv[3]);
   return 0;
  }
#endif
  require(argc==2||argc==3,"arguments");
  require(std::string_view(argv[1])=="verify-rescue-pin","arguments");
  verify_rescue_pin(argc==3?argv[2]:"/etc/zunoos/install-source.pin.cms");
#else
  require(argc==2&&std::string_view(argv[1])=="verify-staged","arguments");
  verify();
#endif
  return 0;
 } catch(const Refusal& error){
  fprintf(stderr,"ZUNO_TRUST REFUSED %s\n",error.what());
  return 2;
 } catch(const std::exception& error){
  fprintf(stderr,"ZUNO_TRUST INFRASTRUCTURE %s\n",error.what());
  return 3;
 }
}
