"""Render an editable JSON arrangement. Times are quarter notes."""
import argparse, json, math, random, re, shutil
from pathlib import Path
import numpy as np
import mido, pretty_midi, tinysoundfont, soundfile as sf, pyloudnorm
import music21 as m
from musicianship import validate, performance, expression
from schema import require

RATE, PPQ = 44100, 960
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

def arrange(d, out):
    rng = random.Random(d.get('seed', 31))
    bpm = d['bpm']
    num, den = map(int,d.get('meter','4/4').split('/'))
    bar = 4*num/den
    ticks = lambda b: round(PPQ*b)
    midi = mido.MidiFile(ticks_per_beat=PPQ)
    meta = midi.add_track()
    meta.append(mido.MetaMessage('set_tempo',tempo=mido.bpm2tempo(bpm)))
    meta.append(mido.MetaMessage('time_signature',numerator=num,denominator=den))
    score = m.stream.Score()
    score.metadata = m.metadata.Metadata()
    score.metadata.title = d.get('title','Study')
    score.metadata.composer = d.get('composer',' ')
    chans = iter([n for n in range(16) if n!=9])
    warnings, parts = [], []
    drum_used = False
    for j,t in enumerate(d['tracks']):
        name,p = t['name'],t['program']
        kit = p=='drums'
        if kit and drum_used: raise ValueError('Combine kit hits on one track')
        drum_used |= kit
        if kit: p=0
        ch = 9 if kit else next(chans,None)
        if ch is None: raise ValueError('Maximum 15 pitched tracks per MIDI port')
        pan = t.get('pan',64)
        mt = midi.add_track('Part '+str(j+1))
        mt.name = name.encode('ascii','replace').decode()
        mt.append(mido.Message('program_change',channel=ch,program=p))
        mt.append(mido.Message('control_change',channel=ch,control=10,value=pan))
        part = m.stream.Part(id='P'+str(j+1))
        inst = m.instrument.Percussion() if kit else m.instrument.instrumentFromMidiProgram(p)
        inst.transposition = None
        part.insert(0,inst)
        part.partName = name
        part.insert(0,m.meter.TimeSignature(f'{num}/{den}'))
        part.insert(0,m.key.KeySignature(d.get('fifths',0)))
        if j==0: part.insert(0,m.tempo.MetronomeMark(number=bpm))
        offsets={}
        solo=t.get('solo',p in [56,57,58,60] or 64<=p<=79)
        last_solo=None
        groups, events, bars, last = {}, [], {}, {}
        for row in sorted(t['notes'],key=lambda r:r[0]):
            b,dur,key,v,*shift = row
            k = pretty_midi.note_name_to_number(key) if isinstance(key,str) else key
            if b<0 or dur<=0 or not 0<=k<=127 or not 1<=v<=127: raise ValueError(row)
            if kit and not 35<=k<=81: warnings.append(f'{name} check kit mapping {k}')
            if not kit and inst.lowestNote and k<inst.lowestNote.midi: warnings.append(f'{name} low note {k}')
            if not kit and inst.highestNote and k>inst.highestNote.midi: warnings.append(f'{name} high note {k}')
            groups.setdefault((b,dur),[]).append(k)
            bars.setdefault(int(b/bar),[]).append((round(b%bar,4),k,dur))
            offset,vel=performance(t,b,k,v,(shift or [0])[0],bar,bpm,rng,offsets,d.get('meter','4/4'))

            start = max(0,ticks(b+offset))
            end = start+max(1,ticks(dur*t.get('gate',1)))
            if solo and last_solo and last_solo[0]>start and last_solo[3]<start:
                last_solo[0]=start
            if k in last and last[k][0]>start:
                if start<=last[k][3]: raise ValueError(f'Duplicate attack {name} {row}')
                last[k][0]=start
                warnings.append(f'{name} shortened repeated pitch {k}')

            last[k]=[end,0,k,start]
            if solo: last_solo=last[k]
            events.extend([[start,vel,k,start],last[k]])
        if not events: raise ValueError('Empty part '+name)
        if len(bars)>=4 and len(set(map(tuple,bars.values())))<=len(bars)/3:
            warnings.append(name+' repeats frequently. Check musical intent.')
        for (b,dur),ks in groups.items():
            if kit:
                hits=[]
                for k in ks:
                    hit=m.note.Unpitched()
                    loc={35:'F4',36:'F4',38:'C5',40:'C5',42:'G5',44:'D4',46:'G5',49:'A5',51:'F5',41:'A4',43:'B4',45:'D5',47:'E5',48:'E5',50:'F5'}.get(k,'D5')
                    hit.displayStep,hit.displayOctave=loc[0],int(loc[1])
                    if k in (42,44,46,49,51): hit.notehead='x'
                    try: hit.storedInstrument=m.midi.percussion.PercussionMapper().midiPitchToInstrument(k)
                    except m.exceptions21.Music21Exception: pass
                    hits.append(hit)
                obj=hits[0] if len(hits)==1 else m.percussion.PercussionChord(hits)
            else: obj=m.note.Note(ks[0]) if len(ks)==1 else m.chord.Chord(ks)
            obj.quarterLength=dur
            part.insert(b,obj)
        part.insert(0,m.clef.PercussionClef() if kit else m.clef.bestClef(part))
        score.insert(0,part)
        expression(t,events,PPQ)
        events.sort()
        prev=0
        for tick,v,k,_ in events:
            if v==-1:
                mt.append(mido.Message('control_change',channel=ch,control=11,value=k,time=tick-prev))
                prev=tick
                continue
            mt.append(mido.Message('note_on' if v else 'note_off',channel=ch,note=k,velocity=v,time=tick-prev))
            prev=tick
        parts.append((t,p,ch,pan,events))
    midi.save(out/'performance.mid')
    score.write('musicxml',fp=str(out/'score.musicxml'))
    return parts, sorted(set(warnings))

def render(d,out,bank,revise=True):
    require(d)
    lanes=validate(d)
    out.mkdir(parents=True,exist_ok=False)
    try: return produce(d,out,bank,revise,lanes)
    except BaseException:
        shutil.rmtree(out)
        raise

def produce(d,out,bank,revise,lanes):
    parts,warnings=arrange(d,out)
    frame=lambda tick: round(tick*RATE*mido.bpm2tempo(d['bpm'])/1e6/PPQ)
    n=frame(max(x[-1][-1][0] for x in parts))+round(d.get('tail',2)*RATE)
    mix=np.zeros((n,2),np.float32)
    stems=[]
    for j,(t,p,ch,pan,events) in enumerate(parts):
        s,i=sampler(bank)
        s.program_select(ch,i,0,p,ch==9)
        s.control_change(ch,10,pan)
        audio=np.zeros_like(mix)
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
        mix+=audio
        path=out/(f'{j+1:02}-'+re.sub(r'[^\w -]','_',t['name'])[:60]+'.wav')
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
    report=dict(seconds=n/RATE,bank=bank.name,peak_dbfs=20*math.log10(peak*gain),
                lufs=float(meter.integrated_loudness(mix)),warnings=warnings)
    for name,data in [('report',report),('arrangement',d)]:
        (out/(name+'.json')).write_text(json.dumps(data,indent=2),encoding='utf8')
    from quality import review, score_review
    qa=review(out/'mix.wav',d['bpm'])
    findings,changes,alternative=score_review(d)
    qa['lanes']=lanes
    qa['performance']=findings
    qa['renderer_warnings']=warnings
    if revise and changes:
        qa['proposed_edits']=changes
        try:
            revised=render(alternative,out/'candidate',bank,revise=False)
            qa['comparison']=dict(remaining=revised['performance'],
                new_flags=sorted(set(revised['flags'])-set(qa['flags'])),
                seconds_change=round(revised['seconds']-qa['seconds'],5),
                new_performance_issues=sorted(set(revised['performance'])-set(findings)))
        except (ValueError,RuntimeError) as error:
            qa['candidate_error']=str(error)
    (out/'quality.json').write_text(json.dumps(qa,indent=2,allow_nan=False),encoding='utf8')
    print(report,qa['flags'],findings, 'Review '+str(out/'quality.json'))
    return qa

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',help='JSON path or list')
    parser.add_argument('output',nargs='?')
    parser.add_argument('--bank',type=Path,default=BANK)
    parser.add_argument('--no-revision',action='store_true')
    a=parser.parse_args()
    if a.source=='list': catalog(a.bank)
    elif not a.output: parser.error('Supply a new output folder')
    else: render(json.loads(Path(a.source).read_text(encoding='utf-8-sig')),Path(a.output),a.bank,not a.no_revision)





