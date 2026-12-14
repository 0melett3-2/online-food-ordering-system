#!/usr/bin/env python3
"""Render the accompanying sequence JSON into self-contained vector SVG.

Requires Python 3.10+ and Pillow for font metrics. No web service is used.
The JSON describes messages, notes, references, alternatives and groups;
it is a presentation source, not executable application code.
"""
from __future__ import annotations

import argparse
import html
import json
from pathlib import Path
from PIL import ImageFont

NAVY = '#17324D'
TEAL = '#087F8C'
PALE = '#EEF5FA'
GRAY = '#526477'
BORDER = '#A8BBCB'
WHITE = '#FFFFFF'
FONT_PATH = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
BOLD_PATH = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'


def font(size=20, bold=False):
    p = BOLD_PATH if bold else FONT_PATH
    try:
        return ImageFont.truetype(p, size)
    except OSError:
        return ImageFont.truetype('DejaVuSans.ttf', size)


def wrap(text, width, size=20, bold=False):
    face = font(size, bold)
    result = []
    for para in str(text).split('\n'):
        if not para:
            result.append('')
            continue
        current = ''
        for word in para.split(' '):
            candidate = (current + ' ' + word).strip()
            if face.getlength(candidate) <= width:
                current = candidate
                continue
            if current:
                result.append(current)
                current = ''
            # Split long identifiers without dropping or changing any character.
            while face.getlength(word) > width:
                cut = 1
                while cut < len(word) and face.getlength(word[:cut + 1]) <= width:
                    cut += 1
                # Prefer a slash / underscore boundary when not too far back.
                boundary = max(word.rfind('/', 0, cut), word.rfind('_', 0, cut))
                if boundary > cut * .55:
                    cut = boundary + 1
                result.append(word[:cut])
                word = word[cut:]
            current = word
        if current:
            result.append(current)
    return result or ['']


class Renderer:
    def __init__(self, data):
        self.data = data
        people = data['participants']
        if not 2 <= len(people) <= 5:
            raise ValueError('A sequence must contain 2–5 participants')
        self.people = people
        self.width = max(900, 220 * (len(people) - 1) + 220)
        self.xs = {p['id']: 110 + i * (self.width - 220) / (len(people) - 1)
                   for i, p in enumerate(people)}
        if len(self.xs) != len(people):
            raise ValueError('Participant IDs must be unique')
        self.parts = []
        self.used = set()

    def add(self, s):
        self.parts.append(s)

    def rect(self, x, y, w, h, fill=WHITE, stroke=BORDER, r=0, dash=False):
        attrs = ' stroke-dasharray="7 5"' if dash else ''
        self.add(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" '
                 f'rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="1.5"{attrs}/>')

    def text(self, lines, x, y, size=20, color=NAVY, bold=False, anchor='middle', leading=None):
        if isinstance(lines, str):
            lines = [lines]
        leading = leading or size * 1.38
        weight = '700' if bold else '400'
        for i, line in enumerate(lines):
            self.add(f'<text x="{x:.1f}" y="{y + i * leading:.1f}" font-family="DejaVu Sans" '
                     f'font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}">'
                     f'{html.escape(str(line))}</text>')

    def line(self, x1, y1, x2, y2, style='call'):
        dashed = ' stroke-dasharray="8 5"' if style == 'return' else ''
        marker = 'open' if style in ('return', 'async') else 'filled'
        self.add(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                 f'stroke="{NAVY}" stroke-width="1.8" marker-end="url(#{marker})"{dashed}/>')

    def message(self, item, y, depth):
        fr, to = item['from'], item['to']
        self.used |= {fr, to}
        x1, x2 = self.xs[fr], self.xs[to]
        style = item.get('style', 'call')
        if style not in ('call', 'return', 'async'):
            raise ValueError(style)
        if fr != to:
            cx = (x1 + x2) / 2
            # Only one message occupies a row, so its label may extend beyond
            # the endpoints. This avoids splitting route names into tiny chunks.
            label_width = min(max(360, abs(x2 - x1) - 24), self.width - 72)
            cx = min(max(cx, label_width/2 + 34), self.width-label_width/2-34)
            lines = wrap(item['text'], label_width, 20)
            height = len(lines) * 27 + 34
            text_width = max(font(20).getlength(s) for s in lines)
            self.rect(cx - text_width/2 - 5, y + 2, text_width + 10, len(lines)*27 + 1,
                      fill=WHITE, stroke=WHITE)
            self.text(lines, cx, y + 23, leading=27)
            self.line(x1, y + len(lines)*27 + 11, x2, y + len(lines)*27 + 11, style)
            return y + height
        # A self-call represents local logic and/or the named own-database operation.
        idx = next(i for i, p in enumerate(self.people) if p['id'] == fr)
        side = -1 if idx == len(self.people) - 1 else 1
        width = min(420, x1 - 92 if side == -1 else self.width - x1 - 92)
        lines = wrap(item['text'], width, 19)
        height = max(70, len(lines)*26 + 26)
        cx = x1 + side*42
        tx = cx + side*12
        anchor = 'end' if side == -1 else 'start'
        bx = tx - width if side == -1 else tx
        self.rect(bx - 3, y + 4, width + 6, height - 8, fill=WHITE, stroke=WHITE)
        self.text(lines, tx, y + 27, size=19, anchor=anchor, leading=26)
        marker = 'open' if style in ('return', 'async') else 'filled'
        self.add(f'<path d="M {x1:.1f},{y+10:.1f} H {cx:.1f} V {y+height-10:.1f} H {x1:.1f}" '
                 f'fill="none" stroke="{NAVY}" stroke-width="1.8" marker-end="url(#{marker})"/>')
        return y + height + 12

    def note(self, item, y, depth):
        over = item.get('over')
        if over:
            xs = [self.xs[p] for p in over]
            left, right = min(xs) - 105, max(xs) + 105
        else:
            left, right = 42 + depth*12, self.width - 42 - depth*12
        left = max(34 + depth*10, left)
        right = min(self.width - 34 - depth*10, right)
        is_ref = item['kind'] == 'ref'
        prefix = 'ref  ' if is_ref else ''
        lines = wrap(prefix + item['text'], right - left - 36, 18)
        height = len(lines)*25 + 26
        self.rect(left, y + 5, right-left, height, fill=PALE, stroke=TEAL if is_ref else BORDER, r=6)
        self.text(lines, (left+right)/2, y+30, size=18, leading=25)
        return y + height + 18

    def steps(self, steps, y, depth=0):
        for item in steps:
            kind = item['kind']
            if kind == 'message':
                y = self.message(item, y, depth)
            elif kind in ('note','ref'):
                y = self.note(item, y, depth)
            elif kind in ('alt','group'):
                start = y
                insert_at = len(self.parts)
                left = 22 + depth*12
                width = self.width - 2*left
                if kind == 'group':
                    branches = [{'label':item['label'], 'steps':item['steps']}]
                else:
                    branches = item['branches']
                    if not branches:
                        raise ValueError('alt must contain branches')
                for bidx, branch in enumerate(branches):
                    if bidx:
                        self.add(f'<line x1="{left}" y1="{y}" x2="{left+width}" y2="{y}" '
                                 f'stroke="{BORDER}" stroke-width="1.4" stroke-dasharray="7 4"/>')
                    label_lines = wrap(('alt ' if kind == 'alt' and bidx == 0 else '') +
                                       '[' + branch['label'] + ']', width - 30, 18, True)
                    h = 20 + 25*len(label_lines)
                    self.rect(left + 1, y + 1, width - 2, h, fill=PALE, stroke=PALE)
                    self.text(label_lines, left+14, y+26, size=18, bold=True, anchor='start',leading=25)
                    y = self.steps(branch['steps'], y + h + 13, depth+1)
                    y += 12
                self.parts.insert(insert_at, f'<rect x="{left}" y="{start}" width="{width}" height="{y-start}" '
                                  f'fill="white" fill-opacity="0.28" stroke="{BORDER}" stroke-width="1.6"/>')
                y += 20
            else:
                raise ValueError(f'Unknown step kind {kind}')
        return y

    def render(self):
        title = wrap(self.data['title'], self.width-70, 28, True)
        self.text(title, 34, 45, size=28, bold=True, anchor='start',leading=38)
        subtitle = wrap(self.data.get('subtitle',''), self.width-70, 17)
        sy = 45+len(title)*38
        self.text(subtitle, 34, sy, size=17, color=GRAY, anchor='start',leading=24)
        py = sy + len(subtitle)*24 + 22
        max_lines = max(len(wrap(p['label'],182,21,True)) for p in self.people)
        box_h = max(68, max_lines*29+24)
        for p in self.people:
            x = self.xs[p['id']]
            self.rect(x-100,py,200,box_h,fill=WHITE,stroke=TEAL,r=6)
            lines=wrap(p['label'],182,21,True)
            self.text(lines,x,py+(box_h-(len(lines)-1)*29)/2+7,size=21,bold=True,leading=29)
        lifecycle_at = len(self.parts)
        start = py+box_h
        end = self.steps(self.data['steps'],start+26)
        lifelines = []
        for p in self.people:
            x=self.xs[p['id']]
            lifelines.append(f'<line x1="{x}" y1="{start}" x2="{x}" y2="{end+12}" stroke="{BORDER}" '
                             'stroke-width="1.3" stroke-dasharray="7 6"/>')
            self.rect(x-86,end+12,172,8,fill=TEAL,stroke=TEAL,r=3)
        self.parts[lifecycle_at:lifecycle_at] = lifelines
        legend = ['Nét liền: lời gọi · Nét đứt: phản hồi · COMMIT: ghi bền vào DB của service',
                  'Các nhánh alt chỉ thực hiện theo điều kiện; ref dẫn tới sơ đồ chi tiết.']
        ly=end+54
        self.text(legend,34,ly,size=15,color=GRAY,anchor='start',leading=22)
        self.text('Online Food Ordering System · Diagrams v2.0 · Source: 0f9d822',34,ly+57,
                  size=14,color=GRAY,anchor='start')
        height=ly+80
        if self.used != set(self.xs):
            raise ValueError(f'Unused participants: {set(self.xs)-self.used}')
        defs=f'''<defs>
          <marker id="filled" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="{NAVY}"/></marker>
          <marker id="open" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10" fill="none" stroke="{NAVY}" stroke-width="1.5"/></marker>
        </defs>'''
        desc=html.escape(self.data.get('subtitle',''))
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.width}" height="{height}" '
                f'viewBox="0 0 {self.width} {height}"><title>{html.escape(self.data["title"])}</title>'
                f'<desc>{desc}</desc><rect width="100%" height="100%" fill="white"/>{defs}'
                + ''.join(self.parts) + '</svg>')


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('input',type=Path)
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    data=json.loads(args.input.read_text(encoding='utf-8'))
    out=args.output or args.input.with_suffix('.svg')
    out.write_text(Renderer(data).render(),encoding='utf-8')
    print(out)


if __name__=='__main__':
    main()
