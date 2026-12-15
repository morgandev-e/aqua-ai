"""Bounded local retrieval of exact, page-scoped excerpts. No answer synthesis."""
import re
from bisect import bisect_left
import sqlite3

WIDTH=260
CONTEXT=75
NUMERIC=re.compile(r"\s*(?:(?:USD|EUR|GBP|KES|JPY|CAD|AUD)\s+|[$€£¥]\s*)?[+−-]?\d[\d,.]*(?:\s*(?:%|USD|EUR|GBP|KES|JPY|CAD|AUD|million|billion|thousand|units))?\s*\.?\s*",re.I)

def occurrences(marked,marker):
    parts=marked.split(marker)
    if len(parts)%2!=1:raise ValueError("Invalid highlight.")
    pos=0
    for i,part in enumerate(parts):
        if i%2:yield pos,pos+len(part)
        pos+=len(part)

def best_excerpt(hits,length):
    """Rank terms that are actually visible in the 260-char excerpt."""
    starts={0}
    per_term={}
    for t,a,b in hits:
        starts.update((max(0,a-CONTEXT),max(0,b-WIDTH),a))
        per_term.setdefault(t,[]).append((a,b))
    index={t:sorted(set(intervals)) for t,intervals in per_term.items()}
    positions={t:[a for a,_ in intervals] for t,intervals in index.items()}
    def visible(start):
        # Same-term highlight spans are ordered and nonoverlapping.
        # One binary search per query term avoids scanning all occurrences
        # for every candidate offset (important on repetitive documents).
        coverage=set();pos=length
        end=min(length,start+WIDTH)
        for term,intervals in index.items():
            i=bisect_left(positions[term],start)
            if i<len(intervals) and intervals[i][1]<=end:
                coverage.add(term);pos=min(pos,intervals[i][0])
        return frozenset(coverage),pos if coverage else start
    def score(start):
        coverage,pos=visible(start)
        return (len(coverage),-abs((pos-start)-CONTEXT),-start)
    start=max(starts,key=score)
    return start,visible(start)[0]

def select(lines,pages,terms,limit):
    if not 1<=limit<=8:raise ValueError("Invalid excerpt budget.")
    db=sqlite3.connect(":memory:")
    try:
        db.execute("create virtual table spans using fts5(line, tokenize='porter unicode61')")
        db.executemany("insert into spans(line) values (?)",[(s,) for s in lines])
        used=set("".join(lines))
        marker=next((chr(c) for c in range(0xE000,0xF900) if chr(c) not in used),None)
        if marker is None:raise ValueError("Document contains unsupported marker characters.")
        query=" OR ".join('"'+t+'"' for t in terms)
        rank={idx:i for i,(idx,) in enumerate(db.execute("select rowid-1 from spans where spans match ? order by rank,rowid",(query,)))}
        hits={}
        for term in terms:
            for idx,marked in db.execute("select rowid-1,highlight(spans,0,?,?) from spans where spans match ?",(marker,marker,'"'+term+'"')):
                hits.setdefault(idx,[]).extend((term,a,b) for a,b in occurrences(marked,marker))
    finally:db.close()
    offsets={};coverage={}
    for idx,items in hits.items():
        offset,visible=best_excerpt(items,len(lines[idx]))
        if visible:offsets[idx]=offset;coverage[idx]=visible
    if not coverage:raise ValueError("No matching text. Try a term in the document.")
    # Every candidate is a contiguous block on a single physical page.
    # Additional rows are permitted only for complementary terms or a
    # short numeric continuation directly after a matching colon label.
    candidates=[]
    for i in range(len(lines)):
        union=set()
        max_single=0
        for j in range(i,min(i+min(3,limit),len(lines))):
            if not lines[j].strip() or pages[j]!=pages[i]:break
            terms_here=coverage.get(j,())
            union.update(terms_here);max_single=max(max_single,len(terms_here))
            if not union:continue
            continuation=(j==i+1 and i in coverage and lines[i].rstrip().endswith(":") and
                          len(lines[j])<=120 and bool(NUMERIC.fullmatch(lines[j])))
            if j==i or len(union)>max_single or continuation:
                rows=tuple(range(i,j+1))
                candidates.append((rows,frozenset(union),continuation,max_single,min(rank.get(k,10**9) for k in rows)))
    chosen=set();seen=set()
    while len(chosen)<limit:
        viable=[x for x in candidates if len(x[0])<=limit-len(chosen) and not chosen.intersection(x[0])]
        if not viable:break
        rows,covered,_,_,_=max(viable,key=lambda x:(len(x[1]-seen),len(x[1]),x[2],x[3],-len(x[0]),-x[4],-x[0][0]))
        chosen.update(rows);seen.update(covered)
    return sorted(chosen),offsets
