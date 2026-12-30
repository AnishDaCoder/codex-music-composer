"""Write the performance MIDI and MusicXML score for an arrangement."""
import random
from copy import deepcopy
from functools import lru_cache
import mido, pretty_midi
import music21 as m
from musicianship import performance, expression
from playing import EXPRESSION, PEDAL, PPQ, Clock, Swing, pedal_events

def tempo_marks(d, part):
    """Print the opening tempo, later changes and the swing feel above the first part."""
    beat, bpm = 0, d['bpm']
    part.insert(0,m.tempo.MetronomeMark(number=bpm))
    if d.get('swing',.5)>.5:
        part.insert(0,m.expressions.TextExpression('Swing 16ths' if d.get('swing_grid',8)==16 else 'Swing 8ths'))
    end=max(row[0]+row[1] for t in d['tracks'] for row in t['notes'])
    for at,target,*ramp in d.get('tempo',[]):
        if ramp and target!=bpm and beat<end:
            part.insert(beat,m.expressions.TextExpression('accel.' if target>bpm else 'rit.'))
        if target!=bpm and at<end: part.insert(at,m.tempo.MetronomeMark(number=target))
        beat,bpm=at,target

@lru_cache(maxsize=4096)
def spelled_chord(keys):
    """Spell a chord once. music21 tries every enharmonic combination, which is slow."""
    return m.chord.Chord(keys)

def arrange(d, out):
    rng = random.Random(d.get('seed', 31))
    clock = Clock(d)
    num, den = map(int,d.get('meter','4/4').split('/'))
    bar = 4*num/den
    ticks = lambda b: round(PPQ*b)
    midi = mido.MidiFile(ticks_per_beat=PPQ)
    meta = midi.add_track()
    meta.append(mido.MetaMessage('set_tempo',tempo=clock.tempos[0]))
    meta.append(mido.MetaMessage('time_signature',numerator=num,denominator=den))
    for before,tick,tempo in zip(clock.ticks,clock.ticks[1:],clock.tempos[1:]):
        meta.append(mido.MetaMessage('set_tempo',tempo=tempo,time=tick-before))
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
        if j==0: tempo_marks(d,part)
        # A locked part keeps its written timing unless it asks for swing itself.
        swing=Swing(t.get('swing',.5 if t.get('locked') else d.get('swing',.5)),d.get('swing_grid',8))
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
            offset,vel=performance(t,b,k,v,(shift or [0])[0],bar,clock.bpm_at(b),rng,offsets,d.get('meter','4/4'))
            played,length=swing.note(b,dur)
            start = max(0,ticks(played+offset))
            end = start+max(1,ticks(length*t.get('gate',1)))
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
            else: obj=m.note.Note(ks[0]) if len(ks)==1 else deepcopy(spelled_chord(tuple(ks)))
            obj.quarterLength=dur
            part.insert(b,obj)
        part.insert(0,m.clef.PercussionClef() if kit else m.clef.bestClef(part))
        score.insert(0,part)
        expression(t,events,PPQ)
        events+=pedal_events(t,d,clock,swing)
        events.sort()
        prev=0
        for tick,v,k,_ in events:
            if v in (PEDAL,EXPRESSION):
                message=mido.Message('control_change',channel=ch,control=64 if v==PEDAL else 11,value=k)
            else: message=mido.Message('note_on' if v else 'note_off',channel=ch,note=k,velocity=v)
            mt.append(message.copy(time=tick-prev))
            prev=tick
        parts.append((t,p,ch,pan,events))
    midi.save(out/'performance.mid')
    score.write('musicxml',fp=str(out/'score.musicxml'))
    return parts, sorted(set(warnings))
