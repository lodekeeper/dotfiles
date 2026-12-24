import re, sys
diff = open(sys.argv[1]).read().splitlines()
TAG = re.compile(r'\[(New|Modified|Removed) in [^\]]*\]\s?')
COMMENT = re.compile(r'^\s*(//|///|/\*\*|\*|\*/)')
file = None; rem=[]; add=[]; problems=[]; stats={'files':0,'rewritten':0,'deleted_tag_only':0}
def flush():
    global rem, add
    if not rem and not add: return
    for l in rem+add:
        if not COMMENT.match(l): problems.append((file,'non-comment line',l))
    stripped=[TAG.sub('',l,count=1) for l in rem]
    # tag-only lines: after stripping, only comment marker + whitespace remains
    kept=[s for s,o in zip(stripped,rem) if re.sub(r'^\s*(//+|/\*\*|\*)\s*','',s).strip()!='' ]
    dropped=[o for s,o in zip(stripped,rem) if re.sub(r'^\s*(//+|/\*\*|\*)\s*','',s).strip()=='']
    for o in rem:
        if not TAG.search(o): problems.append((file,'removed line w/o tag',o))
    if kept!=add: problems.append((file,'mismatch',rem,add))
    stats['rewritten']+=len(add); stats['deleted_tag_only']+=len(dropped)
    rem=[]; add=[]
for l in diff:
    if l.startswith('diff --git'):
        flush(); file=l.split(' b/')[-1]; stats['files']+=1; continue
    if l.startswith('---') or l.startswith('+++') or l.startswith('index ') or l.startswith('@@'):
        flush(); continue
    if l.startswith('-'): rem.append(l[1:])
    elif l.startswith('+'): add.append(l[1:])
    else: flush()
flush()
print(stats)
for p in problems: print('PROBLEM', p)
print('problems:', len(problems))
