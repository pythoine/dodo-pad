#pragma once

#include <atomic>
#include <cstddef>
#include <cstdint>
#include <string>
#include <thread>
#include <vector>

#include <sndfile.h>

namespace dodo {

class Recorder {
public:
    Recorder();
    ~Recorder();
    Recorder(const Recorder&) = delete;
    Recorder& operator=(const Recorder&) = delete;

    bool configure(unsigned sample_rate);
    bool start(const std::string& session_root, std::string& error);
    void stop();

    // Realtime-safe: copies dry microphone PCM into a preallocated SPSC ring only.
    void push(const float* dry, std::size_t frames) noexcept;

    bool active() const noexcept { return accepting_.load(std::memory_order_acquire); }
    std::uint64_t frames_written() const noexcept { return frames_written_.load(std::memory_order_relaxed); }
    std::uint64_t dropped_frames() const noexcept { return dropped_frames_.load(std::memory_order_relaxed); }
    std::string last_error() const;

private:
    class SampleRing {
    public:
        void configure(std::size_t capacity_samples);
        void clear() noexcept;
        bool push(const float* input, std::size_t frames) noexcept;
        std::size_t available() const noexcept;
        std::size_t pop(float* output, std::size_t samples) noexcept;
    private:
        std::vector<float> data_;
        std::size_t mask_{0};
        std::atomic<std::uint64_t> read_{0};
        std::atomic<std::uint64_t> write_{0};
    };

    void worker_loop();
    void set_error(const std::string& message);
    void close_file();

    unsigned sample_rate_{0};
    SampleRing dry_ring_;
    std::vector<float> dry_chunk_;
    SNDFILE* dry_file_{nullptr};
    std::thread worker_;
    std::atomic<bool> accepting_{false};
    std::atomic<bool> worker_exit_{false};
    std::atomic<std::uint64_t> frames_written_{0};
    std::atomic<std::uint64_t> dropped_frames_{0};
    mutable std::atomic_flag error_lock_ = ATOMIC_FLAG_INIT;
    std::string error_;
};

} // namespace dodo
