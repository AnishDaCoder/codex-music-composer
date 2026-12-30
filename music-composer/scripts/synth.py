"""Render performed parts to aligned stems and a leveled stereo mix."""
import math, re
from pathlib import Path
import numpy as np
import mido, pretty_midi, tinysoundfont, soundfile as sf, pyloudnorm
from export import PPQ

RATE = 44100
BANK = Path(pretty_midi.__file__).with_name("TimGM6mb.sf2")

def sampler(bank):
    s = tinysoundfont.Synth(samplerate=RATE)
    return s, s.sfload(str(bank))

def catalog(bank):
    s, i = sampler(bank)
    for p in range(128):
        print(p, s.sfpreset_name(i,0,p))
    for k in range(35,82):
        print('drum', k, pretty_midi.note_number_to_drum_name(k))

def play(part,bank,frame,n):
    t,p,ch,pan,events=part
    s,i=sampler(bank)
    s.program_select(ch,i,0,p,ch==9)
    s.control_change(ch,10,pan)
    audio=np.zeros((n,2),np.float32)
    prev=0
    for tick,v,k,_ in events+[[None,0,0,0]]:
        pos=n if tick is None else frame(tick)
        if pos>prev:
            audio[prev:pos]=np.frombuffer(s.generate_simple(pos-prev),np.float32).reshape(-1,2)
        if tick is None: break
        if v==-1: s.control_change(ch,11,k)
        elif v: s.noteon(ch,k,v)
        else: s.noteoff(ch,k)
        prev=pos
    audio*=10**(t.get('db',0)/20)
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
    """Write stems and mix.wav, and optionally encode mix.mp3 in the pool.

    Return a function that waits for the pool and gives measured levels and warnings.
    """
    frame=lambda tick: round(tick*RATE*mido.bpm2tempo(d['bpm'])/1e6/PPQ)
    n=frame(max(x[-1][-1][0] for x in parts))+round(d.get('tail',2)*RATE)
    mix=np.zeros((n,2),np.float32)
    stems=[]
    for j,part in enumerate(parts):
        audio=play(part,bank,frame,n)
        mix+=audio
        path=out/(f'{j+1:02}-'+re.sub(r'[^\w -]','_',part[0]['name'])[:60]+'.wav')
        # Raw samples hold the place of the stem until the mix gain is known.
        audio.tofile(path)
        stems.append(path)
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
