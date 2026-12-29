"""Positive and negative integration tests for symbolic arrangements."""
from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy
import mido
import soundfile as sf
import numpy as np
from render import render,BANK
from musicianship import validate

def track(role,program,notes,**opts):
    return dict(name=role,role=role,program=program,notes=notes,**opts)

def rejects(d,fragment):
    try: validate(d)
    except ValueError as e:
        assert fragment in str(e),str(e)
    else: raise AssertionError(fragment)

def test(folder):
    voicings=[[52,55,60],[53,57,60],[53,55,59,62],[52,55,60]]
    pad=track('pad',89,[[4*i,4,k,72] for i,g in enumerate(voicings) for k in g])
    lead=track('lead',73,[[i,1,72+i%4,80] for i in range(16)],ghost_beats=[3],gate=.85)
    bass=track('bass',33,[[4*i,3,k,74] for i,k in enumerate([36,41,43,36])])
    d=dict(bpm=120,key='C',seed=31,tracks=[lead,pad,bass],
           harmony=[[0,'I'],[4,'IV'],[8,'V7'],[12,'I']])
    qa=render(d,folder,BANK,False)
    assert qa['lanes']=={'lead':[67,84],'pad':[48,67],'bass':[24,48]}
    mid=mido.MidiFile(folder/'performance.mid')
    def messages(index):
        tick=0
        for msg in mid.tracks[index]:
            tick+=msg.time
            yield tick,msg
    notes=[(tick,msg.velocity) for tick,msg in messages(1) if msg.type=='note_on']
    delays=[(tick/960-i)*500 for i,(tick,v) in enumerate(notes)]
    assert min(delays)<0<max(delays) and all(4.7<=abs(x)<=10.3 for x in delays)
    vel=[v for _,v in notes]
    assert vel[0]>vel[1] and vel[2]>vel[1]>vel[3] and vel[3]<50
    cc=[msg.value for _,msg in messages(2) if msg.type=='control_change' and msg.control==11]
    assert min(cc)==82 and max(cc)==118 and cc[0]==cc[-1]
    assert len({tick for tick,msg in messages(2) if msg.type=='note_on'})==4
    assert np.max(abs(sf.read(folder/'02-pad.wav')[0]))>.001
    bad=deepcopy(d); bad['tracks'][0]['notes'][0][2]=66
    rejects(bad,'outside lane')
    bad=deepcopy(d); bad['harmony'][3][1]='IV'
    rejects(bad,'Resolve dominant')
    bad=deepcopy(d); bad['tracks'][1]['notes'][5][2]=48
    rejects(bad,'retain common')
    bad=deepcopy(d); bad['tracks'][1]['notes'][1][2]=56
    rejects(bad,'outside planned')
    bad=deepcopy(d); bad['tracks'][1]['notes']=[[4*i,4,k,80] for i in range(3) for k in [48+2*i,52+2*i-(i>0),55+2*i]]
    bad['harmony']=[[0,'I'],[4,'ii'],[8,'iii']]
    rejects(bad,'root-position')
    bad=deepcopy(d); bad['tracks'][2]['notes'][0][2]=48
    bad['tracks'][1]['notes'][2][2]=48
    bad['tracks'][1]['notes'][5][2]=48
    bad['tracks'][1]['notes'] = bad['tracks'][1]['notes'][:6]
    rejects(bad,'share 48')
    print('Musicianship tests passed',delays[:4],vel[:4],len(cc))

if __name__=='__main__':
    with TemporaryDirectory(dir='.') as tmp: test(Path(tmp)/'mix')
