"""Private local benchmark storage and review, never a public data API."""
import gzip
import json
import os
import re
import threading
from datetime import datetime,timezone
from pathlib import Path

BENCHMARKS=Path.home()/'.local/share/tucson-bikes/benchmarks'
REVIEW_LOCK=threading.Lock()


def atomic_json(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    temporary=path.with_suffix(path.suffix+'.tmp')
    temporary.write_text(json.dumps(data,ensure_ascii=False,allow_nan=False))
    temporary.replace(path)


def current_run():
    pointer=BENCHMARKS/'latest'
    if not pointer.exists():raise ValueError('Run the 100-journey benchmark first.')
    identifier=pointer.read_text().strip()
    if not re.fullmatch(r'run-[0-9TZ]+',identifier):raise ValueError('Invalid benchmark run identifier')
    return BENCHMARKS/identifier


def read_summary():
    run=current_run()
    revealed=(run/'holdout-revealed.json').exists()
    path=run/('summary-all.json' if revealed else 'summary.json')
    summary=json.loads(path.read_text())
    reviews={}
    log=run/'reviews.jsonl'
    if log.exists():
        for line in log.read_text().splitlines():
            try:review=json.loads(line)
            except json.JSONDecodeError:
                summary['review_log_warning']='An incomplete review entry needs inspection.';continue
            reviews[review['case_id']]=review
    for case in summary['cases']:
        case['review']=reviews.get(case['id'])
    summary['holdout_revealed']=revealed
    return summary


def read_case(identifier):
    if not re.fullmatch(r'journey-\d{3}',identifier):raise ValueError('Invalid journey ID')
    summary=read_summary()
    if not any(c['id']==identifier for c in summary['cases']):
        raise ValueError('Journey is unavailable or reserved for held-out evaluation.')
    path=current_run()/'cases'/(identifier+'.json.gz')
    with gzip.open(path,'rt') as source:return json.load(source)


def save_review(payload):
    if not isinstance(payload,dict):raise ValueError('Provide a review object')
    summary=read_summary()
    if payload.get('run_id')!=summary['run_id']:raise ValueError('The benchmark run changed. Reload before saving a review.')
    case=read_case(payload.get('case_id',''))
    if case['run_id']!=summary['run_id']:raise ValueError('The benchmark changed while loading the review. Reload first.')
    rating=payload.get('rating');issue=payload.get('issue_type','none')
    if rating not in ('good','acceptable','problematic','needs_investigation'):raise ValueError('Choose a review rating')
    if issue not in ('none','classification','crossing','connectivity','direction_access','endpoint','weights','alternatives','usability'):
        raise ValueError('Choose a valid issue category')
    note=payload.get('note','');location=payload.get('road_or_crossing','')
    if not isinstance(note,str) or len(note)>2000 or not isinstance(location,str) or len(location)>200:
        raise ValueError('Review text is too long or invalid')
    if rating in ('problematic','needs_investigation') and not note.strip():raise ValueError('Explain the problem before saving')
    option=payload.get('preferred_option')
    count=len(case.get('result',{}).get('routes',[]))
    if option is not None and (type(option) is not int or not 1<=option<=count):raise ValueError('Invalid preferred option')
    review={'run_id':summary['run_id'],'case_id':case['case']['id'],'rating':rating,'issue_type':issue,
            'preferred_option':option,'road_or_crossing':location.strip(),'note':note.strip(),
            'reviewed_at':datetime.now(timezone.utc).isoformat()}
    with REVIEW_LOCK:
        with (BENCHMARKS/summary['run_id']/'reviews.jsonl').open('a') as output:
            output.write(json.dumps(review,ensure_ascii=False)+'\n');output.flush();os.fsync(output.fileno())
    return review
