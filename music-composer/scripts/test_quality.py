"""Run with the composer's Python interpreter. Synthetic test fixtures only."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
from types import SimpleNamespace
import numpy as np
import soundfile as sf
from quality import review, repair, score_review
from render import render, BANK

def test(root):
    s=16000
    rng=np.random.default_rng(81)
    src=root/'fixture.wav'
    def check(x,**kwargs):
        sf.write(src,x,s,subtype='FLOAT')
        return review(src,**kwargs)
    t=np.arange(4*s)/s
    tone=.2*np.sin(2*np.pi*300*t)
    phase=check(np.column_stack([tone,-tone]),seconds=6)
    assert 'duration' in phase['flags']
    assert {'low_mid_buildup','mono_loss'}<=set(phase['sections'][0]['flags'])
    assert phase['correlation']==-1
    assert 'silent' in check(np.zeros(s))['flags']
    assert 'sub_dominant' in check(.2*np.sin(2*np.pi*40*t))['sections'][0]['flags']
    beat=np.zeros(12*s)
    for i in range(0,len(beat),s//2): beat[i:i+500]=rng.normal(0,.08,500)
    ref=root/'ref.wav'
    sf.write(ref,beat[:2*s],s,subtype='FLOAT')
    repeated=check(np.tile(beat[:2*s],6),reference=ref)
    assert len(repeated['repeats'])>=4 and repeated['reference_matches']
    assert abs(repeated['pulse']['pulse_bpm']-120)<2
    assert 'steady_intensity' in repeated['flags']
    noise=check(rng.normal(0,.1,12*s),reference=ref)
    assert not noise['reference_matches'] and not noise['repeats']
    clipped=check(tone*6+.1)
    assert 'overload' in clipped['flags'] and 'abrupt_end' in clipped['flags']
    old=src.read_bytes()
    args=SimpleNamespace(bpm=None,reference=None,seconds=4)
    repair(src,root/'fixed.wav',clipped,args)
    fixed=clipped['candidate']['review']
    assert src.read_bytes()==old and fixed['seconds']==4
    assert not set(fixed['flags']) & {'overload','abrupt_end','abrupt_start'}
    d=dict(bpm=120,tracks=[dict(name='Flute',role='lead',lane=[48,84],program=73,notes=[[i,1,54 if i==0 else 72,75] for i in range(12)])])
    qa=render(d,root/'trial',BANK)
    assert len(qa['proposed_edits'])==2 and not qa['comparison']['new_flags']
    assert not qa['comparison']['remaining'] and qa['comparison']['seconds_change']==0
    assert d['tracks'][0]['notes'][0][2]==54
    render(d,root/'nomp3',BANK,mp3=False)
    assert not list((root/'nomp3').rglob('*.mp3'))
    for name in ('mix.wav','quality.json','performance.mid','candidate/mix.wav'):
        assert (root/'nomp3'/name).read_bytes()==(root/'trial'/name).read_bytes(),name
    assert not (root/'trial/candidate/candidate').exists()
    d['tracks'][0]['notes'][0][1]=2
    assert any('overlap' in f for f in score_review(d)[0])
    lead=dict(name='Guitar',program=26,role='lead',notes=[[i,1,60+i%4,80+i%4] for i in range(16)])
    doc=dict(bpm=120,tracks=[lead])
    findings,changes,new=score_review(doc)
    assert changes and new['tracks'][0]['notes'][-2][3]!=lead['notes'][-2][3]
    lead['locked']=True
    assert not score_review(doc)[1]
    beat[8*s:]=0
    for j in range(8*s,len(beat),int(.4*s)): beat[j:j+500]=rng.normal(0,.08,500)
    assert 'pulse_shift' in check(beat,bpm=120)['sections'][-1]['flags']
    print('Quality checks passed')

if __name__=='__main__':
    with TemporaryDirectory(dir='.') as temp: test(Path(temp))


