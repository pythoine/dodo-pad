#include "recorder.hpp"
#include <cassert>
#include <chrono>
#include <filesystem>
#include <string>
#include <thread>
#include <vector>
int main() {
    namespace fs = std::filesystem;
    const auto root = fs::temp_directory_path() / "dodo-pad-recorder-test";
    std::error_code ec; fs::remove_all(root, ec); fs::create_directories(root, ec); assert(!ec);
    dodo::Recorder recorder; assert(recorder.configure(48000)); std::string error; assert(recorder.start(root.string(), error)); assert(error.empty());
    std::vector<float> dry(1024, 0.125f); recorder.push(dry.data(), dry.size()); std::this_thread::sleep_for(std::chrono::milliseconds(20)); recorder.stop();
    assert(recorder.frames_written() == 1024); assert(recorder.dropped_frames() == 0); assert(recorder.last_error().empty()); assert(fs::file_size(root / "audio" / "original.wav") > 44);
    assert(!fs::exists(root / "audio" / "live-mix.wav")); fs::remove_all(root, ec); return 0;
}
