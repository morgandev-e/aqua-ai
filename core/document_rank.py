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
        coverage=set();pos=length;last=0
        end=min(length,start+WIDTH)
        for term,intervals in index.items():
            i=bisect_left(positions[term],start)
            if i<len(intervals) and intervals[i][1]<=end:
                coverage.add(term);pos=min(pos,intervals[i][0]);last=max(last,intervals[i][1])
        return frozenset(coverage),pos if coverage else start,last if coverage else start
    def score(start):
        coverage,pos,last=visible(start)
        return (len(coverage),-(last-pos),-abs((pos-start)-CONTEXT),-start)
    start=max(starts,key=score)
    covered,first,last=visible(start)
    return start,covered,(first,last)

def recover_coverage(candidates,terms,limit,chosen,seen):
    """Bounded subset search over the available single-span coverage masks.

    Existing greedy ranking wins ties; only replace if more source tokens
    appear. Packed single windows on a line are nonoverlapping by construction.
    No global optimality claim when candidate/transition caps are reached.
    """
    bits={t:1<<i for i,t in enumerate(terms)}
    def mask(covered):
        return sum(bits[t] for t in covered)
    target=0
    options={}
    # Pick the best single-span representative for each coverage signature.
    for rows,covered,_,_,rank,width,texts in candidates:
        if len(rows)!=1 or not covered:continue
        m=mask(covered);target|=m
        quality=(width,rank,rows)
        if m not in options or quality<options[m][0]:
            options[m]=(quality,rows[0])
    old=mask(seen)
    if old==target or len(options)>64 or not options:
        return chosen
    ordered=sorted(options,key=lambda m:(-m.bit_count(),options[m][0],m))
    frontier={0:()};visited={0}
    best=old.bit_count();best_path=None;steps=0
    for _ in range(limit):
        next_frontier={}
        for existing,path in frontier.items():
            for m in ordered:
                steps+=1
                if steps>120000:
                    return set(best_path) if best_path is not None else chosen
                updated=existing|m
                if updated in visited or updated in next_frontier:continue
                row=options[m][1]
                if any(row[0]==i and abs(row[1]-a)<WIDTH for i,a in path):
                    continue
                next_path=path+(row,)
                next_frontier[updated]=next_path
                if (updated&old)==old and updated.bit_count()>best:
                    best=updated.bit_count();best_path=next_path
                    if updated==target:return set(best_path)
        if not next_frontier:break
        visited.update(next_frontier)
        frontier=next_frontier
    return set(best_path) if best_path is not None else chosen


def select(lines,pages,terms,limit,*,multiple=False):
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
    offsets={};coverage={};bounds={};alternates={}
    line_starts=[];cursor=0
    for line in lines:
        line_starts.append(cursor);cursor+=len(line)+1
    for idx,items in hits.items():
        offset,visible,interval=best_excerpt(items,len(lines[idx]))
        if visible and multiple and limit>1 and set(t for t,_,_ in items)-visible:
            # Pack left-to-right windows starting near the first uncovered
            # token, never splitting a complete token across a window boundary.
            # A packed set is used only if its union improves primary coverage.
            remaining=set(t for t,_,_ in items);scan_cursor=0;packed=[]
            ordered=sorted(items,key=lambda h:(h[1],h[2],h[0]))
            while remaining:
                first=next((a for t,a,b in ordered if t in remaining and a>=scan_cursor and b-a<=WIDTH),None)
                if first is None:break
                start=max(scan_cursor,first-CONTEXT)
                # For very long tokens, fit the token before choosing context.
                end=min(len(lines[idx]),start+WIDTH)
                seen=[(t,a,b) for t,a,b in items if start<=a<b<=end]
                terms_seen=frozenset(t for t,_,_ in seen)
                if not terms_seen & remaining:
                    start=first;end=min(len(lines[idx]),start+WIDTH)
                    seen=[(t,a,b) for t,a,b in items if start<=a<b<=end]
                    terms_seen=frozenset(t for t,_,_ in seen)
                if not terms_seen & remaining:break
                packed.append((start,terms_seen,(min(a for _,a,b in seen),max(b for _,a,b in seen))))
                remaining-=terms_seen;scan_cursor=end
            union=set().union(*(x[1] for x in packed))
            if visible<union:
                primary=max(packed,key=lambda x:(len(x[1]),-(x[2][1]-x[2][0]),-x[0]))
                offset,visible,interval=primary
                alternates[idx]=[x for x in packed if x!=primary]
        if visible:
            offsets[idx]=offset;coverage[idx]=visible
            bounds[idx]=tuple(line_starts[idx]+v for v in interval)
    def key(i):
        start=offsets.get(i,0)
        return " ".join(lines[i][start:start+WIDTH].casefold().split())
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
                spans=[bounds[k] for k in rows if k in bounds]
                width=max(b for a,b in spans)-min(a for a,b in spans)
                candidates.append((rows,frozenset(union),continuation,max_single,min(rank.get(k,10**9) for k in rows),width,tuple(key(k) for k in rows)))
    # Each packed window is an independent exact source interval.
    candidates=[(tuple((k,offsets.get(k,0)) for k in rows),covered,continuation,
                 single,position,width,texts)
                for rows,covered,continuation,single,position,width,texts in candidates]
    for i,windows in alternates.items():
        for start,covered,(a,b) in windows:
            excerpt=" ".join(lines[i][start:start+WIDTH].casefold().split())
            candidates.append((((i,start),),covered,False,len(covered),rank[i],b-a,(excerpt,)))
    chosen=set();seen=set();seen_text=set()
    def overlaps(rows):
        return any(i==j and (not multiple or abs(a-b)<WIDTH)
                   for i,a in rows for j,b in chosen)
    while len(chosen)<limit:
        viable=[x for x in candidates if len(x[0])<=limit-len(chosen) and not overlaps(x[0])]
        if not viable:break
        rows,covered,_,_,_,_,texts=max(viable,key=lambda x:(len(x[1]-seen),len(x[1]),x[2],x[3],
            all(t not in seen_text for t in x[6]),-x[5],-len(x[0]),-x[4],-x[0][0][0]))
        chosen.update(rows);seen.update(covered);seen_text.update(texts)
    if multiple:
        # Greedy may spend one scarce excerpt on a large but redundant
        # token set. Try a bounded alternative only for strictly more coverage.
        chosen=recover_coverage(candidates,terms,limit,chosen,seen)
        return sorted(chosen)
    return sorted(i for i,_ in chosen),offsets


def coverage(lines,pages,terms,citations):
    """Measure complete original-source token spans inside selected excerpts.

    Re-tokenizing a cropped string could invent a match at its boundary;
    FTS highlights are computed against the original source line instead.
    """
    if not terms:
        return dict(status="overview_only",terms=[],visible=[],not_selected=[],not_found=[],page_audit=None,excerpt_matches=[])
    selected={}
    for i,a,b in citations:selected.setdefault(i,[]).append((a,b))
    matches=set();visible_by_span={span:set() for span in citations}
    page_terms={}
    used=set("".join(lines))
    marker=next((chr(c) for c in range(0xE000,0xF900) if chr(c) not in used),None)
    if marker is None:raise ValueError("Document contains unsupported marker characters.")
    db=sqlite3.connect(":memory:")
    try:
        db.execute("create virtual table coverage_lines using fts5(line, tokenize='porter unicode61')")
        db.executemany("insert into coverage_lines(line) values (?)",[(line,) for line in lines])
        for term in terms:
            for i,marked in db.execute("select rowid-1,highlight(coverage_lines,0,?,?) from coverage_lines where coverage_lines match ?",(marker,marker,'"'+term+'"')):
                matches.add(term)
                if pages[i] is not None:
                    page_terms.setdefault(pages[i],set()).add(term)
                if i in selected:
                    found=list(occurrences(marked,marker))
                    for a,b in selected[i]:
                        if any(a<=x and y<=b for x,y in found):
                            visible_by_span[i,a,b].add(term)
    finally:db.close()
    visible=set().union(*visible_by_span.values())
    local=False
    ordered=sorted(citations)
    for n,(i,a,b) in enumerate(ordered):
        union=set();prev=None
        for j,x,y in ordered[n:]:
            if j-i>=3 or pages[j]!=pages[i] or not lines[j].strip():break
            if prev is not None:
                k,z=prev
                if not ((j==k and x==z) or
                        (j==k+1 and z==len(lines[k]) and x==0)):break
            union.update(visible_by_span[j,x,y])
            if set(terms)<=union:local=True;break
            prev=(j,y)
        if local:break
    status=("partial_matches" if set(terms)-visible else
            "contiguous_matches" if local else "distributed_matches")
    # Use only physical-page metadata and original-line FTS highlights.
    # A full page can still contain unrelated passages; no semantic claim.
    selected_pages={}
    for (i,a,b),found in visible_by_span.items():
        if pages[i] is not None:
            selected_pages.setdefault(pages[i],set()).update(found)
    page_audit=None
    if any(p is not None for p in pages):
        page_order=list(dict.fromkeys(p for p in pages if p is not None))
        required=set(terms)
        full=[p for p in page_order if required<=page_terms.get(p,set())]
        represented=[p for p in full if required<=selected_pages.get(p,set())]
        page_audit=dict(matching_pages=sum(bool(page_terms.get(p)) for p in page_order),
                        full_pages=full,selected_full_pages=represented,
                        unrepresented_full_pages=[p for p in full if p not in represented])
    return dict(status=status,terms=list(terms),visible=[t for t in terms if t in visible],
                not_selected=[t for t in terms if t in matches-visible],
                not_found=[t for t in terms if t not in matches],
                page_audit=page_audit,
                excerpt_matches=[dict(line=i+1,offset=a,terms=[t for t in terms if t in visible_by_span[i,a,b]])
                                 for i,a,b in ordered])
