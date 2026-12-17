#include <Security/Security.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
int main(int argc,char **argv){
 if(argc!=3 || strlen(argv[2])!=64 || strspn(argv[2],"0123456789abcdef")!=64)return 2;
 const char *service="Orca.LocalModels.Provider",*account=argv[2];
 UInt32 len=0;void *data=NULL;OSStatus r;
 if (!strcmp(argv[1],"import") && !isatty(0)){
  char buf[4096];size_t n=fread(buf,1,sizeof(buf),stdin);
  if(!n || n>=sizeof(buf))return 2;
  r=SecKeychainAddGenericPassword(NULL,strlen(service),service,strlen(account),account,n,buf,NULL);
  memset_s(buf,sizeof(buf),0,sizeof(buf));
 }else if(!strcmp(argv[1],"read") && !isatty(1)){
  r=SecKeychainFindGenericPassword(NULL,strlen(service),service,strlen(account),account,&len,&data,NULL);
  if(!r){fwrite(data,1,len,stdout);SecKeychainItemFreeContent(NULL,data);}
 }else if(!strcmp(argv[1],"delete")){
  SecKeychainItemRef item=NULL;
  r=SecKeychainFindGenericPassword(NULL,strlen(service),service,strlen(account),account,NULL,NULL,&item);
  if(!r){r=SecKeychainItemDelete(item);CFRelease(item);}
  if(r==errSecItemNotFound)return 0;
 }else return 2;
 if(r)fprintf(stderr,"Keychain status %d\n",(int)r);
 return r?1:0;
}
