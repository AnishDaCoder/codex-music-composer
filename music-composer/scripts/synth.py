"""Render performed parts to aligned stems and a leveled stereo mix."""
import math, re
import numpy as np
import pretty_midi, tinysoundfont, soundfile as sf, pyloudnorm
from playing import EXPRESSION, PEDAL, PPQ, Clock
from reverb import reverberate
from sounds import BUNDLED as BANK, trims

RATE = 44100
# Low parts and kits stay clearer with less reverb.
SENDS = {'bass': .3, 'drums': .5}

def sampler(bank):
    s = tinysoundfont.Synth(samplerate=RATE)
    return s, s.sfload(str(bank))

def catalog(bank):
    s, i = sampler(bank)
    for p in range(128):
        print(p, s.sfpreset_name(i,0,p))
    for k in range(35,82):
        print('drum', k, pretty_midi.note_number_to_drum_name(k))

def play(part,bank,frame,n,trim=0):
    t,p,ch,pan,events=part
    s,i=sampler(bank)
    s.program_select(ch,i,0,p,ch==9)
    s.control_change(ch,10,pan)
    # TinySoundFont has no sustain pedal, so released keys wait here until it lifts.
    pedal, waiting = False, set()
    audio=np.zeros((n,2),np.float32)
    prev=0
    for tick,v,k,_ in events+[[None,0,0,0]]:
        pos=n if tick is None else frame(tick)
        if pos>prev:
            audio[prev:pos]=np.frombuffer(s.generate_simple(pos-prev),np.float32).reshape(-1,2)
        if tick is None: break
        if v==EXPRESSION: s.control_change(ch,11,k)
        elif v==PEDAL:
            pedal=k>=64
            if not pedal:
                for key in waiting: s.noteoff(ch,key)
                waiting.clear()
        elif v:
            if k in waiting:
                s.noteoff(ch,k)
                waiting.discard(k)
            s.noteon(ch,k,v)
        elif pedal: waiting.add(k)
        else: s.noteoff(ch,k)
        prev=pos
    audio*=10**((t.get('db',0)+trim)/20)
    if not np.any(audio): raise ValueError('Silent part '+t['name'])
    return audio

def write_wav(path,audio,subtype):
    # Buffered Python writes avoid the many small writes libsndfile makes on its own.
    with open(path,'wb') as f: sf.write(f,audio,RATE,format='WAV',subtype=subtype)

def scale_stems(paths,gain):
    # One at a time, since each stem of a long piece is tens of megabytes.
    for path in paths:
        stem=np.fromfile(path,np.float32).reshape(-1,2)
        stem*=gain
        write_wav(path,stem,'FLOAT')

def encode(path,mix):
    # Passing the path lets the encoder run without waiting for Python threads.
    sf.write(path,mix,RATE)
    return float(np.max(np.abs(sf.read(path,dtype='float32')[0])))

def synthesize(d,parts,out,bank,pool,mp3=True):
    """Write stems, the reverb and mix.wav, and optionally encode mix.mp3 in the pool.

    Return a function that waits for the pool and gives measured levels and warnings.
    """
    clock=Clock(d)
    frame=lambda tick: round(clock.elapsed(tick)*RATE/1e6/PPQ)
    n=frame(max(x[-1][-1][0] for x in parts))+round(d.get('tail',2)*RATE)
    mix=np.zeros((n,2),np.float32)
    space=d.get('reverb','none')
    send=None if space=='none' else np.zeros_like(mix)
    trim=trims(bank)
    stems=[]
    for j,part in enumerate(parts):
        t,p,ch,*_=part
        audio=play(part,bank,frame,n,0 if ch==9 else trim[p])
        mix+=audio
        if send is not None: send+=audio*t.get('reverb',SENDS.get('drums' if ch==9 else t.get('role'),1))
        path=out/(f'{j+1:02}-'+re.sub(r'[^\w -]','_',t['name'])[:60]+'.wav')
        # Raw samples hold the place of the stem until the mix gain is known.
        audio.tofile(path)
        stems.append(path)
    if send is not None and np.any(send):
        wet=reverberate(send,space,RATE)
        mix+=wet
        wet.tofile(out/'reverb.wav')
        stems.append(out/'reverb.wav')
    meter=pyloudnorm.Meter(RATE)
    level=meter.integrated_loudness(mix)
    peak=float(np.max(np.abs(mix)))
    gain=min(10**((d.get('lufs',-16)-level)/20),0.83/peak)
    if not math.isfinite(gain): raise ValueError('Check audio levels')
    mix*=gain
    mp3_peak=pool.submit(encode,out/'mix.mp3',mix) if mp3 else None
    loudness=pool.submit(meter.integrated_loudness,mix)
    scaled=pool.submit(scale_stems,stems,gain)
    write_wav(out/'mix.wav',mix,'PCM_24')
    tail=np.max(np.abs(mix[-2205:]))

    def finish():
        scaled.result()
        warnings=[]
        if tail>.002: warnings.append('Check release tail')
        if mp3 and mp3_peak.result()>=1: warnings.append('MP3 peak overload')
        levels=dict(seconds=n/RATE,bank=bank.name,peak_dbfs=20*math.log10(peak*gain),
                    lufs=float(loudness.result()))
        return levels,warnings
    return finish
