"""Pure timeline geometry for insertion and independent A2 audio editing."""
def insertion_slot(clips, position):
    elapsed=0
    for i,clip in enumerate(clips):
        if position < elapsed+clip.timeline_duration/2:return i
        elapsed+=clip.timeline_duration
    return len(clips)

def insertion_target(index,slot,count):
    if not 0<=index<count or not 0<=slot<=count:return index
    return max(0,min(count-1,slot-(slot>index)))

def music_bounds(options, source_duration, timeline_duration):
    start=options.music_offset_ms
    available=max(0,source_duration-options.music_source_ms)
    length=min(available,options.music_length_ms or available,max(0,timeline_duration-start))
    return start,start+max(0,length)

def edit_music(mode,delta,start,source,length,source_duration,timeline_duration):
    """Clamp drag/trim to the source; left trim keeps the existing end fixed."""
    minimum=min(100,length)
    if mode=='move':return max(0,min(max(0,timeline_duration- min(100,length)),start+delta)),source,length
    if mode=='left':
        d=max(-min(source,start),min(length-minimum,delta))
        return start+d,source+d,length-d
    if mode=='right':return start,source,max(min(minimum,source_duration-source,timeline_duration-start),min(source_duration-source,timeline_duration-start,length+delta))
    raise ValueError('Bilinmeyen ses düzenleme işlemi')
