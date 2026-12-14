#include "recorder.hpp"

#include <algorithm>
#include <chrono>
#include <filesystem>
#include <thread>

namespace dodo {
namespace {
constexpr std::size_t kRingSamples = 1u << 20;
constexpr std::size_t kChunkFrames = 4096;
}

Recorder::Recorder() = default;
Recorder::~Recorder() { stop(); }

void Recorder::SampleRing::configure(std::size_t capacity_samples) {
    std::size_t size = 1;
    while (size < capacity_samples) size <<= 1;
    data_.assign(size, 0.0f);
    mask_ = size - 1;
    clear();
}
void Recorder::SampleRing::clear() noexcept {
    read_.store(0, std::memory_order_relaxed);
    write_.store(0, std::memory_order_relaxed);
}
std::size_t Recorder::SampleRing::available() const noexcept {
    return static_cast<std::size_t>(write_.load(std::memory_order_acquire) - read_.load(std::memory_order_acquire));
}
bool Recorder::SampleRing::push(const float* input, std::size_t frames) noexcept {
    if (!input || data_.empty()) return false;
    auto w = write_.load(std::memory_order_relaxed);
    const auto r = read_.load(std::memory_order_acquire);
    if (w - r + frames > data_.size()) return false;
    for (std::size_t i = 0; i < frames; ++i) data_[(w + i) & mask_] = input[i];
    write_.store(w + frames, std::memory_order_release);
    return true;
}
std::size_t Recorder::SampleRing::pop(float* output, std::size_t samples) noexcept {
    if (!output || data_.empty()) return 0;
    auto r = read_.load(std::memory_order_relaxed);
    const auto w = write_.load(std::memory_order_acquire);
    const std::size_t count = std::min(samples, static_cast<std::size_t>(w - r));
    for (std::size_t i = 0; i < count; ++i) output[i] = data_[(r + i) & mask_];
    read_.store(r + count, std::memory_order_release);
    return count;
}

bool Recorder::configure(unsigned sample_rate) {
    if (!sample_rate) return false;
    sample_rate_ = sample_rate;
    dry_ring_.configure(kRingSamples);
    dry_chunk_.assign(kChunkFrames, 0.0f);
    return true;
}
void Recorder::set_error(const std::string& message) {
    while (error_lock_.test_and_set(std::memory_order_acquire)) std::this_thread::yield();
    error_ = message;
    error_lock_.clear(std::memory_order_release);
}
std::string Recorder::last_error() const {
    while (error_lock_.test_and_set(std::memory_order_acquire)) std::this_thread::yield();
    const auto value = error_;
    error_lock_.clear(std::memory_order_release);
    return value;
}
bool Recorder::start(const std::string& session_root, std::string& error) {
    stop();
    if (!sample_rate_) { error = "Recorder is not configured"; return false; }
    std::error_code ec;
    const auto audio_dir = std::filesystem::path(session_root) / "audio";
    std::filesystem::create_directories(audio_dir, ec);
    if (ec) { error = "Could not create session audio directory: " + ec.message(); return false; }
    SF_INFO info{}; info.samplerate = static_cast<int>(sample_rate_); info.channels = 1; info.format = SF_FORMAT_WAV | SF_FORMAT_FLOAT;
    dry_file_ = sf_open((audio_dir / "original.wav").c_str(), SFM_WRITE, &info);
    if (!dry_file_) { error = std::string("Could not open recording: ") + sf_strerror(nullptr); return false; }
    dry_ring_.clear(); frames_written_.store(0); dropped_frames_.store(0); set_error("");
    worker_exit_.store(false, std::memory_order_release); accepting_.store(true, std::memory_order_release);
    worker_ = std::thread(&Recorder::worker_loop, this);
    return true;
}
void Recorder::push(const float* dry, std::size_t frames) noexcept {
    if (!accepting_.load(std::memory_order_relaxed) || frames == 0) return;
    if (!dry_ring_.push(dry, frames)) {
        dropped_frames_.fetch_add(frames, std::memory_order_relaxed);
        accepting_.store(false, std::memory_order_release);
        worker_exit_.store(true, std::memory_order_release);
    }
}
void Recorder::worker_loop() {
    while (!worker_exit_.load(std::memory_order_acquire) || dry_ring_.available() > 0) {
        if (dropped_frames_.load(std::memory_order_relaxed) > 0) {
            set_error("Recorder buffer overflowed; recording stopped to protect live audio");
            dry_ring_.clear();
            break;
        }
        const std::size_t frames = std::min<std::size_t>(dry_ring_.available(), kChunkFrames);
        if (!frames) { std::this_thread::sleep_for(std::chrono::milliseconds(2)); continue; }
        const auto samples = dry_ring_.pop(dry_chunk_.data(), frames);
        if (samples != frames || sf_writef_float(dry_file_, dry_chunk_.data(), static_cast<sf_count_t>(frames)) != static_cast<sf_count_t>(frames)) {
            set_error("Could not write recording to disk");
            accepting_.store(false, std::memory_order_release);
            worker_exit_.store(true, std::memory_order_release);
            dry_ring_.clear();
            break;
        }
        frames_written_.fetch_add(frames, std::memory_order_relaxed);
    }
    if (dry_file_) sf_write_sync(dry_file_);
}
void Recorder::close_file() {
    if (dry_file_) { sf_close(dry_file_); dry_file_ = nullptr; }
}
void Recorder::stop() {
    accepting_.store(false, std::memory_order_release);
    worker_exit_.store(true, std::memory_order_release);
    if (worker_.joinable()) worker_.join();
    close_file();
}

} // namespace dodo
