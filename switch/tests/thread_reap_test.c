#include <assert.h>
#include <switch.h>

struct __pthread_t { Thread thread; };
static int signalled[3], joined[3];
void mutexLock(Mutex *mutex) { assert(!*mutex); *mutex = 1; }
void mutexUnlock(Mutex *mutex) { assert(*mutex); *mutex = 0; }
Result svcWaitSynchronizationSingle(Handle handle, u64 timeout) {
    assert(!timeout && handle >= 1 && handle <= 2);
    return signalled[handle] ? 0 : 1;
}
void *__syscall_thread_join(struct __pthread_t *worker) {
    unsigned id = worker->thread.handle;
    assert(signalled[id] && !joined[id]);
    ++joined[id];
    return NULL;
}
#include "../thread_reap.c"

int main(void) {
    struct __pthread_t one = {.thread.handle = 1}, two = {.thread.handle = 2};
    assert(!__syscall_thread_detach(&one));
    assert(!__syscall_thread_detach(&two));
    assert(!joined[1] && !joined[2]);
    signalled[1] = 1;
    vera20k_reap_workers();
    assert(joined[1] && !joined[2]);
    signalled[2] = 1;
    vera20k_reap_workers();
    vera20k_reap_workers();
    assert(joined[2] && !pending);
}
