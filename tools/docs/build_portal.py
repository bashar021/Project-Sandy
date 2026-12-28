"""Build the offline documentation catalogue and phase navigation from reviewed data.

Run from any directory: python3 tools/docs/build_portal.py [--check]
No application initialization, network access, or external dependencies.
"""
from pathlib import Path
import argparse
import hashlib
import json
import re

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / 'docs'

def build():
    data = json.loads((DOCS / 'roadmap/phases.json').read_text())
    outputs = {}
    groups = {'completed':'Completed phases', 'partial':'Partially closed phases', 'accepted-local':'Accepted local scope', 'planned':'Planned phases'}
    board = ['# Phase status and next work', '', data['basis'], '', 'Reviewed: '+data['reviewed'], '', 'Completion is scoped. No percentage is inferred from document counts or tests.', '']
    for group, title in groups.items():
        board += ['## '+title, '', '| Phase | Recorded status | Implemented / recorded | Still pending |', '| --- | --- | --- | --- |']
        for p in data['phases']:
            if p['group'] != group: continue
            board += [f"| [{p['id']} — {p['title']}](../{p['path']}/README.md) | {p['status']} | {p['done']} | {p['remaining']} |"]
        board += ['']
    board += ['## Release boundary', '', '[First release scope](../releases/first-local-release/SCOPE.MD) is authorized only for the owner’s private typed/local macOS deployment. The runtime profile disables native sensors, remote devices, background voice and live external actions; [acceptance evidence](../releases/first-local-release/ACCEPTANCE.MD) records the bounded launch.', '', '[Deferred work](DEFERRED_WORK.md) retains requirements. Local Stage F acceptance does not authorize another host, a public rollout, or a deferred capability.', '', 'Graph arrows show core reuse dependencies, not a complete scheduling graph. Phase 12/13 distributed sequencing and Phase 6A/14 consent integration require the decisions recorded in [dependency notes](DEPENDENCIES.md).', '']
    outputs['roadmap/STATUS.md']='\n'.join(board)
    for p in data['phases']:
        directory=DOCS/p['path']
        entries=sorted(x for x in directory.iterdir() if x.is_file() and x.name != 'README.md')
        import os
        evidence=os.path.relpath(DOCS/p['evidence'], directory)
        lines=[f"# Phase {p['id']} — {p['title']}", '', f"**Recorded status:** {p['status']}  ", '**Review basis:** existing documents, 2026-10-09; no fresh runtime acceptance in this reorganization.', '', '## What is complete', '', p['done'], '', '## What remains', '', p['remaining'], '', f'[Acceptance/closure evidence]({evidence}) · [All phase statuses]({os.path.relpath(DOCS/"roadmap/STATUS.md",directory)})', '', '## Reading order', '', 'Read overview, plan/roadmap, architecture and technical design, then acceptance and exit. Historical reports retain the status at the time of their run.', '']
        for x in entries:
            lines.append(f'- [{x.name}]({x.name})')
        for x in sorted(directory.iterdir()):
            if x.is_dir(): lines.append(f'- [{x.name}/]({x.name}/) — supporting evidence or detailed workstream')
        outputs[p['path']+'/README.md']='\n'.join(lines)+'\n'
    for name, text in outputs.items():
        if args.check:
            assert (DOCS/name).read_text() == text, 'Stale generated navigation: '+name
        else: (DOCS/name).write_text(text)
    catalogue=[]
    for p in sorted(DOCS.rglob('*')):
        if not p.is_file() or p.suffix.lower() != '.md': continue
        text=p.read_text()
        title=next((l.lstrip('# ').strip() for l in text.splitlines() if l.startswith('# ')),p.stem)
        path=p.relative_to(DOCS).as_posix()
        catalogue.append({'path':path,'title':title,'area':path.split('/')[0], 'text':text,'sha256':hashlib.sha256(text.encode()).hexdigest()})
    payload={**data,'documents':catalogue}
    script='window.SANDY_DOCS = '+json.dumps(payload,ensure_ascii=True).replace('</','<\\/')+';\n'
    dest=DOCS/'portal/data.js'
    if args.check: assert dest.read_text()==script, 'Portal catalogue is stale; rerun build_portal.py'
    else: dest.write_text(script)
    for phase in data['phases']:
        assert (DOCS/phase['evidence']).is_file(), phase['evidence']
    broken=[]
    for doc in catalogue:
        for href in re.findall(r'\]\(([^)]+)\)', doc['text']):
            href=href.strip('<>').split('#')[0]
            if not href or re.match(r'[a-z]+:',href) or href.startswith('/'): continue
            if not (DOCS/doc['path']).parent.joinpath(href).exists(): broken.append((doc['path'],href))
    print(json.dumps({'phases':len(data['phases']),'documents':len(catalogue),'broken_relative_markdown_links':broken},indent=2))
    if broken: raise SystemExit(1)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    build()
