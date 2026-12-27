#define _GNU_SOURCE
#include <spawn.h>
#include <fcntl.h>
#include <poll.h>
#include <signal.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static long long ms(void){struct timespec t;if(clock_gettime(CLOCK_MONOTONIC,&t))return -1;return t.tv_sec*1000LL+t.tv_nsec/1000000;}
static int high(int fd){if(fd<0)return -1;int n=fcntl(fd,F_DUPFD_CLOEXEC,10);close(fd);return n;}
int main(int argc,char **argv){
 /* Synthetic harness only; in service these paths are independently pinned
    and opened from an operator-owned immutable staging directory. */
 if(argc!=3||argv[1][0]!='/'||argv[2][0]!='/')return 10;
 int conf=high(open(argv[2],O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC));
 int nul=high(open("/dev/null",O_RDWR|O_CLOEXEC));
 int pp[2];if(conf<0||nul<0||pipe2(pp,O_CLOEXEC))return 11;
 int rd=high(pp[0]),wr=high(pp[1]);
 if(rd<0||wr<0||fcntl(rd,F_SETFL,O_NONBLOCK)<0)return 11;
 posix_spawn_file_actions_t fa;posix_spawnattr_t at;
 if(posix_spawn_file_actions_init(&fa)||posix_spawnattr_init(&at))return 11;
 if(posix_spawn_file_actions_adddup2(&fa,nul,0)||posix_spawn_file_actions_adddup2(&fa,wr,1)||
    posix_spawn_file_actions_adddup2(&fa,nul,2)||posix_spawn_file_actions_adddup2(&fa,conf,3)||
    posix_spawn_file_actions_addclosefrom_np(&fa,4)||
    posix_spawnattr_setflags(&at,POSIX_SPAWN_SETPGROUP)||posix_spawnattr_setpgroup(&at,0))return 11;
 pid_t p;char *av[]={argv[1],NULL};char *env[]={"LANG=C",NULL};
 long long start=ms();if(start<0)return 11;long long stop=start+6000; /* native fixture outer deadline */
 int e=posix_spawn(&p,argv[1],&fa,&at,av,env);posix_spawn_file_actions_destroy(&fa);posix_spawnattr_destroy(&at);
 close(conf);close(nul);close(wr);if(e){close(rd);return 12;}
 char out[1025];size_t n=0;int eof=0,done=0,status=0,rc=0;
 while(!eof||!done){
  long long now=ms();if(now<0||now>=stop){rc=13;break;}
  if(!done){siginfo_t si;memset(&si,0,sizeof(si));int w=waitid(P_PID,p,&si,WEXITED|WNOHANG|WNOWAIT);if(w==0&&si.si_pid==p)done=1;else if(w<0&&errno!=EINTR){rc=14;break;}}
  if(!eof){struct pollfd pf={rd,POLLIN|POLLHUP,0};int t=(int)(stop-now);if(t>20)t=20;
   int pr=poll(&pf,1,t);if(pr<0&&errno!=EINTR){rc=14;break;}if(pr>0){ssize_t a=read(rd,out+n,sizeof(out)-n);
    if(a>0){n+=(size_t)a;if(n>1024){rc=15;break;}}else if(a==0)eof=1;else if(errno!=EAGAIN&&errno!=EINTR){rc=14;break;}
   }
  }else if(!done){struct timespec sl={0,10000000};nanosleep(&sl,NULL);}
 }
 close(rd); /* retain unreaped leader until group cleanup, avoid PGID reuse */
 kill(-p,SIGKILL);pid_t w;do{w=waitpid(p,&status,0);}while(w<0&&errno==EINTR);
 if(rc)return rc;
 if(w!=p)return 14;
 if(!WIFEXITED(status)||WEXITSTATUS(status)!=0||n==0)return 16;
 /* stdout remains quarantined until exit and cap succeed; strict JSON admission separate. */
 if(fwrite(out,1,n,stdout)!=n)return 17;
 return 0;
}
