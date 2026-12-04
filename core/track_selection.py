from core.smart_transition import mute_interval

def audio_interval(clip,source):
    boundaries=sorted({clip.start,clip.end,*[x for x in clip.audio_cuts if clip.start<x<clip.end]})
    source=max(clip.start,min(clip.end-1,int(source)))
    return next((a,b) for a,b in zip(boundaries,boundaries[1:]) if a<=source<b)

def split_audio(model,index,source):
    if not 0<=index<len(model.clips):return False
    c=model.clips[index];source=int(source)
    if not c.start+20<=source<=c.end-20:return False
    return model.modify(index,audio_cuts=sorted(set(c.audio_cuts+[source])))

def delete_audio(model,index,source):
    if not 0<=index<len(model.clips):return False
    c=model.clips[index];a,b=audio_interval(c,source)
    return model.modify(index,muted_ranges=mute_interval(c,a,b))
