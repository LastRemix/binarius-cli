// SPDX-License-Identifier: MIT
// The Windows CRT decodes the launcher's command line. Report its UTF-16 units
// as ASCII so the test is independent of the console code page.
#include <cstdio>
#include <string_view>

int wmain(int argc, wchar_t** argv) {
    if (std::getchar() != 'X') return 3;
    std::fputs("probe stderr\n", stderr);
    std::putchar('[');
    for (int i = 0; i < argc; ++i) {
        if (i) std::putchar(',');
        std::putchar('"');
        for (wchar_t ch : std::wstring_view(argv[i]))
            std::printf("\\u%04x", static_cast<unsigned>(ch));
        std::putchar('"');
    }
    std::puts("]");
    return 513;
}
