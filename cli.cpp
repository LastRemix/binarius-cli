// SPDX-License-Identifier: MIT
#include <cerrno>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <utility>
#include <vector>
#ifdef _WIN32
#if !defined(_M_X64) && !defined(__x86_64__)
#error Windows requires x64
#endif
#define WIN32_LEAN_AND_MEAN
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#define CLI_TEXT(x) L##x
#else
#include <unistd.h>
#define CLI_TEXT(x) x
#endif

namespace {
namespace fs = std::filesystem;
using Argument = fs::path::string_type;
using View = std::basic_string_view<fs::path::value_type>;

#ifdef _WIN32
[[noreturn]] void win_error(const char* operation, DWORD error) {
    throw std::runtime_error(std::string(operation) + " failed (Win32 " +
                             std::to_string(error) + ")");
}

fs::path executable_path() {
    std::wstring buffer(32768, L'\0');
    const DWORD size = GetModuleFileNameW(nullptr, buffer.data(), static_cast<DWORD>(buffer.size()));
    if (!size) win_error("GetModuleFileNameW", GetLastError());
    if (size >= buffer.size()) throw std::runtime_error("executable path too long");
    buffer.resize(size);
    return fs::path(buffer);
}

BY_HANDLE_FILE_INFORMATION file_info(const fs::path& path) {
    HANDLE file = CreateFileW(path.c_str(), FILE_READ_ATTRIBUTES,
                              FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
                              nullptr, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (file == INVALID_HANDLE_VALUE) win_error("CreateFileW", GetLastError());
    BY_HANDLE_FILE_INFORMATION info{};
    const BOOL ok = GetFileInformationByHandle(file, &info);
    const DWORD error = GetLastError();
    CloseHandle(file);
    if (!ok) win_error("GetFileInformationByHandle", error);
    return info;
}

bool same_file(const fs::path& first, const fs::path& second) {
    const auto a = file_info(first);
    const auto b = file_info(second);
    return a.dwVolumeSerialNumber == b.dwVolumeSerialNumber &&
           a.nFileIndexHigh == b.nFileIndexHigh && a.nFileIndexLow == b.nFileIndexLow;
}

// Quote arguments for the Windows CRT. Only backslashes preceding a quote
// (including the closing delimiter) need doubling.
void append_argument(std::wstring& line, std::wstring_view value) {
    line += L' ';
    if (!value.empty() && value.find_first_of(L" \t\n\v\r\"") == std::wstring_view::npos) {
        line += value;
        return;
    }
    line += L'"';
    size_t slashes = 0;
    for (wchar_t ch : value) {
        if (ch == L'\\') {
            ++slashes;
            continue;
        }
        line.append(ch == L'"' ? 2 * slashes + 1 : slashes, L'\\');
        line += ch;
        slashes = 0;
    }
    line.append(2 * slashes, L'\\');
    line += L'"';
}

[[noreturn]] void launch(const fs::path& target, std::wstring line) {
    STARTUPINFOW startup{};
    startup.cb = sizeof(startup);
    startup.dwFlags = STARTF_USESTDHANDLES;
    startup.hStdInput = GetStdHandle(STD_INPUT_HANDLE);
    startup.hStdOutput = GetStdHandle(STD_OUTPUT_HANDLE);
    startup.hStdError = GetStdHandle(STD_ERROR_HANDLE);
    PROCESS_INFORMATION child{};
    if (!CreateProcessW(target.c_str(), line.data(), nullptr, nullptr, TRUE, 0,
                        nullptr, nullptr, &startup, &child))
        win_error("CreateProcessW", GetLastError());
    CloseHandle(child.hThread);
    DWORD code = 0;
    const bool waited = WaitForSingleObject(child.hProcess, INFINITE) == WAIT_OBJECT_0;
    const bool ok = waited && GetExitCodeProcess(child.hProcess, &code);
    const DWORD error = GetLastError();
    CloseHandle(child.hProcess);
    if (!ok) win_error(waited ? "GetExitCodeProcess" : "WaitForSingleObject", error);
    ExitProcess(code);
}

[[noreturn]] void start(const char* name, std::wstring line) {
    const auto self = executable_path();
    const auto target = self.parent_path() / (std::string(name) + ".exe");
    if (!fs::is_regular_file(target) || same_file(self, target))
        throw std::runtime_error(std::string(name) + " is unavailable in this installation");

    launch(target, std::move(line));
}
#else
[[noreturn]] void start(const char* name, char** args) {
    const auto self = fs::read_symlink("/proc/self/exe");
    const auto target = self.parent_path() / name;
    if (!fs::is_regular_file(target) || fs::equivalent(self, target)) {
        throw std::runtime_error(std::string(name) + " is unavailable in this installation");
    }
    ::execv(target.c_str(), args);
    const int error = errno;
    throw std::runtime_error(std::string(name) + ": " + std::strerror(error));
}
#endif

#ifndef MODE_LAUNCHER
bool is_command(View arg) {
    constexpr View names[] = {
        CLI_TEXT("infinity"), CLI_TEXT("self-destruct"), CLI_TEXT("run"), CLI_TEXT("show"), CLI_TEXT("create"), CLI_TEXT("stop"),
        CLI_TEXT("serve"), CLI_TEXT("start"), CLI_TEXT("ps"), CLI_TEXT("pull"),
        CLI_TEXT("push"), CLI_TEXT("rm"), CLI_TEXT("cp"), CLI_TEXT("list"), CLI_TEXT("ls"),
        CLI_TEXT("catalog"), CLI_TEXT("fetch"), CLI_TEXT("completion"), CLI_TEXT("help"),
        CLI_TEXT("--help"), CLI_TEXT("-h"), CLI_TEXT("-v"), CLI_TEXT("--version"),
        CLI_TEXT("flow"), CLI_TEXT("remix"), CLI_TEXT("nitro"), CLI_TEXT("volt"),
        CLI_TEXT("uncensor"), CLI_TEXT("abliterate"), CLI_TEXT("constellation"),
        CLI_TEXT("ressonance"), CLI_TEXT("looped"), CLI_TEXT("native"),
        CLI_TEXT("translate"), CLI_TEXT("convert"), CLI_TEXT("perplexity")
    };
    for (auto name : names) if (arg == name) return true;
    return false;
}

[[noreturn]] void console(int argc, fs::path::value_type** argv) {
#ifdef _WIN32
    const auto folder = executable_path().parent_path();
#else
    const auto folder = fs::read_symlink("/proc/self/exe").parent_path();
#endif
    const auto script = folder / "binarius_cli" / "__main__.py";
    if (!fs::is_regular_file(script))
        throw std::runtime_error("missing binarius_cli directory beside the executable");
    std::vector<Argument> args{CLI_TEXT("-I"), CLI_TEXT("-B"), CLI_TEXT("-X"),
                               CLI_TEXT("utf8"), script.native()};
    for (int i=1; i<argc; ++i) args.emplace_back(argv[i]);
#ifdef _WIN32
    fs::path python;
    if (const auto* override_path = _wgetenv(L"BINARIUS_PYTHON")) {
        python = override_path;
    } else if (const auto* env = _wgetenv(L"PATH")) {
        // Search absolute PATH entries only. Never search the working directory.
        std::wstring paths(env);
        size_t pos = 0;
        while (pos < paths.size()) {
            auto end = paths.find(L';', pos);
            auto part = paths.substr(pos, end - pos);
            if (part.size() >= 2 && part.front() == L'"' && part.back() == L'"')
                part = part.substr(1, part.size() - 2);
            auto candidate = fs::path(part) / L"python.exe";
            if (candidate.is_absolute() && fs::is_regular_file(candidate)) {
                python = candidate;
                break;
            }
            if (end == paths.npos) break;
            pos = end + 1;
        }
    }
    if (!python.is_absolute() || !fs::is_regular_file(python) || same_file(executable_path(), python))
        throw std::runtime_error("set BINARIUS_PYTHON to the full path of python.exe (3.10+)");
    std::wstring line = L"\"" + python.native() + L"\"";
    for (const auto& arg : args) append_argument(line, arg);
    launch(python, std::move(line));
#else
    auto python = std::getenv("BINARIUS_PYTHON");
    if (python && (!fs::path(python).is_absolute() ||
                   fs::equivalent(python, fs::read_symlink("/proc/self/exe"))))
        throw std::runtime_error("set BINARIUS_PYTHON to the full path of Python 3.10+");
    std::string name = python ? python : "python3";
    std::vector<char*> values{name.data()};
    for (auto& arg : args) values.push_back(arg.data());
    values.push_back(nullptr);
    ::execvp(name.c_str(), values.data());
    throw std::runtime_error("cannot start Python 3.10+ (set BINARIUS_PYTHON)");
#endif
}
#else
constexpr auto usage =
    "Usage:\n"
    "  binarius-inferer native MODEL.binarius [server options...]\n"
    "  binarius-inferer translate MODEL.gguf [server options...]\n"
    "  binarius-inferer convert MODEL.gguf COPY.binarius [--plan | --verify]\n"
    "\nNative and Translate require binarius-serve. Convert requires an optional local tool.\n";

void check(const fs::path& file, bool native) {
    const auto suffix = native ? ".binarius" : ".gguf";
    if (file.extension() != suffix || !fs::is_regular_file(file)) {
        throw std::runtime_error(std::string("expected a regular ") + suffix + " file");
    }
    const std::string_view signature = native ? std::string_view("NINFER\0\3", 8) : "GGUF";
    char header[8]{};
    std::ifstream input(file, std::ios::binary);
    if (!input.read(header, signature.size()) ||
        std::string_view(header, signature.size()) != signature) {
        throw std::runtime_error("input signature does not match the selected mode");
    }
}

[[noreturn]] void invoke(const char* tool, std::vector<Argument> values) {
#ifdef _WIN32
    // argv[0] is a fixed tool name without spaces.
    std::wstring line = fs::path(tool).native() + L".exe";
    for (const auto& value : values) append_argument(line, value);
    start(tool, std::move(line));
#else
    std::string executable(tool);
    std::vector<char*> argv{executable.data()};
    for (auto& value : values) argv.push_back(value.data());
    argv.push_back(nullptr);
    start(tool, argv.data());
#endif
}
#endif
} // namespace

#ifdef _WIN32
int wmain(int argc, wchar_t** argv) try {
#else
int main(int argc, char** argv) try {
#endif
#ifdef MODE_LAUNCHER
    const View mode = argc > 1 ? argv[1] : CLI_TEXT("");
    if (mode == CLI_TEXT("--help") || mode == CLI_TEXT("-h")) {
        std::cout << usage;
        return 0;
    }
    if (argc >= 3 && (mode == CLI_TEXT("native") || mode == CLI_TEXT("translate"))) {
        check(argv[2], mode == CLI_TEXT("native"));
        std::vector<Argument> args{fs::absolute(argv[2]).native()};
        for (int i = 3; i < argc; ++i) args.emplace_back(argv[i]);
        invoke("binarius-serve", std::move(args));
    }
    if (mode == CLI_TEXT("convert") && (argc == 4 || argc == 5)) {
        check(argv[2], false);
        if (fs::path(argv[3]).extension() != ".binarius")
            throw std::runtime_error("expected .binarius destination");
        Argument verb = CLI_TEXT("build");
        if (argc == 5) {
            const View flag(argv[4]);
            if (flag != CLI_TEXT("--plan") && flag != CLI_TEXT("--verify"))
                throw std::runtime_error("expected --plan or --verify");
            verb = flag.substr(2);
        }
        invoke("binarius-convert", {verb, argv[2], argv[3]});
    }
    std::cerr << usage;
    return 2;
#else
    if (argc == 1 || is_command(argv[1])) console(argc, argv);
#ifdef _WIN32
    // No argument changes here. Pass the original UTF-16 line, including argv[0].
    (void)argv;
    start("binarius-core", GetCommandLineW());
#else
    // Preserve argv[0], stdin, stdout, stderr, signals and the process exit status.
    start("binarius-core", argv);
#endif
#endif
} catch (const std::exception& e) {
#ifdef _WIN32
    const char* program = "binarius";
#else
    const char* program = argc && argv[0] ? argv[0] : "binarius";
#endif
    std::cerr << program << ": " << e.what() << '\n';
    return 2;
}
