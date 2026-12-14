#include <aubio/aubio.h>
#include <samplerate.h>
#include <sndfile.h>

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <optional>
#include <sstream>
#include <string>
#include <vector>

namespace fs = std::filesystem;

namespace {
constexpr unsigned kAnalysisWin = 8192;
constexpr unsigned kAnalysisHop = 512;
constexpr float kSilenceDb = -55.0f;
constexpr float kMinHz = 65.0f;
constexpr float kMaxHz = 1200.0f;
constexpr int kAnalysisVersion = 2;

struct Options {
    std::string command;
    fs::path input;
    fs::path workspace;
    fs::path output;
    std::string format{"wav"};
    int sample_rate{48000};
};
struct Observation {
    std::uint64_t frame{0}; float hz{0}; float confidence{0}; float db{-90}; bool valid{false}; float midi{0};
};
struct NoteEvent {
    std::uint64_t start_frame{0}, end_frame{0}; int midi_note{-1}; std::string note; float mean_cents{0}; float confidence{0};
    std::string origin{"offline-detected"};
};

std::string json_escape(const std::string& s) {
    std::ostringstream out;
    for (char c : s) {
        switch (c) {
            case '\\': out << "\\\\"; break; case '"': out << "\\\""; break;
            case '\n': out << "\\n"; break; case '\r': out << "\\r"; break; case '\t': out << "\\t"; break;
            default: out << c; break;
        }
    }
    return out.str();
}
void emit(const std::string& type, const std::string& message, int percent=-1) {
    std::cout << "{\"type\":\"" << json_escape(type) << "\",\"message\":\"" << json_escape(message) << "\"";
    if (percent >= 0) std::cout << ",\"percent\":" << std::clamp(percent,0,100);
    std::cout << "}\n" << std::flush;
}
[[noreturn]] void fail(const std::string& m) { emit("error", m); std::exit(1); }
std::optional<std::string> value_after(int argc, char** argv, const std::string& key) {
    for (int i=2; i+1<argc; ++i) if (argv[i] == key) return std::string(argv[i+1]);
    return std::nullopt;
}
Options parse_options(int argc, char** argv) {
    if (argc < 2) fail("Usage: dodo-pad-offline analyse|export-audio [options]");
    Options o; o.command = argv[1];
    if (auto v=value_after(argc,argv,"--input")) o.input=*v;
    if (auto v=value_after(argc,argv,"--workspace")) o.workspace=*v;
    if (auto v=value_after(argc,argv,"--output")) o.output=*v;
    if (auto v=value_after(argc,argv,"--format")) o.format=*v;
    if (auto v=value_after(argc,argv,"--sample-rate")) o.sample_rate=std::max(8000,std::stoi(*v));
    if (o.command == "analyse") {
        if (o.input.empty() || o.workspace.empty()) fail("Analyse requires --input and --workspace");
    } else if (o.command == "export-audio") {
        if (o.input.empty() || o.output.empty()) fail("Audio export requires --input and --output");
        if (o.format != "wav" && o.format != "flac") fail("Export format must be wav or flac");
    } else fail("Unknown offline command");
    return o;
}
std::string note_name(int midi) {
    static constexpr std::array<const char*,12> n={"C","C#","D","D#","E","F","F#","G","G#","A","A#","B"};
    if (midi < 0) return "—";
    int pc=((midi%12)+12)%12; int oct=midi/12-1; return std::string(n[pc])+std::to_string(oct);
}
float dbfs(const float* samples, std::size_t n) {
    if (!n) return -90.0f;
    double sum=0;
    for(std::size_t i=0;i<n;++i) sum += double(samples[i])*samples[i];
    double rms=std::sqrt(sum/double(n)); return rms>1e-9 ? float(20.0*std::log10(rms)) : -90.0f;
}
void ensure_layout(const fs::path& root) {
    for (const char* name : {"audio","analysis"}) {
        std::error_code ec; fs::create_directories(root/name, ec); if(ec) fail("Could not create session workspace: "+ec.message());
    }
}
std::uint64_t normalize_audio(const fs::path& input_path, const fs::path& output_path, int target_rate) {
    SF_INFO in_info{}; SNDFILE* in=sf_open(input_path.string().c_str(),SFM_READ,&in_info);
    if(!in) fail(std::string("Could not open recording: ")+sf_strerror(nullptr));
    if(in_info.channels<=0||in_info.samplerate<=0){sf_close(in);fail("Recording has invalid audio metadata");}
    SF_INFO out_info{}; out_info.samplerate=target_rate; out_info.channels=1; out_info.format=SF_FORMAT_WAV|SF_FORMAT_FLOAT;
    fs::path tmp=output_path.string()+".tmp"; SNDFILE* out=sf_open(tmp.string().c_str(),SFM_WRITE,&out_info);
    if(!out){sf_close(in);fail("Could not create normalized audio");}
    constexpr sf_count_t kFrames=8192;
    std::vector<float> interleaved(std::size_t(kFrames)*std::size_t(in_info.channels));
    std::vector<float> mono{std::size_t(kFrames)}; std::vector<float> converted;
    double ratio=double(target_rate)/double(in_info.samplerate); int src_error=0; SRC_STATE* src=nullptr;
    if(in_info.samplerate!=target_rate){src=src_new(SRC_SINC_MEDIUM_QUALITY,1,&src_error); if(!src){sf_close(in);sf_close(out);fs::remove(tmp);fail(src_strerror(src_error));} converted.resize(std::size_t(std::ceil(kFrames*ratio))+2048u);}
    std::uint64_t written=0;
    while(true){
        sf_count_t got=sf_readf_float(in,interleaved.data(),kFrames); if(got<=0) break;
        for(sf_count_t f=0;f<got;++f){double sum=0;for(int ch=0;ch<in_info.channels;++ch)sum+=interleaved[std::size_t(f)*in_info.channels+ch];mono[std::size_t(f)]=float(sum/in_info.channels);}
        if(!src){auto n=sf_writef_float(out,mono.data(),got);if(n!=got){sf_close(in);sf_close(out);fs::remove(tmp);fail("Could not write normalized audio");}written+=std::uint64_t(n);}
        else { long off=0; while(off<got){SRC_DATA d{};d.data_in=mono.data()+off;d.input_frames=long(got-off);d.data_out=converted.data();d.output_frames=long(converted.size());d.src_ratio=ratio;int err=src_process(src,&d);if(err){src_delete(src);sf_close(in);sf_close(out);fs::remove(tmp);fail(src_strerror(err));}off+=d.input_frames_used;if(d.output_frames_gen>0){auto n=sf_writef_float(out,converted.data(),d.output_frames_gen);if(n!=d.output_frames_gen){src_delete(src);sf_close(in);sf_close(out);fs::remove(tmp);fail("Could not write resampled audio");}written+=std::uint64_t(n);}if(d.input_frames_used==0&&d.output_frames_gen==0)break;}}
    }
    if(src){while(true){SRC_DATA d{};d.data_out=converted.data();d.output_frames=long(converted.size());d.src_ratio=ratio;d.end_of_input=1;int err=src_process(src,&d);if(err){src_delete(src);sf_close(in);sf_close(out);fs::remove(tmp);fail(src_strerror(err));}if(d.output_frames_gen<=0)break;auto n=sf_writef_float(out,converted.data(),d.output_frames_gen);if(n!=d.output_frames_gen)fail("Could not flush resampled audio");written+=std::uint64_t(n);}src_delete(src);}
    sf_write_sync(out);sf_close(in);sf_close(out);std::error_code ec;fs::rename(tmp,output_path,ec);if(ec){fs::remove(tmp);fail("Could not finalize normalized audio: "+ec.message());}return written;
}
std::vector<Observation> analyse_pitch(const fs::path& audio_path,int sample_rate,std::uint64_t& total_frames){
    SF_INFO info{};SNDFILE* file=sf_open(audio_path.string().c_str(),SFM_READ,&info);if(!file)fail("Could not open normalized audio for analysis");
    total_frames=std::uint64_t(std::max<sf_count_t>(0,info.frames));
    aubio_pitch_t* pitch=new_aubio_pitch("yinfast",kAnalysisWin,kAnalysisHop,uint_t(sample_rate));if(!pitch){sf_close(file);fail("Could not initialize pitch detector");}
    aubio_pitch_set_unit(pitch,"Hz");aubio_pitch_set_tolerance(pitch,0.30f);aubio_pitch_set_silence(pitch,kSilenceDb);
    fvec_t* input=new_fvec(kAnalysisHop);fvec_t* output=new_fvec(1);std::vector<float> block(kAnalysisHop,0.0f);std::vector<Observation> obs;std::uint64_t frame=0;int last=-1;
    while(true){sf_count_t got=sf_readf_float(file,block.data(),kAnalysisHop);if(got<=0)break;if(got<sf_count_t(kAnalysisHop))std::fill(block.begin()+got,block.end(),0.0f);for(unsigned i=0;i<kAnalysisHop;++i)input->data[i]=block[i];aubio_pitch_do(pitch,input,output);float hz=output->data[0],conf=aubio_pitch_get_confidence(pitch),level=dbfs(block.data(),std::size_t(got));Observation o{};o.frame=frame;o.hz=hz;o.confidence=conf;o.db=level;o.valid=std::isfinite(hz)&&hz>=kMinHz&&hz<=kMaxHz&&level>=kSilenceDb;o.midi=o.valid?69.0f+12.0f*std::log2(hz/440.0f):0.0f;obs.push_back(o);frame+=std::uint64_t(got);int p=total_frames?int((frame*80u)/total_frames):80;if(p!=last&&p%2==0){emit("progress","Analysing pitch",std::min(80,p));last=p;}}
    del_fvec(input);del_fvec(output);del_aubio_pitch(pitch);sf_close(file);return obs;
}
std::vector<NoteEvent> segment_notes(const std::vector<Observation>& obs,std::uint64_t total_frames){
    if(obs.empty()) return {};
    std::vector<int> smoothed(obs.size(),-1);
    for(std::size_t i=0;i<obs.size();++i){if(!obs[i].valid)continue;std::vector<float> n;std::size_t b=i>3?i-3:0,e=std::min(obs.size(),i+4);for(std::size_t j=b;j<e;++j)if(obs[j].valid)n.push_back(obs[j].midi);if(n.size()<3)continue;std::sort(n.begin(),n.end());smoothed[i]=int(std::lround(n[n.size()/2]));}
    struct Run{std::size_t begin,end;int note;};std::vector<Run> runs;for(std::size_t i=0;i<smoothed.size();){if(smoothed[i]<0){++i;continue;}int note=smoothed[i];std::size_t j=i+1;while(j<smoothed.size()&&smoothed[j]==note)++j;if(j-i>=3)runs.push_back({i,j,note});i=j;}
    std::vector<Run> merged;for(const auto&r:runs){if(!merged.empty()&&merged.back().note==r.note&&r.begin<=merged.back().end+2)merged.back().end=r.end;else merged.push_back(r);}
    std::vector<NoteEvent> notes;for(const auto&r:merged){NoteEvent n{};n.start_frame=obs[r.begin].frame;n.end_frame=std::min<std::uint64_t>(total_frames,obs[r.end-1].frame+kAnalysisHop);n.midi_note=r.note;n.note=note_name(r.note);double cs=0,cf=0;std::size_t c=0;double target=440.0*std::pow(2.0,(r.note-69)/12.0);for(std::size_t j=r.begin;j<r.end;++j){if(!obs[j].valid||obs[j].hz<=0)continue;cs+=1200.0*std::log2(obs[j].hz/target);cf+=obs[j].confidence;++c;}n.mean_cents=c?float(cs/c):0;n.confidence=c?float(cf/c):0;notes.push_back(n);}return notes;
}
void write_pitch_jsonl(const fs::path& path,const std::vector<Observation>& obs){std::ofstream out(path,std::ios::trunc);if(!out)fail("Could not write pitch analysis");out<<std::fixed<<std::setprecision(6);for(const auto&o:obs)out<<"{\"frame\":"<<o.frame<<",\"hz\":"<<o.hz<<",\"confidence\":"<<o.confidence<<",\"level_db\":"<<o.db<<",\"voiced\":"<<(o.valid?"true":"false")<<"}\n";}
void write_notes_json(const fs::path& path,const std::vector<NoteEvent>& notes){std::ofstream out(path,std::ios::trunc);if(!out)fail("Could not write notes");out<<"[\n"<<std::fixed<<std::setprecision(4);for(std::size_t i=0;i<notes.size();++i){const auto&n=notes[i];out<<"  {\"start_frame\": "<<n.start_frame<<", \"end_frame\": "<<n.end_frame<<", \"note\": \""<<json_escape(n.note)<<"\", \"midi_note\": "<<n.midi_note<<", \"mean_cents\": "<<n.mean_cents<<", \"confidence\": "<<n.confidence<<", \"origin\": \""<<n.origin<<"\"}"<<(i+1<notes.size()?",":"")<<"\n";}out<<"]\n";}
void write_notes_tsv(const fs::path& path,const std::vector<NoteEvent>& notes){std::ofstream out(path,std::ios::trunc);if(!out)fail("Could not write note cache");out<<"start_frame\tend_frame\tmidi_note\tnote\tmean_cents\tconfidence\torigin\n"<<std::fixed<<std::setprecision(6);for(const auto&n:notes)out<<n.start_frame<<'\t'<<n.end_frame<<'\t'<<n.midi_note<<'\t'<<n.note<<'\t'<<n.mean_cents<<'\t'<<n.confidence<<'\t'<<n.origin<<'\n';}
int export_format(const std::string& f){return f=="flac"?(SF_FORMAT_FLAC|SF_FORMAT_PCM_24):(SF_FORMAT_WAV|SF_FORMAT_FLOAT);}
void copy_export_audio(const fs::path& source,const fs::path& output,const std::string& format){SF_INFO in_info{};SNDFILE* in=sf_open(source.string().c_str(),SFM_READ,&in_info);if(!in)fail("Could not open source audio");SF_INFO out_info{};out_info.samplerate=in_info.samplerate;out_info.channels=in_info.channels;out_info.format=export_format(format);SNDFILE*out=sf_open(output.string().c_str(),SFM_WRITE,&out_info);if(!out){sf_close(in);fail("Could not create audio export");}constexpr sf_count_t k=8192;std::vector<float>b(std::size_t(k)*std::size_t(std::max(1,in_info.channels)));while(true){sf_count_t got=sf_readf_float(in,b.data(),k);if(got<=0)break;if(sf_writef_float(out,b.data(),got)!=got){sf_close(in);sf_close(out);fail("Could not write audio export");}}sf_write_sync(out);sf_close(in);sf_close(out);}
}

int main(int argc,char**argv){
    const Options o=parse_options(argc,argv);
    if(o.command=="export-audio") { emit("progress","Writing audio",50); copy_export_audio(o.input,o.output,o.format); emit("complete","Audio export complete",100); return 0; }
    ensure_layout(o.workspace); const fs::path original=o.workspace/"audio"/"original.wav";
    emit("progress","Preparing recording",5); std::uint64_t frames=normalize_audio(o.input,original,o.sample_rate);
    std::uint64_t analysed_frames=0; auto obs=analyse_pitch(original,o.sample_rate,analysed_frames); auto notes=segment_notes(obs,analysed_frames);
    emit("progress","Writing pitch analysis",90); write_pitch_jsonl(o.workspace/"analysis"/"pitch.jsonl",obs); write_notes_json(o.workspace/"analysis"/"notes.json",notes); write_notes_tsv(o.workspace/"analysis"/"notes.tsv",notes);
    std::cout<<"{\"type\":\"complete\",\"percent\":100,\"sample_rate\":"<<o.sample_rate<<",\"frames\":"<<frames<<",\"lead_events\":"<<notes.size()<<",\"analysis_version\":"<<kAnalysisVersion<<"}\n"<<std::flush;
    return 0;
}
