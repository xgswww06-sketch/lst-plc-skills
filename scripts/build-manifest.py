# -*- coding: utf-8 -*-
"""build-manifest.py — 从 ST 镜像生成 MANIFEST.md 目录索引（纯标准库）。

用法：
    python build-manifest.py --repo "E:\\Deepseek harness\\lst-mirror-git"
    python build-manifest.py --repo ... --out ...     # 默认写到 <repo>/MANIFEST.md

内容：
  - 概览：对象类型计数
  - 状态机步号表（CASE 数字标签 >= 3 的对象）
  - 对象清单：类型 / 行数 / 步数 / VAR 接口数 / 路径
"""
import argparse
import os
import re
import subprocess
import sys
import time

STEP_RE = re.compile(r'^[ \t]*(\d+)[ \t]*:', re.M)
DECL_RE = re.compile(r'^\s*(FUNCTION_BLOCK|PROGRAM|FUNCTION|INTERFACE|TYPE)\b[ \t]+([A-Za-z_][\w]*)', re.M)
VAR_BLOCK_RE = re.compile(r'^[ \t]*(VAR_INPUT|VAR_OUTPUT|VAR_IN_OUT|VAR|VAR_GLOBAL|VAR_EXTERNAL)\b', re.M)


def detect_kind(text):
    m = DECL_RE.search(text)
    if m:
        kw = m.group(1)
        if kw == 'FUNCTION_BLOCK':
            return 'FUNCTION_BLOCK'
        if kw == 'PROGRAM':
            return 'PROGRAM'
        if kw == 'FUNCTION':
            return 'FUNCTION'
        if kw == 'INTERFACE':
            return 'INTERFACE'
        if kw == 'TYPE':
            if re.search(r'\bSTRUCT\b', text):
                return 'STRUCT/DUT'
            if re.search(r'\bENUM\b', text):
                return 'ENUM/DUT'
            return 'TYPE/DUT'
    if 'VAR_GLOBAL' in text:
        return 'GVL'
    return 'ACTION/其它'


def count_vars(text):
    """统计各 VAR 段的条目数：{VAR_INPUT:n, VAR_OUTPUT:n, VAR_IN_OUT:n, VAR:n}"""
    counts = {}
    lines = text.splitlines()
    cur = None
    for ln in lines:
        s = ln.strip()
        head = re.match(r'^(VAR_INPUT|VAR_OUTPUT|VAR_IN_OUT|VAR_GLOBAL|VAR_EXTERNAL|VAR)\b', s)
        if head and not s.startswith('//'):
            cur = head.group(1)
            counts.setdefault(cur, 0)
            # 单行块 VAR_INPUT ... END_VAR 的情况很少，忽略
            if 'END_VAR' in s:
                cur = None
            continue
        if s.startswith('END_VAR'):
            cur = None
            continue
        if cur and ':' in ln and not s.startswith('//'):
            body = s.split('//')[0].strip()
            if ':' in body and re.match(r'^[A-Za-z_\u4e00-\u9fff][\w\u4e00-\u9fff]*\s*(,|\s*:)', body):
                # 逗号并列的多个变量按 1 条计（够用）
                counts[cur] = counts.get(cur, 0) + 1
    return counts


def git_rev(repo):
    try:
        out = subprocess.check_output(['git', '-C', repo, 'rev-parse', '--short', 'HEAD'],
                                      stderr=subprocess.DEVNULL)
        return out.decode('utf-8', 'ignore').strip()
    except Exception:
        return '?'


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', required=True, help='ST 镜像根目录')
    ap.add_argument('--out', default=None, help='输出 MANIFEST.md（默认 <repo>/MANIFEST.md）')
    ap.add_argument('--title', default='LST 工程 ST 镜像索引')
    args = ap.parse_args(argv)

    repo = os.path.abspath(args.repo)
    out_path = args.out or os.path.join(repo, 'MANIFEST.md')
    if not os.path.isdir(repo):
        print('not a directory: %s' % repo, file=sys.stderr)
        return 2

    items = []
    for root, _dirs, files in os.walk(repo):
        if '.git' in root.split(os.sep):
            continue
        for f in files:
            if not f.lower().endswith('.st'):
                continue
            full = os.path.join(root, f)
            try:
                with open(full, 'r', encoding='utf-8', errors='ignore') as fh:
                    text = fh.read()
            except OSError:
                continue
            name = os.path.splitext(f)[0]
            rel = os.path.relpath(full, repo).replace('\\', '/')
            kind = detect_kind(text)
            steps = [int(x) for x in STEP_RE.findall(text)]
            # 去重保序
            seen = set()
            steps_u = [s for s in steps if not (s in seen or seen.add(s))]
            vc = count_vars(text)
            items.append(dict(name=name, kind=kind, rel=rel, lines=text.count('\n') + 1,
                              steps=steps_u, vc=vc))

    items.sort(key=lambda x: (x['kind'], x['rel'].lower()))
    kinds = {}
    for it in items:
        kinds[it['kind']] = kinds.get(it['kind'], 0) + 1

    # 注意：不写生成时间 / 不写 HEAD —— 否则每次运行内容都变，快照会每次都有"假改动"
    L = []
    L.append('# %s' % args.title)
    L.append('')
    L.append('> 自动生成 `build-manifest.py` · 共 %d 个 .st' % len(items))
    L.append('> 先看本表定位对象和步号，再打开对应 .st 全文。修改前先 `git -C "<mirror>" log` 看最近变更。')
    L.append('')
    L.append('## 概览')
    L.append('')
    L.append('| 类型 | 数量 |')
    L.append('|---|---|')
    for k in sorted(kinds):
        L.append('| %s | %d |' % (k, kinds[k]))
    L.append('')
    L.append('## 状态机步号（数字步标签 ≥ 3 的对象）')
    L.append('')
    L.append('| 对象 | 类型 | 步数 | 步号（按出现顺序） |')
    L.append('|---|---|---|---|')
    for it in items:
        if len(it['steps']) >= 3:
            L.append('| %s | %s | %d | %s |' % (it['name'], it['kind'], len(it['steps']),
                                               ', '.join(str(s) for s in it['steps'])))
    L.append('')
    L.append('## 对象清单')
    L.append('')
    for k in sorted(kinds):
        L.append('### %s (%d)' % (k, kinds[k]))
        L.append('')
        L.append('| 对象 | 行数 | 步数 | VAR_IN | VAR_OUT | VAR_IN_OUT | 其它VAR | 路径 |')
        L.append('|---|---:|---:|---:|---:|---:|---:|---|')
        for it in items:
            if it['kind'] != k:
                continue
            vc = it['vc']
            L.append('| %s | %d | %d | %s | %s | %s | %s | %s |' % (
                it['name'], it['lines'], len(it['steps']),
                vc.get('VAR_INPUT', ''), vc.get('VAR_OUTPUT', ''),
                vc.get('VAR_IN_OUT', ''), vc.get('VAR', '') or vc.get('VAR_GLOBAL', ''),
                it['rel']))
        L.append('')

    with open(out_path, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write('\n'.join(L) + '\n')
    print('MANIFEST written: %s  (%d objects)' % (out_path, len(items)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
