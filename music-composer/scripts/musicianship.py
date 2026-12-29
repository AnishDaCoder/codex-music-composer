"""Validate written parts and shape a separate reproducible performance."""
from math import sin, pi
from collections import defaultdict
import pretty_midi as pm
import music21 as m

LANES={'bass':(24,48),'chords':(48,67),'pad':(48,67),'lead':(67,84)}
HARMONY_STYLES=('functional','flexible')

def midi(k):
    return pm.note_name_to_number(k) if isinstance(k,str) else k

def plan(d):
    changes=d.get('harmony',[])
    if not changes: return []
    if not d.get('key'): raise ValueError('Set key for the Roman numeral plan')
    key=m.key.Key(d['key'])
    if d.setdefault('fifths',key.sharps)!=key.sharps: raise ValueError('Key signature mismatch')
    functional=d.get('harmony_style','functional')=='functional'
    result=[]
    for beat,figure in changes:
        if (not result and beat!=0) or (result and beat<=result[-1][0]):
            raise ValueError('Start harmony at zero and use increasing beats')
        rn=m.roman.RomanNumeral(figure,key)
        function={1:'T',2:'P',3:'T',4:'P',5:'D',6:'T',7:'D'}[rn.scaleDegree]
        if rn.secondaryRomanNumeral: function='D'
        if result:
            prev=result[-1][1]
            if prev.secondaryRomanNumeral:
                if rn.root().pitchClass!=prev.secondaryRomanNumeral.root().pitchClass:
                    raise ValueError(f'Unresolved applied chord at {beat}')
            elif functional and result[-1][2]=='D' and (function=='P' or rn.scaleDegree==3):
                raise ValueError(f'Resolve dominant before predominant at {beat}')
        result.append((beat,rn,function))
    return result

def check_voicing(t,groups,changes):
    if not changes: raise ValueError(t['name']+' requires a key and harmony plan')
    # Reconstruct broken voicings within each planned change.
    broken=defaultdict(list)
    for b,keys in groups.items():
        start=next(c[0] for c in reversed(changes) if c[0]<=b)
        broken[start].extend(keys)
    if all(len(g)==1 for g in groups.values()):
        groups={b:sorted(set(g)) for b,g in broken.items()}
    prev=None; roots=0
    for beat,ks in sorted(groups.items()):
        _,rn,_=next(c for c in reversed(changes) if c[0]<=beat)
        pcs=set(rn.pitchClasses)
        label=f"{t['name']} at {beat} ({rn.figure})"
        if any(k%12 not in pcs for k in ks):
            raise ValueError(label+' outside planned harmony')
        if len(ks)<2: continue
        notes=sorted(ks)
        if prev:
            common={k%12 for k in prev}&{k%12 for k in notes}
            if common-{k%12 for k in set(prev)&set(notes)}:
                raise ValueError(label+' retain common tones in the same octave')
            leaps=any(min(abs(a-b) for b in prev)>7 for a in notes)
            if leaps or (len(prev)==len(notes) and any(abs(a-b)>7 for a,b in zip(prev,notes))):
                raise ValueError(label+' revoice to reduce leaps')
        basic=(len(pcs)==3 and {k%12 for k in notes}==pcs and
               notes[0]%12==rn.root().pitchClass)
        if prev!=notes:
            roots=roots+1 if basic else 0
            if roots>2: raise ValueError(label+' vary consecutive root-position triads')
        prev=notes

def validate(d):
    changes=plan(d)
    occupied=defaultdict(list)
    lanes={}
    for t in d['tracks']:
        if t['program']=='drums': continue
        role=t.get('role')
        if role not in (*LANES,'other'):
            raise ValueError(t['name']+' needs role bass, chords, pad, lead or other')
        if role=='other' and 'lane' not in t: raise ValueError('Specify lane for '+t['name'])
        lo,hi=map(midi,t.get('lane',LANES.get(role)))
        if not 0<=lo<=hi<=127: raise ValueError('Invalid lane for '+t['name'])
        lanes[t['name']]=[lo,hi]
        groups=defaultdict(list)
        for b,dur,k,*_ in t['notes']:
            k=midi(k)
            if not lo<=k<=hi:
                raise ValueError(f"{t['name']} at {b}: {k} outside lane {lo}..{hi}")
            groups[b].append(k)
            occupied[k].append((b,b+dur*t.get('gate',1),role,t['name']))
        if role in ('chords','pad'): check_voicing(t,groups,changes)
        elif any(len(g)>=3 for g in groups.values()):
            check_voicing(t,groups,changes)
    for pitch,notes in occupied.items():
        active=[]
        for b,end,role,name in sorted(notes):
            active=[e for e in active if e[0]>b+1e-7]
            for _,other,part in active:
                if role!=other and {role,other}!={'pad','chords'}:
                    raise ValueError(f'{part} and {name} share {pitch} at {b}, separate the parts')
            active.append((end,role,name))
    return lanes

def performance(t,b,k,v,shift,bar,bpm,rng,offsets,meter):
    if t.get('locked'): return shift*bpm/60000,v
    limit=min(15,max(5,t.get('jitter',10)))
    if b not in offsets:
        sign=1 if b==0 else rng.choice([-1,1])
        offsets[b]=sign*rng.uniform(5,limit)
    delay=offsets[b]+shift
    pos=b%bar
    accent=-4 if abs(pos-round(pos))>.01 else 0
    if pos<1e-6: accent=8
    elif abs(pos-bar/2)<1e-6 and meter in ('4/4','6/8','12/8','2/2','6/4'): accent=5
    curve=round(4*sin(pi*(b%(4*bar))/(4*bar)))
    jitter=min(5,max(1,int(t.get('vary',2))))
    velocity=min(115,max(8,v))+accent+curve+rng.randint(-jitter,jitter)
    if b in t.get('ghost_beats',[]) or [b,k] in t.get('ghost_notes',[]):
        velocity=round(.55*min(v,velocity))
    return delay*bpm/60000,max(1,min(127,velocity))

def expression(t,events,ppq):
    if t.get('role')!='pad' or t.get('locked'): return
    # One continuous envelope per overlapping group of voices.
    intervals=[]
    for end,v,k,start in sorted(events,key=lambda e:e[3]):
        if v: continue
        if intervals and start<=intervals[-1][1]+ppq*.08:
            intervals[-1][1]=max(intervals[-1][1],end)
        else: intervals.append([start,end])
    for start,end in intervals:
        count=max(1,round((end-start)/ppq*16))
        for i in range(count+1):
            u=i/count
            value=round(82+36*sin(pi*u)) if end-start>=ppq else 105
            events.append([start+round((end-start)*u),-1,value,start])



