#include <aubio/aubio.h>
#include <jack/jack.h>

#include "recorder.hpp"

#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <cerrno>
#include <cmath>
#include <csignal>
#include <cstdint>
#include <cstring>
#include <deque>
#include <iomanip>
#include <iostream>
#include <mutex>
#include <optional>
#include <sstream>
#include <string>
#include <thread>
#include <vector>

#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>

namespace {

constexpr std::size_t kRingCapacity = 1u << 20;
constexpr uint_t kWinSize = 4096;
constexpr uint_t kHopSize = 512;
constexpr std::size_t kVisualSamples = 64;
constexpr std::size_t kSpectrumBands = 32;
static_assert(kHopSize % kVisualSamples == 0);
constexpr float kSilenceDb = -55.0f;
constexpr float kPreferredConfidence = 0.55f;
constexpr float kMinHz = 65.0f;
constexpr float kMaxHz = 1200.0f;
constexpr double kPi = 3.14159265358979323846;

std::atomic<bool> g_exit{false};

std::string json_escape(const std::string& s) {
    std::ostringstream out;
    for (char c : s) {
        switch (c) {
            case '\\': out << "\\\\"; break;
            case '"': out << "\\\""; break;
            case '\n': out << "\\n"; break;
            case '\r': out << "\\r"; break;
            case '\t': out << "\\t"; break;
            default: out << c; break;
        }
    }
    return out.str();
}

class SpscRing {
public:
    SpscRing() : data_(kRingCapacity, 0.0f) {}

    void clear() {
        const auto w = write_.load(std::memory_order_acquire);
        read_.store(w, std::memory_order_release);
    }

    void push(const float* input, std::size_t n) noexcept {
        auto w = write_.load(std::memory_order_relaxed);
        const auto r = read_.load(std::memory_order_acquire);
        for (std::size_t i = 0; i < n; ++i) {
            if (w - r >= kRingCapacity) break;
            data_[w & (kRingCapacity - 1)] = input[i];
            ++w;
        }
        write_.store(w, std::memory_order_release);
    }

    std::size_t pop(float* output, std::size_t n) noexcept {
        auto r = read_.load(std::memory_order_relaxed);
        const auto w = write_.load(std::memory_order_acquire);
        const auto count = std::min(n, static_cast<std::size_t>(w - r));
        for (std::size_t i = 0; i < count; ++i) {
            output[i] = data_[r & (kRingCapacity - 1)];
            ++r;
        }
        read_.store(r, std::memory_order_release);
        return count;
    }

private:
    std::vector<float> data_;
    std::atomic<std::uint64_t> read_{0};
    std::atomic<std::uint64_t> write_{0};
};

struct StablePitch {
    bool voiced{false};
    float hz{0.0f};
    float midi{0.0f};
    float cents{0.0f};
    float confidence{0.0f};
    int note{-1};
};

float median(const std::deque<float>& values) {
    if (values.empty()) return 0.0f;
    std::vector<float> v(values.begin(), values.end());
    std::sort(v.begin(), v.end());
    const auto mid = v.size() / 2;
    return v.size() % 2 ? v[mid] : 0.5f * (v[mid - 1] + v[mid]);
}

class PitchStabilizer {
public:
    StablePitch update(float hz, float confidence, float db) {
        const bool valid = std::isfinite(hz) && hz >= kMinHz && hz <= kMaxHz && db >= kSilenceDb;
        if (!valid) {
            valid_history_.clear();
            candidate_count_ = 0;
            if (stable_note_ >= 0 && ++release_count_ < 4) return last_;
            stable_note_ = -1;
            last_ = {};
            return last_;
        }

        release_count_ = 0;
        const float midi = 69.0f + 12.0f * std::log2(hz / 440.0f);
        valid_history_.push_back(midi);
        if (valid_history_.size() > 5) valid_history_.pop_front();
        const float smoothed_midi = median(valid_history_);
        const int rounded = static_cast<int>(std::lround(smoothed_midi));

        if (rounded == candidate_note_) ++candidate_count_;
        else { candidate_note_ = rounded; candidate_count_ = 1; }

        const int base_required = confidence >= kPreferredConfidence ? 3 : 5;
        if (stable_note_ < 0) {
            if (candidate_count_ < base_required) return {};
            stable_note_ = rounded;
        } else if (rounded != stable_note_) {
            const int jump = std::abs(rounded - stable_note_);
            const int required = jump == 12 ? std::max(5, base_required) : base_required;
            if (candidate_count_ >= required) stable_note_ = rounded;
        }

        const float target_hz = 440.0f * std::pow(2.0f, (stable_note_ - 69) / 12.0f);
        last_.voiced = true;
        last_.hz = hz;
        last_.midi = smoothed_midi;
        last_.cents = 1200.0f * std::log2(hz / target_hz);
        last_.confidence = confidence;
        last_.note = stable_note_;
        return last_;
    }

    void reset() {
        valid_history_.clear();
        candidate_note_ = -1;
        candidate_count_ = 0;
        stable_note_ = -1;
        release_count_ = 0;
        last_ = {};
    }

private:
    std::deque<float> valid_history_;
    int candidate_note_{-1};
    int candidate_count_{0};
    int stable_note_{-1};
    int release_count_{0};
    StablePitch last_{};
};

std::string note_name(int midi_note) {
    static constexpr std::array<const char*, 12> names = {
        "C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"
    };
    if (midi_note < 0) return "—";
    const int pc = ((midi_note % 12) + 12) % 12;
    const int octave = midi_note / 12 - 1;
    return std::string(names[pc]) + std::to_string(octave);
}

class Engine {
public:
    explicit Engine(std::string socket_path) : socket_path_(std::move(socket_path)) {}
    ~Engine() { shutdown(); }

    bool init() {
        jack_status_t status{};
        client_ = jack_client_open("dodo-pad", JackNoStartServer, &status);
        if (!client_) {
            std::cerr << "Could not connect to JACK/PipeWire-JACK. Start the audio service and try again.\n";
            return false;
        }
        sample_rate_ = jack_get_sample_rate(client_);
        buffer_size_ = jack_get_buffer_size(client_);
        input_port_ = jack_port_register(client_, "input", JACK_DEFAULT_AUDIO_TYPE, JackPortIsInput, 0);
        output_left_port_ = jack_port_register(client_, "output_left", JACK_DEFAULT_AUDIO_TYPE, JackPortIsOutput, 0);
        output_right_port_ = jack_port_register(client_, "output_right", JACK_DEFAULT_AUDIO_TYPE, JackPortIsOutput, 0);
        if (!input_port_ || !output_left_port_ || !output_right_port_) {
            std::cerr << "Could not create JACK audio ports.\n";
            return false;
        }
        if (!recorder_.configure(static_cast<unsigned>(sample_rate_))) {
            std::cerr << "Could not initialize session recorder.\n";
            return false;
        }
        jack_set_process_callback(client_, &Engine::process_trampoline, this);
        jack_set_xrun_callback(client_, &Engine::xrun_trampoline, this);
        if (jack_activate(client_) != 0) {
            std::cerr << "Could not activate JACK client.\n";
            return false;
        }
        analysis_thread_ = std::thread(&Engine::analysis_loop, this);
        return start_server();
    }

    void run() {
        while (!g_exit.load(std::memory_order_relaxed)) {
            if (client_fd_.load(std::memory_order_acquire) < 0) {
                accept_client();
                if (client_fd_.load(std::memory_order_acquire) < 0) {
                    std::this_thread::sleep_for(std::chrono::milliseconds(50));
                    continue;
                }
            }
            char buf[2048];
            const int fd = client_fd_.load(std::memory_order_acquire);
            const ssize_t n = ::recv(fd, buf, sizeof(buf), 0);
            if (n <= 0) { close_client(); continue; }
            command_buffer_.append(buf, static_cast<std::size_t>(n));
            std::size_t pos;
            while ((pos = command_buffer_.find('\n')) != std::string::npos) {
                auto line = command_buffer_.substr(0, pos);
                command_buffer_.erase(0, pos + 1);
                handle_command(line);
            }
        }
    }

private:
    static int process_trampoline(jack_nframes_t nframes, void* arg) {
        return static_cast<Engine*>(arg)->process(nframes);
    }
    static int xrun_trampoline(void* arg) { return static_cast<Engine*>(arg)->xrun(); }

    int process(jack_nframes_t nframes) noexcept {
        auto* in = static_cast<jack_default_audio_sample_t*>(jack_port_get_buffer(input_port_, nframes));
        auto* out_l = static_cast<jack_default_audio_sample_t*>(jack_port_get_buffer(output_left_port_, nframes));
        auto* out_r = static_cast<jack_default_audio_sample_t*>(jack_port_get_buffer(output_right_port_, nframes));
        if (!out_l || !out_r) return 0;
        std::fill(out_l, out_l + nframes, 0.0f);
        std::fill(out_r, out_r + nframes, 0.0f);
        if (!running_.load(std::memory_order_relaxed) || !in) return 0;

        ring_.push(in, static_cast<std::size_t>(nframes));
        const float gain = monitor_gain_.load(std::memory_order_relaxed);
        for (jack_nframes_t i = 0; i < nframes; ++i) {
            const float sample = in[i] * gain;
            out_l[i] = sample;
            out_r[i] = sample;
        }
        if (recording_session_open_.load(std::memory_order_relaxed)) {
            recorder_.push(in, static_cast<std::size_t>(nframes));
        }
        return 0;
    }

    int xrun() noexcept {
        xruns_.fetch_add(1, std::memory_order_relaxed);
        return 0;
    }

    void analysis_loop() {
        aubio_pitch_t* pitch = new_aubio_pitch("yinfast", kWinSize, kHopSize, sample_rate_);
        if (!pitch) return;
        aubio_pitch_set_unit(pitch, "Hz");
        aubio_pitch_set_tolerance(pitch, 0.30f);
        aubio_pitch_set_silence(pitch, kSilenceDb);
        fvec_t* in = new_fvec(kHopSize);
        fvec_t* out = new_fvec(1);
        PitchStabilizer stabilizer;
        auto last_emit = std::chrono::steady_clock::now();

        while (!shutdown_.load(std::memory_order_relaxed)) {
            if (!running_.load(std::memory_order_relaxed)) {
                stabilizer.reset();
                std::this_thread::sleep_for(std::chrono::milliseconds(10));
                continue;
            }
            const std::size_t got = ring_.pop(in->data, kHopSize);
            if (got < kHopSize) {
                std::this_thread::sleep_for(std::chrono::milliseconds(1));
                continue;
            }
            const std::uint64_t frame = analysis_frames_.fetch_add(kHopSize, std::memory_order_relaxed) + kHopSize;
            double sum_sq = 0.0;
            for (uint_t i = 0; i < kHopSize; ++i) {
                const double x = in->data[i];
                sum_sq += x * x;
            }
            const float rms = static_cast<float>(std::sqrt(sum_sq / kHopSize));
            const float db = 20.0f * std::log10(std::max(rms, 1e-9f));
            aubio_pitch_do(pitch, in, out);
            const float hz = out->data[0];
            const float confidence = aubio_pitch_get_confidence(pitch);
            const auto stable = stabilizer.update(hz, confidence, db);
            const auto now = std::chrono::steady_clock::now();
            if (now - last_emit >= std::chrono::milliseconds(50)) {
                last_emit = now;
                send_pitch(stable, db, hz, confidence, frame, in->data);
            }
        }
        del_fvec(out);
        del_fvec(in);
        del_aubio_pitch(pitch);
    }

    void send_pitch(const StablePitch& p, float db, float raw_hz, float raw_confidence,
                    std::uint64_t frame, const smpl_t* samples) {
        std::ostringstream s;
        s << std::fixed << std::setprecision(3)
          << "{\"type\":\"pitch\",\"voiced\":" << (p.voiced ? "true" : "false")
          << ",\"hz\":" << p.hz
          << ",\"cents\":" << p.cents
          << ",\"confidence\":" << p.confidence
          << ",\"raw_hz\":" << (std::isfinite(raw_hz) ? raw_hz : 0.0f)
          << ",\"raw_confidence\":" << (std::isfinite(raw_confidence) ? raw_confidence : 0.0f)
          << ",\"level_db\":" << db
          << ",\"frame\":" << frame
          << ",\"recording\":" << (recording_session_open_.load(std::memory_order_relaxed) ? "true" : "false")
          << ",\"recording_active\":" << (recorder_.active() ? "true" : "false")
          << ",\"recording_frames\":" << recorder_.frames_written()
          << ",\"recording_dropped\":" << recorder_.dropped_frames()
          << ",\"session_frame\":"
          << (recording_session_open_.load(std::memory_order_relaxed)
                  ? (frame >= recording_origin_frame_.load(std::memory_order_relaxed)
                         ? frame - recording_origin_frame_.load(std::memory_order_relaxed) : 0)
                  : 0)
          << ",\"recording_error\":\"" << json_escape(recorder_.last_error()) << "\""
          << ",\"xruns\":" << xruns_.load(std::memory_order_relaxed)
          << ",\"waveform\":[";
        for (std::size_t i = 0; i < kVisualSamples; ++i) {
            if (i) s << ',';
            const std::size_t index = i * (kHopSize / kVisualSamples);
            const float raw = static_cast<float>(samples[index]);
            const float sample = std::isfinite(raw) ? std::clamp(raw, -1.0f, 1.0f) : 0.0f;
            s << sample;
        }
        s << "]";

        // Low-cost logarithmic spectrum for the visualiser. This runs only on the
        // existing non-realtime analysis worker, never in the JACK callback.
        s << ",\"spectrum\":[";
        const double nyquist_limit = std::max(220.0, static_cast<double>(sample_rate_) * 0.45);
        const double min_freq = 55.0;
        const double max_freq = std::min(16000.0, nyquist_limit);
        for (std::size_t band = 0; band < kSpectrumBands; ++band) {
            if (band) s << ',';
            const double t = static_cast<double>(band) / static_cast<double>(kSpectrumBands - 1);
            const double freq = min_freq * std::pow(max_freq / min_freq, t);
            double re = 0.0;
            double im = 0.0;
            for (std::size_t i = 0; i < kHopSize; ++i) {
                const double window = 0.5 - 0.5 * std::cos((2.0 * kPi * static_cast<double>(i)) /
                                                          static_cast<double>(kHopSize - 1));
                const double phase = (2.0 * kPi * freq * static_cast<double>(i)) /
                                     static_cast<double>(sample_rate_);
                const double sample = static_cast<double>(samples[i]) * window;
                re += sample * std::cos(phase);
                im -= sample * std::sin(phase);
            }
            const double magnitude = (2.0 * std::sqrt(re * re + im * im)) / static_cast<double>(kHopSize);
            const double magnitude_db = 20.0 * std::log10(std::max(magnitude, 1e-7));
            const double normalised = std::clamp((magnitude_db + 72.0) / 72.0, 0.0, 1.0);
            s << normalised;
        }
        s << ']';
        if (p.voiced) s << ",\"note\":\"" << note_name(p.note) << "\"";
        s << "}";
        send_json(s.str());
    }

    bool start_server() {
        server_fd_ = ::socket(AF_UNIX, SOCK_STREAM, 0);
        if (server_fd_ < 0) return false;
        ::unlink(socket_path_.c_str());
        sockaddr_un addr{};
        addr.sun_family = AF_UNIX;
        if (socket_path_.size() >= sizeof(addr.sun_path)) return false;
        std::strncpy(addr.sun_path, socket_path_.c_str(), sizeof(addr.sun_path) - 1);
        if (::bind(server_fd_, reinterpret_cast<sockaddr*>(&addr), sizeof(addr)) != 0) return false;
        return ::listen(server_fd_, 1) == 0;
    }

    void accept_client() {
        sockaddr_un addr{};
        socklen_t len = sizeof(addr);
        const int fd = ::accept(server_fd_, reinterpret_cast<sockaddr*>(&addr), &len);
        if (fd >= 0) {
            std::lock_guard<std::mutex> lock(send_mutex_);
            client_fd_.store(fd, std::memory_order_release);
        }
    }

    void close_client() {
        std::lock_guard<std::mutex> lock(send_mutex_);
        const int fd = client_fd_.exchange(-1, std::memory_order_acq_rel);
        if (fd >= 0) ::close(fd);
    }

    void send_json(const std::string& json) {
        std::lock_guard<std::mutex> lock(send_mutex_);
        const int fd = client_fd_.load(std::memory_order_acquire);
        if (fd < 0) return;
        const std::string msg = json + "\n";
        const char* data = msg.data();
        std::size_t left = msg.size();
        while (left > 0) {
            const ssize_t n = ::send(fd, data, left, MSG_NOSIGNAL);
            if (n <= 0) return;
            data += n;
            left -= static_cast<std::size_t>(n);
        }
    }

    static std::optional<std::string> json_string(const std::string& line, const std::string& key) {
        const std::string needle = "\"" + key + "\":\"";
        auto pos = line.find(needle);
        if (pos == std::string::npos) return std::nullopt;
        pos += needle.size();
        const auto end = line.find('"', pos);
        if (end == std::string::npos) return std::nullopt;
        return line.substr(pos, end - pos);
    }

    void handle_command(const std::string& line) {
        const auto cmd = json_string(line, "cmd");
        if (!cmd) return;
        if (*cmd == "hello") {
            std::ostringstream s;
            s << "{\"type\":\"hello\",\"sample_rate\":" << sample_rate_
              << ",\"buffer_size\":" << buffer_size_ << "}";
            send_json(s.str());
        } else if (*cmd == "list_ports") {
            send_ports();
        } else if (*cmd == "set_input") {
            if (auto port = json_string(line, "port")) set_input(*port);
        } else if (*cmd == "set_output") {
            const auto left = json_string(line, "left");
            const auto right = json_string(line, "right");
            if (left && right) set_output(*left, *right);
        } else if (*cmd == "set_monitor") {
            if (auto gain = json_string(line, "gain")) {
                try { monitor_gain_.store(std::clamp(std::stof(*gain), 0.0f, 1.0f), std::memory_order_relaxed); }
                catch (...) {}
            }
            send_monitor_config();
        } else if (*cmd == "start_recording") {
            if (!running_.load(std::memory_order_acquire)) {
                send_json("{\"type\":\"recording_error\",\"message\":\"Start live audio before recording\"}");
            } else if (recording_session_open_.load(std::memory_order_acquire)) {
                send_json("{\"type\":\"recording_error\",\"message\":\"A recording is already active\"}");
            } else if (auto directory = json_string(line, "directory")) {
                std::string error;
                if (!recorder_.start(*directory, error)) {
                    send_json("{\"type\":\"recording_error\",\"message\":\"" + json_escape(error) + "\"}");
                } else {
                    recording_origin_frame_.store(analysis_frames_.load(std::memory_order_relaxed), std::memory_order_relaxed);
                    recording_session_open_.store(true, std::memory_order_release);
                    send_recording_status();
                }
            }
        } else if (*cmd == "stop_recording") {
            recorder_.stop();
            recording_session_open_.store(false, std::memory_order_release);
            send_recording_status();
        } else if (*cmd == "start") {
            ring_.clear();
            if (connected_output_left_.empty() || connected_output_right_.empty()) connect_default_output();
            running_.store(true, std::memory_order_release);
            send_json("{\"type\":\"state\",\"running\":true}");
        } else if (*cmd == "stop") {
            if (recording_session_open_.load(std::memory_order_acquire)) {
                recorder_.stop();
                recording_session_open_.store(false, std::memory_order_release);
                send_recording_status();
            }
            running_.store(false, std::memory_order_release);
            ring_.clear();
            send_json("{\"type\":\"state\",\"running\":false}");
        } else if (*cmd == "quit") {
            g_exit.store(true, std::memory_order_relaxed);
        }
    }

    void send_recording_status() {
        std::ostringstream s;
        s << "{\"type\":\"recording\",\"recording\":"
          << (recording_session_open_.load(std::memory_order_relaxed) ? "true" : "false")
          << ",\"active\":" << (recorder_.active() ? "true" : "false")
          << ",\"frames\":" << recorder_.frames_written()
          << ",\"dropped\":" << recorder_.dropped_frames()
          << ",\"error\":\"" << json_escape(recorder_.last_error()) << "\"}";
        send_json(s.str());
    }

    void send_monitor_config() {
        std::ostringstream s;
        s << std::fixed << std::setprecision(3)
          << "{\"type\":\"monitor_config\",\"gain\":" << monitor_gain_.load(std::memory_order_relaxed) << "}";
        send_json(s.str());
    }

    void send_output_status(bool connected, const std::string& message = {}) {
        std::ostringstream s;
        s << "{\"type\":\"output_connection\",\"connected\":" << (connected ? "true" : "false")
          << ",\"left\":\"" << json_escape(connected_output_left_) << "\""
          << ",\"right\":\"" << json_escape(connected_output_right_) << "\""
          << ",\"message\":\"" << json_escape(message) << "\"}";
        send_json(s.str());
    }

    bool connect_output_pair(const std::string& left, const std::string& right) {
        const char* source_left = jack_port_name(output_left_port_);
        const char* source_right = jack_port_name(output_right_port_);
        if (!source_left || !source_right || left.empty() || right.empty()) return false;
        if (!connected_output_left_.empty()) jack_disconnect(client_, source_left, connected_output_left_.c_str());
        if (!connected_output_right_.empty()) jack_disconnect(client_, source_right, connected_output_right_.c_str());
        connected_output_left_.clear();
        connected_output_right_.clear();
        const int lrc = jack_connect(client_, source_left, left.c_str());
        if (lrc != 0 && lrc != EEXIST) {
            send_output_status(false, "Could not connect left playback port");
            return false;
        }
        connected_output_left_ = left;
        const int rrc = jack_connect(client_, source_right, right.c_str());
        if (rrc != 0 && rrc != EEXIST) {
            jack_disconnect(client_, source_left, left.c_str());
            connected_output_left_.clear();
            send_output_status(false, "Could not connect right playback port");
            return false;
        }
        connected_output_right_ = right;
        send_output_status(true, "Playback output connected");
        return true;
    }

    void set_output(const std::string& left, const std::string& right) { connect_output_pair(left, right); }

    void connect_default_output() {
        const char** ports = jack_get_ports(client_, nullptr, JACK_DEFAULT_AUDIO_TYPE,
                                            JackPortIsPhysical | JackPortIsInput);
        if (!ports) { send_output_status(false, "No physical playback ports found"); return; }
        std::string left = ports[0] ? ports[0] : "";
        std::string right = ports[1] ? ports[1] : left;
        jack_free(ports);
        if (!left.empty()) connect_output_pair(left, right);
    }

    void send_ports() {
        const char** capture = jack_get_ports(client_, nullptr, JACK_DEFAULT_AUDIO_TYPE,
                                              JackPortIsPhysical | JackPortIsOutput);
        const char** playback = jack_get_ports(client_, nullptr, JACK_DEFAULT_AUDIO_TYPE,
                                               JackPortIsPhysical | JackPortIsInput);
        std::ostringstream s;
        s << "{\"type\":\"ports\",\"ports\":[";
        bool first = true;
        if (capture) for (std::size_t i = 0; capture[i]; ++i) {
            if (!first) s << ',';
            first = false;
            s << "\"" << json_escape(capture[i]) << "\"";
        }
        s << "],\"playback_ports\":[";
        first = true;
        if (playback) for (std::size_t i = 0; playback[i]; ++i) {
            if (!first) s << ',';
            first = false;
            s << "\"" << json_escape(playback[i]) << "\"";
        }
        s << "]}";
        if (capture) jack_free(capture);
        if (playback) jack_free(playback);
        send_json(s.str());
    }

    void set_input(const std::string& source) {
        const char* destination = jack_port_name(input_port_);
        if (!connected_source_.empty()) jack_disconnect(client_, connected_source_.c_str(), destination);
        const int rc = jack_connect(client_, source.c_str(), destination);
        if (rc == 0 || rc == EEXIST) connected_source_ = source;
        else send_json("{\"type\":\"error\",\"message\":\"Could not connect selected input port\"}");
    }

    void shutdown() {
        if (shutdown_.exchange(true)) return;
        running_.store(false);
        recording_session_open_.store(false, std::memory_order_release);
        recorder_.stop();
        if (analysis_thread_.joinable()) analysis_thread_.join();
        close_client();
        if (server_fd_ >= 0) { ::close(server_fd_); server_fd_ = -1; }
        ::unlink(socket_path_.c_str());
        if (client_) { jack_deactivate(client_); jack_client_close(client_); client_ = nullptr; }
    }

    std::string socket_path_;
    jack_client_t* client_{nullptr};
    jack_port_t* input_port_{nullptr};
    jack_port_t* output_left_port_{nullptr};
    jack_port_t* output_right_port_{nullptr};
    jack_nframes_t sample_rate_{48000};
    jack_nframes_t buffer_size_{0};
    SpscRing ring_;
    std::atomic<bool> running_{false};
    std::atomic<bool> shutdown_{false};
    std::atomic<std::uint64_t> xruns_{0};
    std::atomic<float> monitor_gain_{1.0f};
    std::atomic<std::uint64_t> analysis_frames_{0};
    std::atomic<std::uint64_t> recording_origin_frame_{0};
    std::atomic<bool> recording_session_open_{false};
    dodo::Recorder recorder_;
    std::thread analysis_thread_;
    int server_fd_{-1};
    std::atomic<int> client_fd_{-1};
    std::mutex send_mutex_;
    std::string command_buffer_;
    std::string connected_source_;
    std::string connected_output_left_;
    std::string connected_output_right_;
};

void signal_handler(int) { g_exit.store(true, std::memory_order_relaxed); }

} // namespace

int main(int argc, char** argv) {
    std::string socket_path;
    for (int i = 1; i + 1 < argc; ++i) {
        if (std::string(argv[i]) == "--socket") socket_path = argv[++i];
    }
    if (socket_path.empty()) {
        std::cerr << "Usage: dodo-pad-engine --socket PATH\n";
        return 2;
    }
    std::signal(SIGINT, signal_handler);
    std::signal(SIGTERM, signal_handler);
    Engine engine(socket_path);
    if (!engine.init()) return 1;
    engine.run();
    return 0;
}
