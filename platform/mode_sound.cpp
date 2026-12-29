// The Miles calls that the client makes, played by Web Audio on the page's thread.
// Volumes run from 0 to 127. Statuses are done (2), playing (4) and stopped (8).
#include "mode_files.h"
#include "Resource/Audio/MilesRuntime.h"
#include <emscripten.h>
#include <algorithm>
#include <cmath>
#include <vector>

EM_JS(int,soundLoad,(const void* data,unsigned size),{ return Module['sound'].load(HEAPU8.slice(data,data+size)); });
EM_JS(void,soundRelease,(int sample),{ Module['sound'].release(sample); });
EM_JS(int,soundPlay,(int sample,double gain,double position,int music,int loop),{
    return Module['sound'].play(sample,gain,position,!!music,!!loop);
});
EM_JS(int,soundPlaying,(int voice),{ return Module['sound'].playing(voice) ? 1 : 0; });
EM_JS(void,soundStop,(int voice),{ Module['sound'].stop(voice); });
EM_JS(void,soundGain,(int voice,double gain),{ Module['sound'].gain(voice,gain); });
EM_JS(void,soundPause,(int voice,int paused),{ Module['sound'].pause(voice,!!paused); });

namespace {
constexpr unsigned done=2, playing=4, stopped=8;
constexpr MilesProvider positional=1;
int device,listenerObject;
float forwardX=0,forwardZ=1;

struct Voice {
    int sample=0,voice=0,volume=127,loops=1;
    bool owned=false,paused=false;
    float x=0,y=0,z=0,maximum=200,minimum=1;
    void stop() { if (voice) soundStop(voice); voice=0; }
    void start(double gain,double position,bool music) {
        stop();
        if (sample) voice=soundPlay(sample,gain,position,music,loops==0);
    }
    unsigned status() const { return voice && soundPlaying(voice) ? (paused ? stopped : playing) : done; }
    ~Voice() { stop(); if (owned && sample) soundRelease(sample); }
};
Voice* get(void* handle) { return static_cast<Voice*>(handle); }
double level(int volume) { return std::clamp(volume,0,127)/127.0; }
}

extern "C" {
const char* AIL_set_redist_directory(const char* directory) { return directory; }
int AIL_startup() { return 1; }
void AIL_shutdown() {}
int AIL_set_preference(unsigned,int) { return 0; }
void* AIL_open_digital_driver(unsigned,int,int,unsigned) { return &device; }
void AIL_close_digital_driver(void*) {}

void* AIL_allocate_sample_handle(void*) { return new Voice; }
void AIL_release_sample_handle(void* sample) { delete get(sample); }
void AIL_init_sample(void* sample) { get(sample)->stop(); *get(sample)={}; }
int AIL_set_sample_file(void* sample,const void* data,int) {
    if (!data) return 0;
    get(sample)->sample=*static_cast<const int*>(data);
    return 1;
}
unsigned AIL_sample_status(void* sample) { return get(sample)->status(); }
void AIL_set_sample_volume(void* sample,int volume) { get(sample)->volume=volume; }
void AIL_start_sample(void* sample) { get(sample)->start(level(get(sample)->volume),0,false); }
void AIL_end_sample(void* sample) { get(sample)->stop(); }

int AIL_enumerate_3D_providers(MilesEnumeration* next,MilesProvider* provider,const char** name) {
    if ((*next)++) return 0;
    *provider=positional;
    *name="Miles Fast 2D Positional Audio";
    return 1;
}
int AIL_open_3D_provider(MilesProvider) { return 0; }
void AIL_close_3D_provider(MilesProvider) {}
// The browser mixes for its own output device, and has no reverberation rooms.
int AIL_3D_speaker_type(MilesProvider) { return -1; }
void AIL_set_3D_speaker_type(MilesProvider,int) {}
int AIL_3D_room_type(void*) { return -1; }
void AIL_set_3D_room_type(void*,int) {}
void* AIL_open_3D_listener(MilesProvider) { return &listenerObject; }
void AIL_close_3D_listener(void*) {}
void* AIL_allocate_3D_sample_handle(MilesProvider) { return new Voice; }
void AIL_release_3D_sample_handle(void* sample) { delete get(sample); }
int AIL_set_3D_sample_file(void* sample,const void* data) { return AIL_set_sample_file(sample,data,0); }
unsigned AIL_3D_sample_status(void* sample) { return get(sample)->status(); }
void AIL_set_3D_sample_volume(void* sample,int volume) { get(sample)->volume=volume; }
void AIL_set_3D_sample_effects_level(void*,float) {}
void AIL_set_3D_sample_distances(void* sample,float maximum,float minimum) {
    get(sample)->maximum=maximum; get(sample)->minimum=minimum;
}
void AIL_set_3D_position(void* sample,float x,float y,float z) {
    get(sample)->x=x; get(sample)->y=y; get(sample)->z=z;
}
// One-shot sources radiate evenly, so only the listener's direction matters.
void AIL_set_3D_orientation(void* object,float x,float,float z,float,float,float) {
    if (object==&listenerObject) {forwardX=x;forwardZ=z;}
}
void AIL_start_3D_sample(void* sample) {
    auto& source=*get(sample);
    const double distance=std::sqrt(double(source.x)*source.x+double(source.y)*source.y+double(source.z)*source.z);
    if (distance>=source.maximum) return source.stop();
    const double gain=level(source.volume)*(distance>source.minimum ? source.minimum/distance : 1);
    // Miles is left-handed: with y up, right is (forward z, 0, -forward x).
    const double position=distance>0 ? (source.x*forwardZ-source.z*forwardX)/distance : 0;
    source.start(gain,std::clamp(position,-1.0,1.0),false);
}
void AIL_end_3D_sample(void* sample) { get(sample)->stop(); }

void* AIL_open_stream(void*,const char* name,int) {
    auto* file=web::openFile(name,"rb");
    if (!file) return nullptr;
    std::vector<unsigned char> bytes;
    unsigned char chunk[65536];
    while (const auto size=std::fread(chunk,1,sizeof(chunk),file)) bytes.insert(bytes.end(),chunk,chunk+size);
    const bool failed=std::ferror(file) || bytes.empty();
    std::fclose(file);
    if (failed) return nullptr;
    auto* stream=new Voice;
    stream->sample=soundLoad(bytes.data(),bytes.size());
    stream->owned=true;
    return stream;
}
// Native callers pass the null stream of a missing file to every call below.
void AIL_close_stream(void* stream) { delete get(stream); }
unsigned AIL_stream_status(void* stream) { return stream ? get(stream)->status() : done; }
void AIL_set_stream_loop_count(void* stream,int count) { if (stream) get(stream)->loops=count; }
int AIL_stream_volume(void* stream) { return stream ? get(stream)->volume : 0; }
void AIL_set_stream_volume(void* stream,int volume) {
    if (!stream) return;
    get(stream)->volume=volume;
    if (get(stream)->voice) soundGain(get(stream)->voice,level(volume));
}
void AIL_start_stream(void* stream) {
    if (!stream) return;
    get(stream)->paused=false;
    get(stream)->start(level(get(stream)->volume),0,true);
}
void AIL_pause_stream(void* stream,int paused) {
    if (!stream) return;
    get(stream)->paused=paused!=0;
    if (get(stream)->voice) soundPause(get(stream)->voice,paused);
}

// Every wave keeps its encoded bytes on the page, which decodes them. The client
// holds only this identifier, so all files take the native compressed path.
int AIL_file_type(const void*,unsigned) { return AILFILETYPE_MPEG_L3_AUDIO; }
int AIL_decompress_ASI(const void* data,unsigned size,const char*,void** output,unsigned*,void*) {
    *output=size ? new int(soundLoad(data,size)) : nullptr;
    return *output!=nullptr;
}
int AIL_WAV_info(const void*,MilesSoundInfo*) { return 0; }
int AIL_decompress_ADPCM(const MilesSoundInfo*,void** output,unsigned*) { *output=nullptr; return 0; }
void AIL_mem_free_lock(void* data) {
    soundRelease(*static_cast<int*>(data));
    delete static_cast<int*>(data);
}
}
