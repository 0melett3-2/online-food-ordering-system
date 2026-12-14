#!/usr/bin/env python3
"""Split long sequence drawings at whole-message boundaries for report pages.

Every retained alternative/group retains its original guard. A branch that
continues on another page is labelled explicitly. No message is split.
"""
from __future__ import annotations
from copy import deepcopy
import json
from pathlib import Path
from render_sequence import Renderer


def leaf_count(steps):
    return sum(sum(leaf_count(b['steps']) for b in s['branches']) if s['kind']=='alt'
               else leaf_count(s['steps']) if s['kind']=='group' else 1 for s in steps)


def clip_steps(steps, lower, upper, cursor=0):
    result=[]
    for item in steps:
        total=leaf_count([item]); end=cursor+total
        if cursor>=upper or end<=lower:
            cursor=end;continue
        c=deepcopy(item)
        if item['kind']=='alt':
            branches=[];at=cursor
            for b in item['branches']:
                n=leaf_count(b['steps'])
                kept,_=clip_steps(b['steps'],lower,upper,at)
                if kept:
                    label=b['label']
                    if at<lower:label+=' · tiếp'
                    if at+n>upper:label+=' · còn tiếp'
                    branches.append(dict(label=label,steps=kept))
                at+=n
            c['branches']=branches
        elif item['kind']=='group':
            kept,_=clip_steps(item['steps'],lower,upper,cursor)
            c['steps']=kept
            if cursor<lower:c['label']+=' · tiếp'
            if end>upper:c['label']+=' · còn tiếp'
        result.append(c)
        cursor=end
    return result,cursor


def height(data):
    renderer=Renderer(data)
    # Full lifelines stay on each continuation page, even when a participant
    # receives no message on that page. The source was validated as a whole.
    renderer.used=set(renderer.xs)
    svg=renderer.render()
    import re
    return float(re.search(r'<svg[^>]* height="([0-9.]+)"',svg).group(1)),svg


def paginate(data):
    h,_=height(data)
    limit=Renderer(data).width*1.35
    if h<=limit:return [(data,h)]
    n=leaf_count(data['steps']);parts=[]
    def contains_message(steps):
        return any(s['kind']=='message' or
                   (s['kind']=='group' and contains_message(s['steps'])) or
                   (s['kind']=='alt' and any(contains_message(b['steps']) for b in s['branches']))
                   for s in steps)
    costs=[float('inf')]*(n+1); previous=[None]*(n+1);costs[0]=0
    for start in range(n):
        if costs[start]==float('inf'):continue
        for stop in range(start+1,n+1):
            candidate=deepcopy(data)
            candidate['title']=data['title']+' · Phần 99/99'
            candidate['subtitle']='Phần 99/99 · Cùng sơ đồ '+data['id'].split('-')[0]+' · Tiếp trang trước / còn tiếp trang sau. Giữ nguyên điều kiện nhánh.'
            candidate['steps'],_=clip_steps(data['steps'],start,stop)
            ch,_=height(candidate)
            if ch>limit+30:break
            if not contains_message(candidate['steps']):continue
            # Minimize page count first, then balance space across its pages.
            cost=costs[start]+10000+((limit-ch)/limit)**2
            if cost<costs[stop]:
                costs[stop]=cost;previous[stop]=start
    if previous[n] is None:
        raise ValueError('No valid pagination with whole messages')
    bounds=[];stop=n
    while stop:
        start=previous[stop];bounds.append((start,stop));stop=start
    for start,stop in reversed(bounds):
        part=deepcopy(data);part['steps'],_=clip_steps(data['steps'],start,stop)
        parts.append(part)
    result=[]
    for i,p in enumerate(parts):
        p['title']=data['title']+f' · Phần {i+1}/{len(parts)}'
        prev=f'Tiếp phần {i}' if i else 'Bắt đầu'
        nxt=f'còn tiếp phần {i+2}' if i<len(parts)-1 else 'hết sơ đồ'
        p['subtitle']=f'{prev} · {nxt}. Các nhánh alt chọn theo điều kiện; không thực hiện tuần tự mọi nhánh.'
        result.append((p,height(p)[0]))
    return result


if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser();ap.add_argument('input',type=Path);ap.add_argument('output',type=Path)
    args=ap.parse_args();args.output.mkdir(exist_ok=True,parents=True)
    data=json.loads(args.input.read_text(encoding='utf-8'))
    for idx,(d,h) in enumerate(paginate(data),1):
        stem=data['id']+f'-p{idx:02d}'
        (args.output/(stem+'.json')).write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        (args.output/(stem+'.svg')).write_text(height(d)[1],encoding='utf-8')
        print(stem,round(h))
