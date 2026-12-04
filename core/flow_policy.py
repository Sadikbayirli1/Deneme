"""Shared non-destructive automatic visual policy (source time in milliseconds)."""
from effects import HEAVY_EFFECTS, AUTO_COLOR_EFFECTS

KILL_MARGIN = 350
MIN_CLIP = 1800
REST_MS = 3500


def protected(start, end, events):
    return any(start <= t + KILL_MARGIN and end >= t - KILL_MARGIN for t in events)


def aggressive(settings):
    return settings.get('intensity') == 'Agresif' and not settings.get('flow', True)


def safe_transition(a, b, signals, events, settings, requested=None):
    """Return cut or a verified calm join. Missing evidence never licenses an effect."""
    if (settings.get('intensity') == 'Güvenli' or settings.get('no_stutter', True)
            or abs(a.end-b.start) < 100 or min(a.timeline_duration,b.timeline_duration) < MIN_CLIP
            or a.speed != 1 or b.speed != 1 or not signals.motion or not signals.audio):
        return 'cut', 0
    flow=settings.get('flow', True)
    ms=min(160 if flow else 240, a.timeline_duration//5,b.timeline_duration//5)
    if ms<150:return 'cut',0
    if protected(a.end-ms,a.end,events) or protected(b.start,b.start+ms,events):return 'cut',0
    for x,y in ((max(a.start,a.end-500),a.end),(b.start,min(b.end,b.start+500))):
        if (y+249)//250>min(len(signals.motion),len(signals.audio)) or signals.peak('motion',x,y)>.035 or signals.peak('audio',x,y)>.10:return 'cut',0
    if signals.light and abs(signals.at('light',a.end-1,.5)-signals.at('light',b.start,.5))>.12:return 'cut',0
    key='fade'
    if aggressive(settings) and requested in ('fade','dissolve','smoothleft','fadeblack'):key=requested
    return key,ms


def enforce(clips,signals,events,settings,*,preserve_manual=False,scope_start=0):
    """Final guard, even if optional task checkboxes are disabled."""
    last_effect_end=-REST_MS;last_join=-REST_MS;previous='cut';elapsed=0;changes=0
    for i,c in enumerate(clips):
        start=elapsed
        if c.end<=scope_start or preserve_manual:
            elapsed+=c.timeline_duration
            previous=c.transition
            continue
        old=(c.speed,c.motion,c.effect,c.color_effect,c.transition,c.transition_ms)
        heavy=c.effect in HEAVY_EFFECTS or c.motion!='none' or c.speed!=1 or c.color_effect in HEAVY_EFFECTS
        if heavy:
            if not aggressive(settings) or protected(c.start,c.end,events) or start-last_effect_end<REST_MS:
                c.speed=1.;c.motion='none'
                if c.effect in HEAVY_EFFECTS:c.effect='none'
                if c.color_effect in HEAVY_EFFECTS:c.color_effect='none'
            else:last_effect_end=start+c.timeline_duration
        for field in ('effect','color_effect'):
            value=getattr(c,field)
            if value not in AUTO_COLOR_EFFECTS and value not in HEAVY_EFFECTS and not aggressive(settings):setattr(c,field,'none')
        elapsed=start+c.timeline_duration
        if c.transition!='cut':
            key,ms=safe_transition(c,clips[i+1],signals,events,settings,c.transition) if i+1<len(clips) else ('cut',0)
            if key==previous or elapsed-last_join<REST_MS:key='cut'
            c.transition=key
            if key!='cut':c.transition_ms=min(c.transition_ms,ms);last_join=elapsed
        previous=c.transition
        changes+=old!=(c.speed,c.motion,c.effect,c.color_effect,c.transition,c.transition_ms)
    return changes
