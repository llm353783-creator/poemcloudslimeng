# -*- coding: utf-8 -*-
"""从 data/data.json 生成猜题题库 data/quiz.js（全部题目都由数据集里的真实句对派生）"""
import io, json, random, os

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, '..', 'data', 'data.json')
OUT = os.path.join(BASE, '..', 'data', 'quiz.js')
N_PER_SIDE = 250          # 李白题干 250 + 孟浩然题干 250 = 500
SEED = 20261120

TITLE_FIX = {'li:52598': '将进酒'}

d = json.load(io.open(DATA, encoding='utf-8'))
LI, MG, PAIRS = d['li_poems'], d['meng_poems'], d['pairs']


def title(side, pid):
    pm = (LI if side == 'li' else MG)[str(pid)]
    t = pm['title']
    if '%s:%s' % (side, str(pid)) in TITLE_FIX:
        t = TITLE_FIX['%s:%s' % (side, str(pid))]
    return t


def sent(side, pid, idx):
    return (LI if side == 'li' else MG)[str(pid)]['sentences'][idx]


# 每句 → 与之成对的对方句子（含 G）
pair_of = {'li': {}, 'meng': {}}
for p in PAIRS:
    pair_of['li'].setdefault((p['li_poem_id'], p['li_sent_idx']), []).append(
        (p['meng_poem_id'], p['meng_sent_idx'], p['g_raw']))
    pair_of['meng'].setdefault((p['meng_poem_id'], p['meng_sent_idx']), []).append(
        (p['li_poem_id'], p['li_sent_idx'], p['g_raw']))

# 全部句子池
pool = {'li': [], 'meng': []}
for sid, poems in (('li', LI), ('meng', MG)):
    for pid, pm in poems.items():
        for i, s in enumerate(pm['sentences']):
            if s and s.strip():
                pool[sid].append((pid, i, s))

rng = random.Random(SEED)

# 候选题干：所有真实句对
stems = {'li': [], 'meng': []}
for p in PAIRS:
    stems['li'].append((p['li_poem_id'], p['li_sent_idx'], p['meng_poem_id'], p['meng_sent_idx'], p['g_raw']))
    stems['meng'].append((p['meng_poem_id'], p['meng_sent_idx'], p['li_poem_id'], p['li_sent_idx'], p['g_raw']))

items = []
qid = 0
for side in ('li', 'meng'):
    other = 'meng' if side == 'li' else 'li'
    # 先放全站最高分的若干组（保证高分句对一定出现在题库里），再随机补齐
    top = sorted(stems[side], key=lambda x: -x[4])[:28]
    rest = stems[side][:]
    rng.shuffle(rest)
    cand = []
    for t in top + rest:
        if t not in cand:
            cand.append(t)
    made = 0
    for (spid, sidx, opid, oidx, g) in cand:
        if made >= N_PER_SIDE:
            break
        stem_text = sent(side, spid, sidx)
        correct_text = sent(other, opid, oidx)
        # 与题干成对的所有对方句（不能当干扰项，否则可能出现更高分）
        banned_keys = set(pair_of[side].get((spid, sidx), []))
        banned_text = set()
        for (bp, bi, bg) in banned_keys:
            banned_text.add(sent(other, bp, bi))
        banned_text.add(correct_text)

        chosen = []
        seen_text = {correct_text}
        tries = 0
        while len(chosen) < 3 and tries < 400:
            tries += 1
            pid2, idx2, s2 = rng.choice(pool[other])
            if s2 in seen_text:
                continue
            if s2 in banned_text:
                continue
            if len(s2) < 4:               # 太短的残句不做选项
                continue
            # 同一首诗里最多给一个干扰项，避免题目变成"同诗二选一"
            if any(c[0] == pid2 for c in chosen):
                continue
            seen_text.add(s2)
            chosen.append((pid2, idx2, s2))
        if len(chosen) < 3:
            continue

        opts = [(opid, oidx, correct_text, g, True)] + [(c[0], c[1], c[2], None, False) for c in chosen]
        rng.shuffle(opts)
        correct_i = next(i for i, o in enumerate(opts) if o[4])

        items.append({
            'id': qid,
            'stem_side': side,
            'stem_title': title(side, spid),
            'stem_idx': sidx,
            'stem': stem_text,
            'ask': 'meng' if side == 'li' else 'li',
            'g': g,
            'correct': correct_i,
            'opts': [{'title': title(other, o[0]), 'idx': o[1], 'sent': o[2]} for o in opts],
        })
        qid += 1
        made += 1

meta = {'count': len(items), 'seed': SEED, 'source': 'data.json (李白.csv / 孟浩然.csv / 李白-孟浩然.csv)'}
js = 'window.QUIZ = %s;\n' % json.dumps({'meta': meta, 'items': items}, ensure_ascii=False, separators=(',', ':'))
io.open(OUT, 'w', encoding='utf-8', newline='\n').write(js)
print('items:', len(items), 'bytes:', os.path.getsize(OUT))
