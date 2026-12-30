"""Render an editable JSON arrangement. Times are quarter notes."""
import argparse, json, shutil
from pathlib import Path
from export import arrange
from musicianship import validate
from quality import review, score_review
from schema import require
from synth import BANK, catalog, synthesize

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
    levels,audio_warnings=synthesize(d,parts,out,bank)
    warnings+=audio_warnings
    report=dict(levels,warnings=warnings)
    for name,data in [('report',report),('arrangement',d)]:
        (out/(name+'.json')).write_text(json.dumps(data,indent=2),encoding='utf8')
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
