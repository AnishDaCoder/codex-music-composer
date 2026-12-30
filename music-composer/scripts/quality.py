"""Offline music review. Flags are listening prompts, not aesthetic scores."""
import argparse, json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from copy import deepcopy
import numpy as np
import soundfile as sf
from scipy import signal
import pyloudnorm as loud
from playing import Clock

def db(x):
    return round(float(20*np.log10(max(float(x),1e-9))),2)

def stereo(x):
    a,b=x[:,0],x[:,-1]
    power=np.mean(x*x)
    if power<1e-12: return None,None
    denom=np.sqrt(np.mean(a*a)*np.mean(b*b))
    corr=round(float(np.mean(a*b)/denom),3) if denom>1e-12 else None
    return corr, db(np.sqrt(np.mean(((a+b)/2)**2)/power))

def features(x,sr):
    # 10 ms hop. Preserve energy even when channels cancel in mono.
    hop=round(sr*.01)
    n=4*hop
    win=np.hanning(n)
    f=np.fft.rfftfreq(n,1/sr)
    bands=[0,60,180,450,2000,6000,999999]
    bins=np.searchsorted(f,bands)
    frames=np.lib.stride_tricks.sliding_window_view(x,n,axis=0)[::hop]
    def measure(j):
        p=np.mean(abs(np.fft.rfft(frames[j:j+256]*win,axis=-1))**2,axis=1)
        return np.stack([p[:,a:b].sum(1) for a,b in zip(bins,bins[1:])],1),np.sqrt(p[:,:min(320,p.shape[1])])
    with ThreadPoolExecutor() as pool:
        powers,spectra=zip(*pool.map(measure,range(0,len(frames),256)))
    return np.vstack(powers),np.vstack(spectra)

def pulse(spec,bpm=None):
    flux=np.maximum(0,np.diff(spec,axis=0)).sum(1)
    peaks=signal.find_peaks(flux,distance=6,prominence=max(1e-7,np.percentile(flux,95)*.33))[0]
    result={'attacks':len(peaks)}
    if len(peaks)<6 or len(flux)<190: return result
    y=flux-flux.mean()
    ac=signal.correlate(y,y,method='fft')[len(y)-1:]
    ac/=max(ac[0],1e-12)
    observed=30+int(np.argmax(ac[30:101]))
    result.update(observed_bpm=round(6000/observed,1),observed_strength=round(float(ac[observed]),3))
    lag=round(6000/bpm) if bpm else observed
    if not 1<=lag<len(ac)-1: return result
    strength=float(max(ac[max(1,lag-1):lag+2]))
    result.update(pulse_bpm=round(6000/lag,1),periodicity=round(strength,3))
    if strength>.12:
        period=6000/bpm if bpm else lag
        # Fit the local grid per four seconds to limit accumulated tempo rounding.
        if len(spec)>410: return result
        phases=np.exp(2j*np.pi*peaks/(period/4))
        result['grid_spread_ms']=round(float(np.median(abs(np.angle(phases*np.conj(phases.mean()))))*period*10/(8*np.pi)),1)
    return result

def fingerprints(spec):
    # Two-second fingerprints, four spectral snapshots per second.
    spec=np.pad(spec,((0,3),(0,0)),mode="edge")
    n=len(spec)//25
    if n<8: return np.empty((0,spec.shape[1]*8))
    z=spec[:n*25].reshape(n,25,-1).mean(1)
    z=np.diff(z,axis=1,prepend=0)
    v=np.lib.stride_tricks.sliding_window_view(z,8,axis=0).reshape(n-7,-1)
    return v/np.maximum(1e-6,np.linalg.norm(v,axis=1,keepdims=True))

def matches(v,ref=None):
    hits=[]
    for i in range(0,len(v),8):
        pool=v[:i-7] if ref is None and i>=8 else ref
        if pool is None or not len(pool): continue
        sim=pool@v[i]
        j=int(sim.argmax())
        if sim[j]>.97:
            hits.append(dict(at=i/4,similar_to=j/4,similarity=round(float(sim[j]),4)))
    return hits

def load_audio(path):
    x,s=sf.read(path,always_2d=True,dtype='float32')
    if s<8000 or len(x)<s*.1 or x.shape[1]>2 or not np.isfinite(x).all():
        raise ValueError('Expected finite mono/stereo audio, at least 100 ms and 8 kHz')
    return x,s

def review(path,bpm=None,reference=None,seconds=None):
    x,s=load_audio(path)
    duration=len(x)/s
    flags=[]
    def second_peak(i): return np.max(abs(signal.resample_poly(x[max(0,i-64):i+s+64],4,1,axis=0)))
    with ThreadPoolExecutor() as pool: pk=max(pool.map(second_peak,range(0,len(x),s)))
    level=loud.Meter(s).integrated_loudness(x) if duration>=.41 else None
    if level is not None and not np.isfinite(level): level=None
    corr,mono=stereo(x)
    if np.max(abs(x))<1e-5: flags.append('silent')
    if pk>=1: flags.append('overload')
    if seconds is not None and abs(duration-seconds)>.01: flags.append('duration')
    if max(abs(x[-1]))>.03: flags.append('abrupt_end')
    if max(abs(x[0]))>.03: flags.append('abrupt_start')
    power,spec=features(x,s)
    fp=fingerprints(spec)
    repeats=matches(fp)
    if len(repeats)>=2: flags.append('repeated_audio')
    r=dict(seconds=round(duration,5),sample_rate=s,estimated_true_peak_db=db(pk),
           lufs=None if level is None else round(float(level),2),correlation=corr,
           mono_change_db=mono,repeats=repeats,pulse=pulse(spec,bpm),flags=flags)
    if reference:
        y,sy=load_audio(reference)
        if sy!=s: y=signal.resample_poly(y,s,sy,axis=0)
        r['reference_matches']=matches(fp,fingerprints(features(y,s)[1]))
        if r['reference_matches']: flags.append('reference_similarity')
    # Compare local attacks against a common grid, including halftime ambiguity.
    grid=bpm or r['pulse'].get('pulse_bpm')
    if not bpm and grid:
        votes=[]
        for start in range(0,len(spec)-385,400):
            vote=pulse(spec[start:start+400])
            if vote.get('observed_strength',0)>.25: votes.append(vote['observed_bpm'])
        if votes:
            frequent=max(votes,key=votes.count)
            if votes.count(frequent)>len(votes)/2: grid=frequent
    r['grid_bpm']=grid
    sections=[]
    for i in range(0,len(x),4*s):
        a=x[i:i+4*s]
        if len(a)<s*.1: continue
        p=power[i//round(s*.01):(i+len(a))//round(s*.01)].sum(0)
        pct=np.round(p*100/max(p.sum(),1e-10),1)
        c,m=stereo(a)
        issues=[]
        if m is not None and m < -5: issues.append('mono_loss')
        if pct[2]>50 and pct[3]+pct[4]<22: issues.append('low_mid_buildup')
        if pct[0]>65: issues.append('sub_dominant')
        if np.max(abs(a))<1e-5: issues.append('silent_section')
        seg=pulse(spec[i//round(s*.01):(i+len(a))//round(s*.01)],grid)
        sections.append(dict(start=i/s,end=round((i+len(a))/s,4),rms_db=db(np.sqrt(np.mean(a*a))),
          attacks_per_second=round(seg['attacks']*s/len(a),2),band_percent=pct.tolist(),
          correlation=c,mono_change_db=m,pulse=seg,flags=issues))
    full=[a for a in sections if a['end']-a['start']>=3.9]
    if len(full)>=3:
        if np.ptp([a['rms_db'] for a in full])<1.5 and np.ptp([a['attacks_per_second'] for a in full])<1.5:
            flags.append('steady_intensity')
        base=grid
        for a in full:
            q=a['pulse']
            if base and q.get('periodicity',0)<.25 and q.get('observed_strength',0)>.25 and min(abs(q['observed_bpm']/base-k)/k for k in (.25,.5,1,2,4))>.08:
                a['flags'].append('pulse_shift')
        spreads=[a['pulse']['grid_spread_ms'] for a in full if 'grid_spread_ms' in a['pulse']]
        if len(spreads)>=3:
            for a in full:
                if a['pulse'].get('grid_spread_ms',0)>np.median(spreads)+20:
                    a['flags'].append('groove_change')
        r['intensity_change']=dict(rms_db=round(full[-1]['rms_db']-full[0]['rms_db'],2),
            attacks_per_second=round(full[-1]['attacks_per_second']-full[0]['attacks_per_second'],2))
    r['sections']=sections
    r['band_edges_hz']=[0,60,180,450,2000,6000,s/2]
    return r

def score_review(d):
    import pretty_midi as pm
    import music21 as m
    candidate=deepcopy(d)
    findings=[]; edits=[]
    num,den=map(int,d.get('meter','4/4').split('/'))
    bar=4*num/den
    clock=Clock(d)
    for original,t in zip(d['tracks'],candidate['tracks']):
        p=t['program']
        if p=='drums': continue
        inst=m.instrument.instrumentFromMidiProgram(p)
        notes=sorted(t['notes'],key=lambda n:n[0])
        solo=t.get('solo',p in [56,57,58,60] or 64<=p<=79)
        end=-1; breath=0; bars={}
        for i,row in enumerate(notes):
            b,dur,k,v=row[:4]
            if isinstance(k,str): k=pm.note_name_to_number(k)
            label=f"{t['name']} at beat {b}"
            bars.setdefault(int(b/bar),[]).append((round(b%bar,3),k,round(dur,3)))
            if solo and b<end-.03: findings.append(label+' overlapping solo notes')
            if b>end+.12: breath=b
            end=max(end,b+dur*t.get('gate',1))
            if solo and clock.seconds(end)-clock.seconds(breath)>14:
                findings.append(label+' check breath'); breath=end
            lo=inst.lowestNote; hi=inst.highestNote
            if (lo and k<lo.midi) or (hi and k>hi.midi):
                findings.append(label+' outside instrument range')
                new=k+12 if lo and k<lo.midi else k-12
                if not t.get('locked') and (not lo or new>=lo.midi) and (not hi or new<=hi.midi) and solo and (not i or notes[i-1][0]<b) and (i+1==len(notes) or notes[i+1][0]>b):
                    row[2]=new
                    edits.append(label+' octave correction')
        if len(notes)>=12 and len({n[3] for n in notes})==1 and not t.get('vary'):
            findings.append(t['name']+' uniform velocity')
            if not t.get('locked') and (solo or p in [0,1,24,25,40,41,42,43]):
                for n in notes:
                    n[3]=max(1,min(127,n[3]+(4 if n[0]%bar==0 else -2 if n[0]%1 else 0)))
                if len({n[3] for n in notes})==1:
                    for a,b in zip(notes,sorted(original['notes'],key=lambda n:n[0])): a[3]=b[3]
                else: edits.append(t['name']+' phrase accents')
        patterns=[tuple(v) for v in bars.values()]
        if len(patterns)>=4 and len(set(patterns))<=len(patterns)/2:
            findings.append(t['name']+' repeated measures')
            if t.get('role')=='lead' and not t.get('ostinato') and not t.get('locked'):
                # Shape the last repeated phrase without changing its pitches or rhythm.
                for idx in reversed(sorted(bars)):
                    if patterns.count(tuple(bars[idx]))<2: continue
                    phrase=[n for n in notes if int(n[0]/bar)==idx]
                    if len(phrase)<3: continue
                    for n in phrase:
                        pos=(n[0]%bar)/bar
                        n[3]=max(1,min(127,n[3]+round(10*np.sin(np.pi*pos)-4)))
                    edits.append(f"{t['name']} measure {idx+1} varied lead dynamics")
                    break
    return findings,edits,candidate

def repair(path,out,report,a):
    x,s=load_audio(path)
    edits=[]
    for side in ['start','end']:
        if 'abrupt_'+side in report['flags']:
            n=round(s*(.005 if side=='start' else .04))
            view=x[:n] if side=='start' else x[::-1][:n]
            view*=np.sin(np.linspace(0,np.pi/2,n))[:,None]**2
            edits.append('fade_'+side)
    if 'overload' in report['flags']:
        x*=10**((-1.2-report['estimated_true_peak_db'])/20)
        edits.append('attenuate')
    if not edits: return
    if out.suffix.lower()!='.wav' or out.exists(): raise ValueError('Choose a fresh .wav file')
    sf.write(out,x,s,subtype='PCM_24')
    report['candidate']=dict(edits=edits,review=review(out,a.bpm,a.reference,a.seconds))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('audio',type=Path)
    p.add_argument('--report',type=Path,required=True)
    p.add_argument('--candidate',type=Path)
    p.add_argument('--seconds',type=float)
    p.add_argument('--bpm',type=float)
    p.add_argument('--reference',type=Path)
    a=p.parse_args()
    if a.report.exists() or a.report==a.candidate: p.error('Use a fresh report path')
    result=review(a.audio,a.bpm,a.reference,a.seconds)
    if a.candidate: repair(a.audio,a.candidate,result,a)
    with a.report.open('x',encoding='utf8') as f: json.dump(result,f,indent=2,allow_nan=False)
    print(a.report,result['flags'])



