// libnx refuses rename onto an existing SD file. Preserve the previous file
// until its replacement has landed. Adapted from bevy-horizon (MIT).
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

static int regular(const char *path) {
    struct stat value;
    return stat(path, &value) == 0 && S_ISREG(value.st_mode);
}

// Only the Switch build of std::fs::rename uses this path. New save names
// go through the native no-replace rename in tempfile instead.
int vera20k_replace(const char *source, const char *target) {
    if (rename(source, target) == 0) return 0;
    if (errno != EEXIST) return -1;
    if (!regular(source) || !regular(target)) {
        errno = EEXIST;
        return -1;
    }
    if (strcmp(source, target) == 0) return 0;
    static const char suffix[] = ".vera20k-previous";
    size_t len = strlen(target);
    char *backup = malloc(len + sizeof(suffix));
    if (!backup) {
        errno = ENOMEM;
        return -1;
    }
    memcpy(backup, target, len);
    memcpy(backup + len, suffix, sizeof(suffix));
    // The native operation also refuses to overwrite a recovery file.
    int result = rename(target, backup);
    int saved = errno;
    if (result == 0) {
        result = rename(source, target);
        saved = errno;
        if (result == 0) {
            (void)unlink(backup);
        } else {
            // If rollback fails or power is lost, leave a recoverable copy.
            (void)rename(backup, target);
        }
    }
    free(backup);
    if (result != 0) errno = saved;
    return result;
}
