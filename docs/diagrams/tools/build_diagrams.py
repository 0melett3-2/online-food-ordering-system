#!/usr/bin/env python3
"""Build SVG, PNG (300 dpi), PDF and report pages from DOT / sequence JSON.

Usage from the project root:
  python docs/diagrams/tools/build_diagrams.py
Prerequisites: Graphviz (dot), Inkscape, Python 3.10+, Pillow, DejaVu Sans.
Application services, Docker and Stripe are not required for rendering.
"""
from __future__ import annotations
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import shutil
import subprocess
import sys
from render_sequence import Renderer
from report_pages import paginate, height


def run(cmd):
    result=subprocess.run([str(v) for v in cmd],capture_output=True,text=True)
    if result.returncode:
        raise RuntimeError('Failed: '+' '.join(map(str,cmd))+'\n'+result.stderr[-3000:])


def export(svg):
    run(['inkscape',svg,'--export-type=png','--export-dpi=300','--export-filename='+str(svg.with_suffix('.png'))])
    run(['inkscape',svg,'--export-type=pdf','--export-filename='+str(svg.with_suffix('.pdf'))])
    return svg.name


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--directory',type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument('--jobs',type=int,default=4)
    args=parser.parse_args();root=args.directory.resolve()
    for command in ('dot','inkscape'):
        if not shutil.which(command):raise SystemExit(f'Missing executable: {command}')
    report=root/'report-pages';report.mkdir(exist_ok=True)
    # Clear only generated report page files, which this command owns.
    for ext in ('svg','png','pdf','json'):
        for p in report.glob('[0-9]*.'+ext):p.unlink()
    tasks=[];entries=[]
    for source in sorted([*root.glob('[0-9]*.dot'),*root.glob('[0-9]*.json')]):
        stem=source.stem;svg=source.with_suffix('.svg')
        if source.suffix=='.dot':
            run(['dot','-Tsvg',source,'-o',svg])
            page=report/(stem+'.svg');shutil.copyfile(svg,page)
            pages=[dict(stem=stem,svg=str(page.relative_to(root)))]
        else:
            data=json.loads(source.read_text(encoding='utf-8'))
            svg.write_text(Renderer(data).render(),encoding='utf-8')
            pages=[]
            for i,(p,h) in enumerate(paginate(data),1):
                name=stem+f'-p{i:02d}'
                page=report/(name+'.svg')
                page.write_text(height(p)[1],encoding='utf-8')
                (report/(name+'.json')).write_text(json.dumps(p,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
                pages.append(dict(stem=name,svg=str(page.relative_to(root)),height_px=round(h)))
        tasks.extend([svg,*[root/e['svg'] for e in pages]])
        entries.append(dict(id=stem,source=source.name,report_pages=pages))
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for name in pool.map(export,tasks):print(name,flush=True)
    (root/'render-index.json').write_text(json.dumps(entries,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f'{len(entries)} diagrams; {sum(len(e["report_pages"]) for e in entries)} report pages',flush=True)


if __name__=='__main__':main()
