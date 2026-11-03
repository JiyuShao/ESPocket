#include <fstream>
#include <unistd.h>

int main(int argc, char **argv) {
    if (argc != 2) return 2;
    const pid_t child = fork();
    if (child < 0) return 3;
    if (child == 0) {
        for (;;) pause();
    }
    std::ofstream(argv[1]) << getpid() << ' ' << child << std::endl;
    for (;;) pause();
}
