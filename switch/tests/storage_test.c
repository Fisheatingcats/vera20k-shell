// Exercise the actual replacement helper with libnx's no-replace semantics.
#include <assert.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

static int fail_publish, fail_rollback;
static int sd_rename(const char *source, const char *target) {
    if (access(target, F_OK) == 0) {
        errno = EEXIST;
        return -1;
    }
    if ((fail_publish && !strcmp(source, "stage")) ||
        (fail_rollback && !strcmp(source, "slot.vera20k-previous"))) {
        errno = EIO;
        return -1;
    }
    return rename(source, target);
}
#define rename sd_rename
#include "../storage.c"
#undef rename

static void put(const char *path, int value) {
    FILE *f = fopen(path, "wx");
    assert(f && fputc(value, f) == value && fclose(f) == 0);
}
static int read_byte(const char *path) {
    FILE *f = fopen(path, "r");
    assert(f);
    int value = fgetc(f);
    assert(value >= 0 && !fclose(f));
    return value;
}

int main(void) {
    char dir[] = "/tmp/vera20k-save-XXXXXX";
    assert(mkdtemp(dir) && !chdir(dir));
    put("stage", 'a');
    assert(sd_rename("stage", "slot") == 0);
    put("stage", 'b');
    assert(sd_rename("stage", "slot") == -1 && errno == EEXIST);
    assert(read_byte("slot") == 'a' && read_byte("stage") == 'b');
    assert(vera20k_replace("stage", "slot") == 0 && read_byte("slot") == 'b');
    assert(access("slot.vera20k-previous", F_OK) == -1);
    put("stage", 'c');
    fail_publish = 1;
    assert(vera20k_replace("stage", "slot") == -1 && errno == EIO);
    assert(read_byte("slot") == 'b' && read_byte("stage") == 'c');
    fail_rollback = 1;
    assert(vera20k_replace("stage", "slot") == -1 && errno == EIO);
    assert(read_byte("slot.vera20k-previous") == 'b');
    fail_publish = fail_rollback = 0;
    put("slot", 'd');
    assert(vera20k_replace("stage", "slot") == -1 && errno == EEXIST);
    assert(read_byte("slot.vera20k-previous") == 'b' && read_byte("slot") == 'd');
    assert(!unlink("slot") && !unlink("stage") && !unlink("slot.vera20k-previous"));
    assert(!chdir("/") && !rmdir(dir));
}
