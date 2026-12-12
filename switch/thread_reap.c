// libnx implements join but leaves newlib's detach hook undefined. As in
// bevy-horizon (MIT), retain detached workers until their handles signal.
#include <errno.h>
#include <stdint.h>
#include <stdlib.h>
#include <switch.h>

struct __pthread_t;
extern void *__syscall_thread_join(struct __pthread_t *);
typedef struct Pending {
    struct __pthread_t *worker;
    struct Pending *next;
} Pending;
static Pending *pending;
static Mutex lock;

// Joining an already signalled worker lets libnx release its own stack,
// handle and bookkeeping. The running thread can never join itself here.
void vera20k_reap_workers(void) {
    mutexLock(&lock);
    Pending **slot = &pending;
    while (*slot) {
        Pending *item = *slot;
        // libnx's newlib adapter embeds Thread as the first pthread field.
        const Thread *thread = (const Thread *)item->worker;
        if (R_SUCCEEDED(svcWaitSynchronizationSingle(thread->handle, 0))) {
            *slot = item->next;
            __syscall_thread_join(item->worker);
            free(item);
        } else {
            slot = &item->next;
        }
    }
    mutexUnlock(&lock);
}

int __syscall_thread_detach(struct __pthread_t *worker) {
    if (!worker || (uintptr_t)worker == UINTPTR_MAX) return 0;
    vera20k_reap_workers();
    Pending *item = malloc(sizeof(*item));
    if (!item) return ENOMEM;
    mutexLock(&lock);
    *item = (Pending){worker, pending};
    pending = item;
    mutexUnlock(&lock);
    return 0;
}
