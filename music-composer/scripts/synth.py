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

def synthesize(d,parts,out,bank):
    """Write stems, mix.wav and mix.mp3. Return measured levels and warnings."""
    frame=lambda tick: round(tick*RATE*mido.bpm2tempo(d['bpm'])/1e6/PPQ)
    n=frame(max(x[-1][-1][0] for x in parts))+round(d.get('tail',2)*RATE)
    mix=np.zeros((n,2),np.float32)
    stems, warnings = [], []
    for j,part in enumerate(parts):
        audio=play(part,bank,frame,n)
        mix+=audio
        path=out/(f'{j+1:02}-'+re.sub(r'[^\w -]','_',part[0]['name'])[:60]+'.wav')
        sf.write(path,audio,RATE,subtype='FLOAT')
        stems.append(path)
    meter=pyloudnorm.Meter(RATE)
    level=meter.integrated_loudness(mix)
    peak=float(np.max(np.abs(mix)))
    gain=min(10**((d.get('lufs',-16)-level)/20),0.83/peak)
    if not math.isfinite(gain): raise ValueError('Check audio levels')
    mix*=gain
    for path in stems:
        stem=sf.read(path,dtype='float32')[0]*gain
        sf.write(path,stem,RATE,subtype='FLOAT')
    sf.write(out/'mix.wav',mix,RATE,subtype='PCM_24')
    sf.write(out/'mix.mp3',mix,RATE)
    if np.max(np.abs(mix[-2205:]))>.002: warnings.append('Check release tail')
    if np.max(np.abs(sf.read(out/'mix.mp3',dtype='float32')[0]))>=1: warnings.append('MP3 peak overload')
    levels=dict(seconds=n/RATE,bank=bank.name,peak_dbfs=20*math.log10(peak*gain),
                lufs=float(meter.integrated_loudness(mix)))
    return levels,warnings
