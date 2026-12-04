from dataclasses import replace

def plan(clips, spans, total, padding=150):
    if any(a<=0.01 and b*1000>=total-10 for a,b in spans): return list(clips),[],[]
    ranges=[]
    for a,b in sorted(spans):
        a=max(0,round(a*1000)+padding); b=min(total,round(b*1000)-padding)
        if b<=a: continue
        if ranges and a<=ranges[-1][1]: ranges[-1]=(ranges[-1][0],max(b,ranges[-1][1]))
        else: ranges.append((a,b))
    kept=[]; removed=[]; steps=[]
    for c in clips:
        pos=c.start; parts=[]
        for a,b in ranges:
            a=max(a,c.start); b=min(b,c.end)
            if b<=a: continue
            # Preserve tiny audible fragments instead of deleting them implicitly.
            if 0<a-pos<100 or 0<c.end-b<100: continue
            if a>pos: parts.append(replace(c,start=pos,end=a,transition='cut'))
            removed.append((a,b)); steps.append((a,b)); pos=b
        if pos<c.end: parts.append(replace(c,start=pos))
        kept.extend(parts)
    if not kept or len(kept)>1000: return list(clips),[],[]
    return kept,removed,steps
