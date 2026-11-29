#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PDF -> 生词表 HTML（牛津高阶 CEFR 分级 + 原文对照 + 打印）
用法: python3 vocab.py 试卷.pdf [--b1] [--out 目录]
"""
import re, sys, os, json, sqlite3, subprocess, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.environ.get("OALD_DB", "/var/minis/shared/词典索引/oald.db")
TPL = os.path.join(HERE, "..", "assets", "template.html")
if not os.path.exists(TPL):
    TPL = os.path.join(HERE, "template.html")

STOP = set("""a an the i you he she it we they me him her them us my your his its our their this that these those
is am are was were be been being do does did done have has had having will would can could may might must shall should
and or but if so as than then there here what which who whom whose when where why how not no nor too very also just
only even still yet about above after again against all any both each few more most other some such own same
of in on at to for from by with without into onto over under between among through during before after up down out off
one two three four five six seven eight nine ten first second next last
yes oh ok ok okay mr mrs ms dr etc didn don doesn isn aren wasn wasn't weren hasn haven hadn couldn wouldn shouldn mustn needn won im ive id youd youll youre theyre thats whats heres theres""".split())

IRR = {'mice':'mouse','teeth':'tooth','feet':'foot','children':'child','men':'man','women':'woman',
 'people':'people','does':'do','did':'do','done':'do','was':'be','were':'be','been':'be','is':'be','are':'be','am':'be',
 'has':'have','had':'have','went':'go','gone':'go','came':'come','came':'come','took':'take','taken':'take',
 'made':'make','said':'say','saw':'see','seen':'see','knew':'know','known':'know','thought':'think',
 'found':'find','gave':'give','given':'give','told':'tell','became':'become','left':'leave','felt':'feel',
 'brought':'bring','began':'begin','begun':'begin','kept':'keep','held':'hold','wrote':'write','written':'write',
 'stood':'stand','heard':'hear','let':'let','meant':'mean','met':'meet','ran':'run','paid':'pay','sat':'sit',
 'spoke':'speak','spoken':'speak','lay':'lie','led':'lead','grew':'grow','grown':'grow','lost':'lose',
 'fell':'fall','fallen':'fall','sent':'send','built':'build','understood':'understand','drew':'draw',
 'drawn':'draw','broke':'break','broken':'break','spent':'spend','cut':'cut','rose':'rise','risen':'rise',
 'drove':'drive','drawn':'draw','chose':'choose','chosen':'choose','wore':'wear','worn':'wear',
 'won':'win','sold':'sell','taught':'teach','caught':'catch','fought':'fight','sought':'seek','bought':'buy',
 'thought':'think','brought':'bring','strove':'strive','striven':'strive','arose':'arise','awoke':'awake',
 'froze':'freeze','frozen':'freeze','stole':'steal','stolen':'steal','hid':'hide','hidden':'hide',
 'threw':'throw','thrown':'throw','flew':'fly','flown':'fly','blew':'blow','blown':'blow',
 'swam':'swim','swum':'swim','sang':'sing','sung':'sing','rang':'ring','rung':'ring','drank':'drink','drunk':'drink',
 'ate':'eat','eaten':'eat','rode':'ride','ridden':'ride','shone':'shine','dug':'dig','hung':'hang','struck':'strike','stricken':'strike','lying':'lie','lain':'lie','laid':'lay','got':'get','gotten':'get','forgot':'forget','forgotten':'forget'}

ALIAS = {'toward': 'towards', 'percent': 'per cent', 'towards': 'towards'}

def lemmas(w):
    out = [w]
    if w in IRR: out.insert(0, IRR[w])
    if w.endswith("'s"): out.append(w[:-2])
    if w.endswith("ies") and len(w) > 4: out.append(w[:-3] + "y")
    if w.endswith("es") and len(w) > 3: out += [w[:-1], w[:-2]]
    if w.endswith("s") and len(w) > 3 and not w.endswith("ss"): out.append(w[:-1])
    if w.endswith("ied") and len(w) > 4: out.append(w[:-3] + "y")
    if w.endswith("ier") and len(w) > 4: out.append(w[:-3] + "y")
    if w.endswith("iest") and len(w) > 5: out.append(w[:-4] + "y")
    if w.endswith("ed") and len(w) > 3:
        out += [w[:-2], w[:-1]]
        if len(w) > 4 and w[-3] == w[-4]: out.append(w[:-3])
    if w.endswith("ing") and len(w) > 4:
        if len(w) - 3 >= 3: out.append(w[:-3])
        if len(w) - 3 >= 2: out.append(w[:-3] + "e")
        if len(w) > 5 and w[-4] == w[-5]: out.append(w[:-4])
    if w.endswith("ly") and len(w) > 3: out += [w[:-2], w[:-2] + "e"]
    if w.endswith("er") and len(w) > 3:
        out += [w[:-2], w[:-2] + "e"]
        if len(w) > 4 and w[-3] == w[-4]: out.append(w[:-3])
    if w.endswith("est") and len(w) > 4: out += [w[:-3] + "e", w[:-3]]
    return out

def proper_nouns(raw):
    """句中（非句首）只以大写形式出现、从不以小写出现的词 → 专名"""
    seen_lower, seen_mid_upper = set(), set()
    for line in (l for p in raw.split('\f') for l in p.split('\n')):
        body = line.rstrip()
        prev_end = ''
        for m in re.finditer(r"[A-Za-z][A-Za-z'\-]*", body):
            tok = m.group(0)
            pre = body[:m.start()].rstrip()
            initial = (pre == '' or (prev_end and prev_end in '.!?:;\u2026\u201c\u201d"\'')
                       or pre.endswith(('.', '!', '?', ':')))
            # "Mrs. Gable" 里的缩写点不是句末，别把后面的专名当成句首词
            if initial and re.search(r'\b(Mr|Mrs|Ms|Dr|Prof|St)\.$', pre): initial = False
            if tok[0].islower():
                seen_lower.add(tok.lower())
            elif not initial:
                seen_mid_upper.add(tok.lower())
        if body:
            prev_end = body[-1]
    return {w for w in seen_mid_upper if w not in seen_lower}

def pdf_text(path):
    if path.lower().endswith(".pdf"):
        r = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", path, "-"],
                           capture_output=True, text=True)
        if r.returncode != 0: sys.exit("pdftotext 失败: " + r.stderr[:300])
        return r.stdout
    return open(path, encoding="utf-8", errors="replace").read()

HEAD = re.compile(r'^\s*(第[一二三四五六七]部分|第[一二三四五]节|[A-D]$|PART\s+[IVX]+|Section\s+[A-D])')
PART_KIND = {'一': '听力', '二': '阅读', '三': '语言运用', '四': '写作', '五': '写作'}
CN_NUM = {'一': '一', '二': '二', '三': '三', '四': '四', '五': '五'}

def build_sections(raw):
    """按 部分/节/篇章字母 切块；跨页不切；听力整体并成一块。
    返回 [(title, [(lineno, text)])]"""
    blocks, cur, part, ln = [], None, '', 0

    def close():
        if cur and cur['lines']:
            blocks.append(cur)

    for line in (l for p in raw.split('\f') for l in p.split('\n')):
        ln += 1
        t = line.strip()
        if not t:
            if cur is not None and cur['lines'] and cur['lines'][-1][1]:
                cur['lines'].append((ln, ''))
            continue
        m_part = re.match(r'^(第[一二三四五六七]部分)', t)
        m_sec = re.match(r'^(第[一二三四五]节)', t)
        is_letter = re.fullmatch(r'[A-D]', t) is not None
        if (m_part or m_sec or is_letter) and len(t) < 40:
            close()
            if m_part:
                part = PART_KIND.get(m_part.group(1)[1], '')
                title = part or t[:28]
            elif m_sec:
                title = (part + ' ' if part else '') + '第' + CN_NUM.get(m_sec.group(1)[1], '?') + '节'
            else:
                title = (part + ' ' if part else '') + t
            cur = dict(title=title, part=part, lines=[(ln, t)])
            continue
        if cur is None:
            cur = dict(title=t[:28], part=part, lines=[])
        cur['lines'].append((ln, t))
    close()

    # 合并：听力整体一块；过小的块（选项残片、跨页断行）并入上一块
    out = []
    for b in blocks:
        if out and (len(b['lines']) < 5 or (b['part'] == '听力' and out[-1]['part'] == '听力')):
            out[-1]['lines'] += b['lines']
            if b['part'] == '听力': out[-1]['title'] = '听力'
            continue
        out.append(b)
    return [(b['title'] or f'第{i+1}段', b['lines']) for i, b in enumerate(out) if b['lines']]

def main():
    args = sys.argv[1:]
    if not args: sys.exit(__doc__)
    path = args[0]
    min_lv = 'b2'
    for a in args:
        if a == '--b1': min_lv = 'b1'
    name = os.path.splitext(os.path.basename(path))[0]
    name = re.sub(r'^(shared-[0-9A-F]+_)?', '', name)

    raw = pdf_text(path)
    proper = proper_nouns(raw)
    secs = build_sections(raw)
    con = sqlite3.connect(DB)
    cache = {}
    def look(key):
        if key in cache: return cache[key]
        r = con.execute("SELECT lv,pos,en,cn,ex,score FROM w WHERE key=?", (key,)).fetchone()
        cache[key] = r
        return r

    out_secs = []
    for si, (title, lines) in enumerate(secs):
        seg = '\n'.join(x[1] for x in lines)
        sents = [s.strip() for s in re.split(r'(?<=[.!?。])\s+', seg) if s.strip()]
        words, seen = [], set()
        for li, (_, t) in enumerate(lines):
            if not t: continue
            cjk = sum(1 for ch in t if '\u4e00' <= ch <= '\u9fff')
            cjk_heavy = cjk > 0.25 * max(len(t), 1)
            for m in re.finditer(r"[A-Za-z][A-Za-z'\-]*", t):
                tok = m.group(0); w = tok.lower()
                if cjk_heavy and tok[0].isupper(): continue
                if w in proper and tok[0].isupper(): continue
                if w in STOP or len(w) < 3 or w in seen: continue
                best, src = None, None
                for v in lemmas(w) + [ALIAS[x] for x in lemmas(w) if x in ALIAS]:
                    r = look(v)
                    if r and (best is None or r[5] > best[5]):
                        best, src = r, v
                capitalized = tok[0].isupper()
                # 词典里无 CEFR 等级的大写词 = 人名/地名/机构名，整词大写缩写（PFAS/STEM）保留
                if best and not best[0] and capitalized and not tok.isupper():
                    continue
                if not best:
                    # 未收录：可能是超纲词/缩写，排除人名式首字母大写
                    if capitalized or not w.isalpha() or len(w) < 4: continue
                    lv = 'x'; pos = ''; en = ''; cn = ''; ex = []
                else:
                    lv = best[0] or 'x'
                    if lv in ('a1', 'a2'): continue
                    if lv == 'b1' and min_lv == 'b2': continue
                    pos, en, cn = best[1], best[2], best[3]
                    ex = [x.split('\t') for x in (best[4] or '').split('\n') if x]
                base = w if w in (src, tok.lower()) else (src or w)
                if base in seen: continue
                seen.add(w); seen.add(base)
                stem = base[:-1] if len(base) > 4 and base.endswith('e') else base
                cands = [s for s in sents if re.search(r'(?<![A-Za-z])' + re.escape(stem), s, re.I)]
                cands = [s for s in cands if len(s) >= 25 and
                         (s[0].isupper() or s[0].isdigit() or s[0] in '"\u201c(\''
                          or '\u4e00' <= s[0] <= '\u9fff')]
                cands.sort(key=len)
                if cands:
                    ctx = cands[0][:200]
                else:
                    near = ' '.join(x[1] for x in lines[max(0, li - 1):li + 2] if x[1])
                    ctx = near[:200]
                ctx = ' '.join(ctx.split())
                words.append(dict(w=src or w, pos=pos, cn=cn or '—', note='', lv=lv,
                                  en=en, dex='', ex=ex, ctx=ctx))
        kept = []
        for wd in words:
            d0 = wd['w'].lower()
            fam = set(lemmas(d0)) | {d0}
            if any(k['w'].lower() == d0 or k['w'].lower() in fam
                   or d0 in set(lemmas(k['w'].lower())) for k in kept):
                continue
            kept.append(wd)
        words = kept
        if words:
            out_secs.append(dict(id=f's{si}', title=title[:34], text=seg,
                                 lines=[[n, t] for n, t in lines], words=words))

    # 原文对照：长句行按句切分（一句一行），自然段之间留空行，避免整段挤成一坨
    for sec in out_secs:
        flat = []
        for n, t in sec['lines']:
            if len(t) > 160:
                parts = [q.strip() for q in re.split(r'(?<=[.!?])\s+', t) if q.strip()]
                flat += [[n, q] for q in parts] + [[n, '']]
            else:
                flat.append([n, t])
        sec['lines'] = flat

    data = dict(sections=out_secs)
    tpl = open(TPL, encoding='utf-8').read()
    html = tpl.replace('__DATA__', json.dumps(data, ensure_ascii=False, separators=(',', ':')))
    html = html.replace('__TITLE__', name)
    outdir = '/var/minis/attachments'
    for i, a in enumerate(args):
        if a == '--out' and i + 1 < len(args): outdir = args[i + 1]
    out = os.path.join(outdir, f"{name}_生词表.html")
    os.makedirs(outdir, exist_ok=True)
    open(out, 'w', encoding='utf-8').write(html)
    n = sum(len(s['words']) for s in out_secs)
    print(f'OK  {out}   {n} 词 / {len(out_secs)} 段   {os.path.getsize(out)//1024} KB')

if __name__ == '__main__':
    main()
