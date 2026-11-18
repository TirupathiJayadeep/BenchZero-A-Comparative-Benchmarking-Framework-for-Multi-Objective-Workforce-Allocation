import re, glob, os, sys
D=sys.argv[1] if len(sys.argv)>1 else os.path.join(os.path.dirname(os.path.abspath(__file__)),'..')+os.sep
docs={os.path.basename(p)[:-3]:open(p,encoding='utf8').read() for p in glob.glob(D+'*.md')}
problems=[]; notes=[]
def P(m): problems.append(m); print("PROBLEM:",m)
print("docs:",len(docs)); 
# --- decisions
reg=docs['DECISION_REGISTER']
rows=re.findall(r"^\| (D\d+) \|(.*)$",reg,flags=re.M)
dec={}
for did,rest in rows:
    if did in dec: continue
    dec[did]=rest
tbl=[d for d in dec if re.search(r"\*\*(PENDING AUTHOR APPROVAL|PAPER-DERIVED|APPROVED)",dec[d])]
print("decisions with status in register table:",len(tbl))
if len(tbl)!=21: P("register table should hold 21 decisions with status")
paper=[d for d in tbl if "PAPER-DERIVED" in dec[d]]
approved=[d for d in tbl if re.search(r"\*\*APPROVED",dec[d])]
pend=[d for d in tbl if "PENDING AUTHOR APPROVAL" in dec[d]]
print("paper-derived:",sorted(paper,key=lambda x:int(x[1:])),"| approved:",sorted(approved,key=lambda x:int(x[1:])),"| pending:",len(pend))
if len(paper)+len(approved)+len(pend)!=21: P("status classes do not partition the 21 decisions")
# approval record: pending rows must be blank, approved rows must carry a date
recblank=set(re.findall(r"^\| (D\d+) \| — \| — \|",reg,flags=re.M))
if recblank!=set(pend): P(f"blank approval-record rows {sorted(recblank)} != pending set {sorted(pend)}")
for d in approved:
    m=re.search(rf"^\| {d} \| (APPROVED[^|]*)\| (\d{{4}}-\d{{2}}-\d{{2}}) \|",reg,flags=re.M)
    if not m: P(f"{d} is APPROVED in the table but has no dated entry in the Approval Record")
cnt=re.search(r"approval count: (\d+) of 21",reg)
if not cnt or int(cnt.group(1))!=len(approved): P(f"approval count line {cnt.group(1) if cnt else None} != {len(approved)}")
# --- other docs must not define status
for n,t in docs.items():
    if n in('DECISION_REGISTER','ANTIGRAVITY_MASTER_INSTRUCTIONS'): continue
    for w in ("BASELINE","in force","author-approved","APPROVED by the author"):
        for m in re.finditer(w,t):
            P(f"{n}: contains '{w}' near: {t[max(0,m.start()-50):m.end()+50]!r}")
    if not re.search(r"Status \(package v1\.\d+\)",t) and "Approval status:" not in t: P(f"{n}: missing status banner")
# D references valid
for n,t in docs.items():
    for d in set(re.findall(r"\bD(\d+)\b",t)):
        if not (1<=int(d)<=21): P(f"{n}: reference to D{d}")
# every pending decision tagged somewhere in spec docs
tag=set()
for n,t in docs.items():
    if n in('DECISION_REGISTER','ANTIGRAVITY_MASTER_INSTRUCTIONS'): continue
    for m in re.finditer(r"\[[^\]]*PENDING ([^\]]*)\]",t):
        tag|=set(re.findall(r"D(\d+)",m.group(1)))
stale=[d for d in approved if d[1:] in tag]
for d in stale: P(f"{d} is approved but still appears in a [PENDING ...] tag")
untagged=[d for d in pend if d[1:] not in tag]
print("pending decisions never tagged inline:",untagged)
for d in untagged: notes.append(f"{d} has no inline [PENDING] tag in spec docs (acceptable only if it is a roadmap/test-level decision)")
# --- gate matrix vs roadmap table
gm={}
sec=reg[reg.index("## 5. Gate matrix"):reg.index("## 6. Approval Record")]
for line in sec.splitlines():
    m=re.match(r"\| (\d+) \| (.*?) \| (.*) \|$",line)
    if m: gm[int(m.group(1))]=(m.group(2),m.group(3))
def ids(txt):
    txt=re.sub(r"\([^)]*paper-derived[^)]*\)","",txt)
    return set(re.findall(r"D\d+",txt))-{"D8","D11","D15"}
rm=docs['IMPLEMENTATION_ROADMAP']
tab=rm[rm.index("| Phase | Title"):rm.index("(Paper-derived decisions")]
rt={}
for line in tab.splitlines():
    m=re.match(r"\| (\d+) \| .*? \| .*? \| (.*) \|$",line)
    if m: rt[int(m.group(1))]=m.group(2)
for ph in range(1,14):
    a=ids(gm[ph][1]) if ph!=1 else ids(gm[ph][1])
    b=ids(rt[ph])
    if ph==1: a|=ids(gm[1][1])
    if a!=b: P(f"gate mismatch phase {ph}: register {sorted(a)} vs roadmap table {sorted(b)}")
# phase 0B
b0=ids(rt[0]); a0=ids(gm[0][1])
if a0!=b0: P(f"phase0 gate mismatch {sorted(a0)} vs {sorted(b0)}")
# gate lines inside phases
for ph in range(1,15):
    m=re.search(rf"^## Phase {ph} —[^\n]*\n\*\*Decision gate[^\n]*",rm,flags=re.M)
    if not m: P(f"phase {ph}: no decision gate line"); continue
    gl=ids(m.group(0)); 
    tabset=ids(rt[ph])
    if ph<14 and gl!=tabset: P(f"phase {ph} gate line {sorted(gl)} != table {sorted(tabset)}")
# phase labels
labels=["**Files","**Prerequisites","**Tasks","**Expected outputs","**Tests","**Completion criteria","**Decision gate"]
parts=re.split(r"^## (Phase \d+[^\n]*)\n",rm,flags=re.M)
for i in range(1,len(parts),2):
    miss=[l for l in labels if l not in parts[i+1]]
    if miss: P(f"{parts[i][:30]}: missing {miss}")
# --- parameter Basis ids
bd=docs['BENCHMARK_DESIGN']; reg2=bd[bd.index("## 2. Parameter registry"):bd.index("## 3. Instance set")]
basis=set()
for line in reg2.splitlines():
    if re.match(r"\| `[a-z_.0-9]+` \|",line):
        cells=[c.strip() for c in line.strip().strip('|').split('|')]
        basis|=ids(cells[-1])
print("Basis-column decisions:",sorted(basis,key=lambda x:int(x[1:])), "| 0B gate:",sorted(a0,key=lambda x:int(x[1:])))
if basis!=a0: P(f"0B gate {sorted(a0)} != union of Basis ids {sorted(basis)}")
# --- test/AC/section ids (reuse earlier logic)
def norm(pre,n): return f"{pre}-{int(n)}"
defd=set()
for n in ('TESTING_STRATEGY','PARETO_METRICS','STATISTICAL_ANALYSIS'):
    for line in docs[n].splitlines():
        m=re.match(r"\| ((?:U|SV|IN|AR|RG|PM|ST))-(\d+) \|",line)
        if m: defd.add(norm(m.group(1),m.group(2)))
def expand(txt):
    out=set()
    for m in re.finditer(r"\b(U|SV|IN|AR|RG|PM|ST)-(\d+)(?:\s*[…–]\s*(?:\1-)?(\d+))?",txt):
        a=int(m.group(2)); b=int(m.group(3)) if m.group(3) else a
        for x in range(a,b+1): out.add(f"{m.group(1)}-{x}")
    return out
for n in ('IMPLEMENTATION_ROADMAP','ACCEPTANCE_CRITERIA','ALGORITHM_DESIGN','TESTING_STRATEGY','ANTIGRAVITY_MASTER_INSTRUCTIONS'):
    for tid in sorted(expand(docs[n])):
        if tid not in defd: P(f"{n}: references undefined test {tid}")
acdef={m.group(1) for m in re.finditer(r"\| (AC-[A-Z0-9]+-\d+) \|",docs['ACCEPTANCE_CRITERIA'])}
for m in re.finditer(r"AC-(P\d+|G)-(\d+)(?:…(?:AC-(?:P\d+|G)-)?(\d+))?",rm):
    a=int(m.group(2)); b=int(m.group(3)) if m.group(3) else a
    for x in range(a,b+1):
        if f"AC-{m.group(1)}-{x}" not in acdef: P(f"roadmap: AC-{m.group(1)}-{x} undefined")
heads={n:set(m.group(1) for m in re.finditer(r"^#{2,4} (\d+(?:\.\d+)*[a-z]?)\.? ",t,flags=re.M)) for n,t in docs.items()}
for n,t in docs.items():
    for m in re.finditer(r"([A-Z][A-Z_]+)(?:\.md)?`?\s*§\s*(\d+(?:\.\d+)*[a-z]?)",t):
        d,s=m.group(1),m.group(2)
        if d in heads and s not in heads[d]: P(f"{n}: {d} §{s} not found")
    for m in re.finditer(r"\b(MM|SA)\s*§\s*(\d+(?:\.\d+)*)",t):
        d={'MM':'MATHEMATICAL_MODEL','SA':'SYSTEM_ARCHITECTURE'}[m.group(1)]
        if m.group(2) not in heads[d]: P(f"{n}: {m.group(1)} §{m.group(2)} not found")
# --- stale counts
for n,t in docs.items():
    for m in re.finditer(r"\b(12 (?:blueprint|specification|documents|files)|twelve)",t):
        notes.append(f"{n}: mention '{m.group(0)}' near {t[max(0,m.start()-40):m.end()+40]!r}")
print("\nNOTES:"); [print(" -",x[:200]) for x in notes]
print("\nTOTAL PROBLEMS:",len(problems))
