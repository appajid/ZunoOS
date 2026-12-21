// Qualification prototype; public trust is fixed in this read-only QA root.
#include <openssl/cms.h>
#include <openssl/pem.h>
#include <openssl/x509v3.h>
#include <openssl/evp.h>
#include <json-glib/json-glib.h>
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
#include <vector>
#include <map>
#include <stdexcept>
#include <algorithm>
#include <array>
#include <filesystem>
#ifndef TARGET_ARCH
#error TARGET_ARCH required
#endif
static const std::string base="/usr/lib/zunoos/a332/",inbox="/state/inbox/";
struct Refusal:std::runtime_error{using runtime_error::runtime_error;};
static void require(bool b,const char* s){if(!b)throw Refusal(s);}
static std::string readfile(const std::string& p,size_t cap){
 int fd=open(p.c_str(),O_RDONLY|O_CLOEXEC|O_NOFOLLOW);require(fd>=0,"file-open");struct stat s{};require(!fstat(fd,&s)&&S_ISREG(s.st_mode)&&s.st_size>=0&&size_t(s.st_size)<=cap,"file-type-size");
 std::string out;char b[8192];ssize_t n;while((n=read(fd,b,sizeof b))>0){out.append(b,size_t(n));require(out.size()<=cap,"file-cap");}int r=close(fd);require(n==0&&r==0&&out.size()==size_t(s.st_size),"file-read");return out;
}
static std::string hash(const std::string& s){unsigned char d[32];unsigned int n=0;require(EVP_Digest(s.data(),s.size(),d,&n,EVP_sha256(),nullptr)==1&&n==32,"hash");char b[65];for(int i=0;i<32;i++)snprintf(b+2*i,3,"%02x",d[i]);return b;}
static std::string trim(std::string s){while(!s.empty()&&(s.back()=='\n'||s.back()=='\r'))s.pop_back();return s;}
static bool name(const std::string& s){return !s.empty()&&s.size()<64&&std::all_of(s.begin(),s.end(),[](unsigned char c){return (c>='a'&&c<='z')||(c>='0'&&c<='9')||c=='-';});}
static bool version(const std::string& s){
 std::array<unsigned,3> n{};size_t p=0;
 for(size_t i=0;i<3;i++){size_t b=p;while(p<s.size()&&s[p]>='0'&&s[p]<='9')p++;if(p==b||p-b>6||(p-b>1&&s[b]=='0'))return false;n[i]=unsigned(std::stoul(s.substr(b,p-b)));if(i<2){if(p==s.size()||s[p++]!='.')return false;}}
 return p==s.size()&&n>=std::array<unsigned,3>{1,0,0};
}
struct Value{std::string text;bool quoted;};
static std::map<std::string,Value> flat(const std::string& s){
 size_t i=0;auto ws=[&](){while(i<s.size()&&(s[i]==' '||s[i]=='\n'||s[i]=='\r'||s[i]=='\t'))i++;};
 auto str=[&](){require(i<s.size()&&s[i++]=='"',"json-string");std::string v;while(i<s.size()&&s[i]!='"'){unsigned char c=s[i++];require(c>=32&&c<127&&c!='\\',"json-escape-control");v+=char(c);}require(i<s.size()&&s[i++]=='"',"json-string-end");return v;};
 ws();require(i<s.size()&&s[i++]=='{',"json-object");std::map<std::string,Value> m;ws();require(i<s.size()&&s[i]!='}',"json-empty");
 for(;;){ws();std::string k=str();ws();require(i<s.size()&&s[i++]==':',"json-colon");ws();Value v;
  if(i<s.size()&&s[i]=='"'){v.text=str();v.quoted=true;}else{v.quoted=false;size_t st=i;while(i<s.size()&&s[i]>='0'&&s[i]<='9')i++;require(i>st,"json-number");v.text=s.substr(st,i-st);require(v.text.size()==1||v.text[0]!='0',"json-number-leading-zero");}
  require(m.emplace(k,v).second,"json-duplicate");ws();require(i<s.size(),"json-end");char c=s[i++];if(c=='}')break;require(c==',',"json-comma");}
 ws();require(i==s.size(),"json-trailing");return m;
}
static bool codesign(X509* c,bool leaf){
 EXTENDED_KEY_USAGE* e=static_cast<EXTENDED_KEY_USAGE*>(X509_get_ext_d2i(c,NID_ext_key_usage,nullptr,nullptr));bool ok=!leaf&&!e;
 if(e){for(int i=0;i<sk_ASN1_OBJECT_num(e);i++)if(OBJ_obj2nid(sk_ASN1_OBJECT_value(e,i))==NID_code_sign)ok=true;EXTENDED_KEY_USAGE_free(e);}
 if(leaf){ok=ok&&X509_check_ca(c)==0;uint32_t ku=X509_get_key_usage(c);ok=ok&&(ku==UINT32_MAX||(ku&KU_DIGITAL_SIGNATURE));}return ok;
}
static void cms(const std::string& doc,const std::string& sig,const std::string& profile,bool detached=true,const std::string& trustbase=base){
 std::string ca=readfile(trustbase+"beta.ca.pem",65536),crl=readfile(trustbase+profile+".crl.pem",262144);
 BIO* cb=BIO_new_mem_buf(ca.data(),int(ca.size()));X509* root=PEM_read_bio_X509(cb,nullptr,nullptr,nullptr);BIO_free(cb);require(root,"ca-parse");
 BIO* rb=BIO_new_mem_buf(crl.data(),int(crl.size()));X509_CRL* list=PEM_read_bio_X509_CRL(rb,nullptr,nullptr,nullptr);BIO_free(rb);require(list,"crl-parse");
 X509_STORE* store=X509_STORE_new();require(store&&X509_STORE_add_cert(store,root)==1&&X509_STORE_add_crl(store,list)==1,"store");X509_free(root);X509_CRL_free(list);
 require(X509_STORE_set_flags(store,X509_V_FLAG_CRL_CHECK|X509_V_FLAG_CRL_CHECK_ALL|X509_V_FLAG_X509_STRICT)==1,"store-flags");
 // CMS defaults to S/MIME. Chain/time/CRL verification stays mandatory; the
 // explicit leaf AND issuer codeSigning checks below replace that purpose.
 require(X509_STORE_set_purpose(store,X509_PURPOSE_ANY)==1,"purpose-init");
 const unsigned char* ptr=reinterpret_cast<const unsigned char*>(sig.data());const unsigned char* end=ptr+sig.size();CMS_ContentInfo* c=d2i_CMS_ContentInfo(nullptr,&ptr,long(sig.size()));require(c&&ptr==end&&CMS_is_detached(c)==(detached?1:0),"cms-format-detached");
 BIO* content=detached?BIO_new_mem_buf(doc.data(),int(doc.size())):nullptr;BIO* sink=BIO_new(BIO_s_null());int verified=CMS_verify(c,nullptr,store,content,sink,CMS_BINARY);BIO_free(content);BIO_free(sink);X509_STORE_free(store);require(verified==1,"cms-chain-signature-time-crl");
 STACK_OF(CMS_SignerInfo)* infos=CMS_get0_SignerInfos(c);require(infos&&sk_CMS_SignerInfo_num(infos)==1,"cms-signer-count");
 X509_ALGOR* digest=nullptr;CMS_SignerInfo_get0_algs(sk_CMS_SignerInfo_value(infos,0),nullptr,nullptr,&digest,nullptr);const ASN1_OBJECT* obj=nullptr;X509_ALGOR_get0(&obj,nullptr,nullptr,digest);require(obj&&OBJ_obj2nid(obj)==NID_sha256,"cms-digest");
 STACK_OF(X509)* signers=CMS_get0_signers(c);require(signers&&sk_X509_num(signers)==1,"cms-signers");X509* leaf=sk_X509_value(signers,0);require(codesign(leaf,true),"cms-leaf-purpose");EVP_PKEY* key=X509_get0_pubkey(leaf);require(key&&EVP_PKEY_is_a(key,"RSA")&&EVP_PKEY_get_bits(key)>=4096,"cms-key-strength");sk_X509_free(signers);
 STACK_OF(X509)* certs=CMS_get1_certs(c);require(certs&&sk_X509_num(certs)<=8,"cms-cert-cap");for(int i=0;i<sk_X509_num(certs);i++){X509* cert=sk_X509_value(certs,i);if(X509_check_ca(cert)>0)require(codesign(cert,false),"cms-issuer-purpose");}sk_X509_pop_free(certs,X509_free);CMS_ContentInfo_free(c);
}
static void index(const std::string& caseid,const std::string& profile,const std::string& role="update"){
 std::string trustbase=role=="update"?base:"/usr/lib/zunoos/a333/roles/"+role+"/";std::string dir=inbox+"indexes/"+caseid+"/";std::string data=readfile(dir+"index.json",262144);cms(data,readfile(dir+"signature.der",262144),profile,true,trustbase);auto m=flat(data);
 std::vector<std::string> fields={"schema","arch","domain","role","version","artifact","name","sha256","bytes","source_sha256"};require(m.size()==fields.size(),"index-field-set");for(const auto& k:fields)require(m.count(k),"index-field-set");
 for(const auto& k:fields)require(m.at(k).quoted==(k!="schema"&&k!="bytes"),"index-field-type");
 require(m.at("schema").text=="1","index-schema");require(m.at("arch").text==TARGET_ARCH,"index-arch");require(m.at("domain").text==(role=="update"?"beta":"qualification-rotation")&&m.at("role").text==role,"index-domain-role");
 require(version(m.at("version").text),"index-version-floor");require(m.at("artifact").text==(role=="update"?"installer-template":role=="bootstrap"?"trust-policy":"rescue-template")&&m.at("name").text=="payload.bin","index-kind-path");
 require(m.at("source_sha256").text==trim(readfile(trustbase+"source.sha256",128)),"index-source-pin");
 std::string payload=readfile(dir+"payload.bin",1048576);require(m.at("bytes").text==std::to_string(payload.size()),"index-payload-size");require(m.at("sha256").text==hash(payload),"index-payload-hash");
}
static std::string runrauc(const std::vector<std::string>& args){
 int f[2];if(pipe(f))throw std::runtime_error("pipe");pid_t pid=fork();if(pid<0)throw std::runtime_error("fork");
 if(pid==0){dup2(f[1],STDOUT_FILENO);close(f[0]);close(f[1]);std::vector<char*> v;for(const auto& a:args)v.push_back(const_cast<char*>(a.c_str()));v.push_back(nullptr);execv("/usr/bin/rauc",v.data());_exit(127);}
 close(f[1]);std::string out;char b[4096];ssize_t n;while((n=read(f[0],b,sizeof b))>0){out.append(b,size_t(n));if(out.size()>262144){close(f[0]);kill(pid,SIGKILL);waitpid(pid,nullptr,0);throw Refusal("rauc-output-cap");}}close(f[0]);int st=0;require(waitpid(pid,&st,0)==pid&&WIFEXITED(st),"rauc-exit");if(WEXITSTATUS(st)==127)throw std::runtime_error("rauc-missing");require(WEXITSTATUS(st)==0,"rauc-verification");return out;
}
static const char* string_member(JsonObject* o,const char* name){
 require(json_object_has_member(o,name),"rauc-json-field");JsonNode* n=json_object_get_member(o,name);require(JSON_NODE_HOLDS_VALUE(n)&&json_node_get_value_type(n)==G_TYPE_STRING,"rauc-json-string");return json_node_get_string(n);
}
struct Scratch { std::string path;Scratch(){char t[]="/run/a332-verify-XXXXXX";require(mkdtemp(t),"scratch");path=t;}~Scratch(){std::error_code e;std::filesystem::remove_all(path,e);} };
static void bundle(const std::string& caseid,const std::string& profile){
 std::string file=inbox+"bundles/"+caseid+".raucb",cfg=base+"rauc-"+profile+".conf";
 std::string raw=readfile(file,2097152);require(raw.size()>=8,"bundle-tail");uint64_t n=0;for(size_t i=raw.size()-8;i<raw.size();i++)n=(n<<8)|static_cast<unsigned char>(raw[i]);require(n>0&&n<=65536&&n<=raw.size()-8,"bundle-signature-cap");cms("",raw.substr(raw.size()-8-size_t(n),size_t(n)),profile,false);Scratch scratch;file=scratch.path+"/verified.raucb";int staged=open(file.c_str(),O_WRONLY|O_CREAT|O_EXCL|O_CLOEXEC|O_NOFOLLOW,0600);require(staged>=0,"stage-create");size_t done=0;while(done<raw.size()){ssize_t w=write(staged,raw.data()+done,raw.size()-done);require(w>0,"stage-write");done+=size_t(w);}require(fsync(staged)==0&&close(staged)==0,"stage-sync");
 std::string out=runrauc({"rauc","-c",cfg,"info","--output-format=json-2",file});JsonParser* parser=json_parser_new();GError* e=nullptr;require(json_parser_load_from_data(parser,out.data(),gssize(out.size()),&e),"rauc-json");JsonNode* node=json_parser_get_root(parser);require(JSON_NODE_HOLDS_OBJECT(node),"rauc-json-object");JsonObject* o=json_node_get_object(node);
 require(json_object_get_size(o)==5&&json_object_has_member(o,"update")&&json_object_has_member(o,"images")&&json_object_has_member(o,"bundle")&&json_object_has_member(o,"meta")&&json_object_has_member(o,"manifest-hash"),"bundle-fields-hooks");
 JsonObject* update=json_object_get_object_member(o,"update");require(update,"bundle-update");std::string want="zunoos-a332-" TARGET_ARCH "-beta-update";require(want==string_member(update,"compatible"),"bundle-arch-domain-role");require(version(string_member(update,"version")),"bundle-version-floor");
 JsonArray* images=json_object_get_array_member(o,"images");require(images&&json_array_get_length(images)==1,"bundle-images");JsonObject* im=json_array_get_object_element(images,0);require(im&&json_object_get_size(im)==5,"bundle-image-fields");require(std::string(string_member(im,"slot-class"))=="rootfs"&&std::string(string_member(im,"filename"))=="rootfs.squashfs","bundle-image-path");
 JsonArray* hooks=json_object_get_array_member(im,"hooks");require(hooks&&json_array_get_length(hooks)==0,"bundle-hooks");std::string digest=string_member(im,"checksum");gint64 bytes=json_object_get_int_member(im,"size");require(bytes>0&&bytes<=1048576,"bundle-payload-cap");
 JsonObject* format=json_object_get_object_member(o,"bundle");require(format&&std::string(string_member(format,"format"))=="verity","bundle-format");
 runrauc({"rauc","-c",cfg,"extract",file,scratch.path+"/content"});std::string data=readfile(scratch.path+"/content/rootfs.squashfs",1048576);require(data.size()==size_t(bytes)&&hash(data)==digest,"bundle-payload-hash");
 g_object_unref(parser);
}
int main(int argc,char** argv){try{require(argc>=3&&argc<=4,"arguments");std::string mode=argv[1],id=argv[2],profile=argc==4?argv[3]:"fresh";require(name(id)&&(profile=="fresh"||profile=="stale"||profile=="missing"||profile=="invalid"),"arguments");time_t now=time(nullptr);require(now>=1767225600&&now<1830297600,"clock-outside-qualification-window");
 if(mode=="index")index(id,profile);else if(mode=="bootstrap"||mode=="rescue")index(id,profile,mode);else if(mode=="bundle")bundle(id,profile);else throw Refusal("arguments");puts("A332_ALLOW authenticated=1 policy=1 qualification_only=1");return 0;
 }catch(const Refusal& e){fprintf(stderr,"A332_REFUSE %s\n",e.what());return 2;}catch(const std::exception& e){fprintf(stderr,"A332_INFRASTRUCTURE %s\n",e.what());return 3;}}
