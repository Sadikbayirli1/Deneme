"""Deterministic context-aware editing. Sampled signals are proxies, not semantic AI."""
from dataclasses import dataclass, field
from copy import deepcopy
from statistics import median
from core.edit_model import Segment
from core.flow_policy import aggressive, enforce, safe_transition

STEP=250
@dataclass
class Signals:
    motion:list=field(default_factory=list)
    light:list=field(default_factory=list)
    color:list=field(default_factory=list)
    audio:list=field(default_factory=list)
    beats:list=field(default_factory=list)
    motion_x:list=field(default_factory=list)
    sound_hits:list=field(default_factory=list)
    death_ranges:list=field(default_factory=list)
    sound_templates_available:bool=False
    death_scan_status:str="unknown"
    def at(self,series,t,default=0.):
        a=getattr(self,series)
        return a[max(0,min(len(a)-1,int(t)//STEP))] if a else default
    def mean(self,series,a,b,default=0.):
        values=getattr(self,series)[max(0,a//STEP):max(0,(b+STEP-1)//STEP)]
        return sum(values)/len(values) if values else default
    def peak(self,series,a,b):
        return max(getattr(self,series)[max(0,a//STEP):max(0,(b+STEP-1)//STEP)],default=0.)

@dataclass
class Plan:
    clips:list
    removed:list
    report:list
    duration:int
    format:str
    events:int=0
    candidate_times:list=field(default_factory=list)
    fallback:bool=False
    protected_ranges:list=field(default_factory=list)

# Independent rules / safeguards, each used in the decision pipeline below.
RULES=(
 'Kill değişimini birincil olay kabul et','Sıfırlanmayı kill sayma','Tekrarlanan olayları birleştir',
 'Kaynak sınırlarını koru','Stile göre hazırlık süresi','Tepki süresini sesle genişlet',
 'Hareketli hazırlığı koru','Yakın olayları tek sahnede birleştir','Sessiz ama hareketli anı koru',
 'Sessiz ve hareketsiz uçları kısalt','Kill çevresini sessizlikten muaf tut','Çok kısa parçayı ele',
 'Kill yoksa ses ve hareket ortak zirvesi ara','Yetersiz kanıtta kaynağı koru','Olayları kronolojik sırala',
 'Shorts için ayrı süre bütçesi','Shorts için olay puanlama','Shorts açılışında ilk aksiyonu öne çıkar',
 'Yatayda daha uzun bağlam','Düşük ışıkta ölçülü aydınlatma','Soluk görüntüde renk desteği',
 'Aşırı parlak karede flaştan kaçın','Yüksek hareketli sahneye gereksiz zoom koyma',
 'Sakin sahnede hafif sinematik ton','Güçlü vurguya sınırlı punch','Kısa vurgu bölümünde ağır çekim',
 'Efektler arasında dinlenme alanı','Kesintisiz kaynakta düz kesim','Çok kısa klipte geçiş kullanma',
 'Sakin bağlantıda yumuşak çözünme','Ani ses/hareket değişiminde hızlı geçiş',
 'Ritme yakın bağlantıyı koru','Geçiş süresini klip süresine sınırla','Aynı geçişi art arda sınırlama',
 'Geçişin kill anını örtmesini önle','Ses giriş çıkışını yumuşat','Son klibe geçiş ekleme',
 'Klip sayısına güvenlik sınırı','Silinen aralıkları raporla','Kaynağı asla değiştirme')

def _merge(spans,gap=0):
    out=[]
    for a,b in sorted(spans):
        if b-a<100:continue
        if out and a<=out[-1][1]+gap:out[-1]=(out[-1][0],max(b,out[-1][1]))
        else:out.append((a,b))
    return out

def build_plan(total,events,signals,settings,vertical=False):
    from core.selection_policy import candidates, partitions, window, quiet_ranges, subtract, short_selection, event_action_score
    total=int(total);s=signals;style=settings.get('style','Hızlı Kill')
    confirmed_times={int(t) for t,a,b in events if 0<=t<total and 0<=a<b<=100 and b==a+1}
    candidate_times=[t for t in candidates(s,total,settings) if t>=settings.get("scope_start",0) and all(abs(t-k)>1800 for k in confirmed_times)]
    found=sorted(confirmed_times|set(candidate_times));fallback=not confirmed_times and bool(candidate_times)
    report=[f'Fallback aday seçimi: {"kullanıldı" if fallback else "kullanılmadı"}.']
    if not found:
        return Plan([Segment(0,total)] if total>=100 else [],[],report+['Doğrulanmış kill / izinli güçlü aday yok; kaynak korunuyor.', 'Montaja alınan doğrulanmış artış: 0/0'],total,'vertical' if vertical else '1080p60',0)
    parts=partitions(total,settings)
    event_windows=[(t,*window(t,s,settings,lo,hi,vertical)) for lo,hi in parts for t in found if lo<=t<hi]
    protected_ranges=[(a,b) for _,a,b in event_windows]
    spans=[]
    limited=vertical
    for lo,hi in parts:
        local=[(a,b) for a,b in protected_ranges if lo<=a<b<=hi]
        if limited or fallback:
            spans.extend(local if local else ([] if limited else [(lo,hi)]))
        elif not any(lo<=t<hi for t in confirmed_times):
            spans.append((lo,hi)) # An unclassified source is not a discard instruction.
        else:
            spans.extend(subtract([(lo,hi)],quiet_ranges(s,lo,hi,settings,local+list(s.death_ranges))))
    if not vertical and settings.get('horizontal_seconds',0):
        report.append('Yatay hedef süre güvenlikten öncelikli değil; doğrulanmış kill ve belirsiz görüntü korunur.')
    if limited:
        # Rank confirmed events by local joint activity, not unrelated peaks.
        budget=max(1000,round(settings.get('short_seconds',55)*1000)-2000)
        chosen=short_selection(event_windows,confirmed_times,s,budget)
        if not chosen:
            # No whole protected window fits: preserve rather than cut through the kill.
            report[0]='Fallback aday seçimi: kullanılmadı.'
            report.append('Hedef süreye tam olay penceresi sığmadı; kaynak korundu.')
            report.append(f'Montaja alınan doğrulanmış artış: {len(confirmed_times)}/{len(confirmed_times)}')
            return Plan([Segment(0,total)] if total>=100 else [],[],report,total,'vertical' if vertical else '1080p60',len(confirmed_times),[],False,protected_ranges)
        spans=chosen
    spans=_merge(spans)
    # Keep source joins distinct even when selection spans touch.
    spans=[(max(a,lo),min(b,hi)) for a,b in spans for lo,hi in parts if min(b,hi)-max(a,lo)>=100]
    if len(spans)>1000:
        report.append('Klip sınırı aşıldı; güvenli kaynak koruması.')
        spans=parts
    clips=[];last_special=-100000
    for a,b in spans:
        if b-a<100:continue
        light=s.mean('light',a,b,.5);motion=s.mean('motion',a,b,.04);color=s.mean('color',a,b,.35);energy=s.peak('audio',a,b)
        c=Segment(a,b,audio_fade=True,crop_x=max(.18,min(.82,s.mean('motion_x',a,b,.5))))
        if s.light and light<.18:c.effect='soft_lift'
        elif s.light and light>.85:c.effect='soft_highlight'
        elif s.color and color<.12 and .24<light<.80:c.effect='soft_vivid'
        elif aggressive(settings) and style=='Sinematik' and motion<.035 and .28<light<.72:c.effect='soft_cinema'
        confirmed=[t for t in found if t in confirmed_times and a<=t<b]
        if confirmed:c.event_ms=confirmed[0];c.kill_badge=bool(settings.get("badges",False))
        else:
            candidates=[(t,score) for t,score in s.sound_hits if a<=t<b and score>=.88 and any(abs(t-k)<=350 for k in candidate_times)]
            if candidates:c.audio_event_ms=max(candidates,key=lambda x:x[1])[0]
        clips.append(c)
    for a,b in zip(clips,clips[1:]):
        key,ms=safe_transition(a,b,s,found,settings)
        # Style-specific transition overrides
        if style=='Phonk' and key=='cut' and a.timeline_duration>1500 and b.timeline_duration>1500:
            key='fadeblack';ms=120
        elif style=='Smooth' and key=='cut':
            key='dissolve';ms=200
        elif style=='Agresif' and key=='cut' and a.timeline_duration>1000:
            key='zoomin';ms=150
        a.transition=key
        if key!='cut':a.transition_ms=ms
    if not clips:clips=[Segment(0,total)] if total>=100 else []
    enforce(clips,s,found,settings)
    covered=_merge([(c.start,c.end) for c in clips]);removed=[];pos=0
    for a,b in covered:
        if a>pos:removed.append((pos,a))
        pos=b
    if pos<total:removed.append((pos,total))
    duration=sum(c.timeline_duration for c in clips)-sum(c.transition_ms for c in clips[:-1] if c.transition!='cut')
    included={t for t in confirmed_times if any(c.start<=t<c.end for c in clips)}
    report.append(f'Montaja alınan doğrulanmış artış: {len(included)}/{len(confirmed_times)}')
    if len(included)<len(confirmed_times):
        scores={t:event_action_score(s,t,a,b) for t,a,b in event_windows}
        report.append(f'Shorts süre bütçesi nedeniyle {len(confirmed_times-included)} doğrulanmış olay dışarıda; manuel inceleme mümkün.')
        for t in sorted(confirmed_times-included):
            report.append(f'OLAY DIŞARIDA | {t} | Shorts süre bütçesi; eş zamanlı aksiyon puanı {scores[t]:.3f}; doğrulama geçerli, tam pencere seçilmedi')
    report.extend([f'{len(confirmed_times)} sayaç artışı · {len(found)-len(confirmed_times)} aday olay',f'{len(clips)} klip / {len(removed)} kaldırılan aralık',f'{sum(c.effect!="none" for c in clips)} renk/efekt · {sum(c.transition!="cut" for c in clips)} geçiş',f'{duration/1000:.1f} sn · '+('Shorts 9:16' if vertical else 'YouTube 16:9')])
    return Plan(clips,removed,report,duration,'vertical' if vertical else '1080p60',len(confirmed_times),candidate_times,fallback,protected_ranges)


def validate_settings(raw):
    if not isinstance(raw,dict):raise ValueError('OTO ayarları geçersiz.')
    style=raw.get('style','Hızlı Kill')
    if style not in ('Hızlı Kill','Sinematik','Ritimli','Phonk','Smooth','Agresif'):raise ValueError('Stil geçersiz.')
    out={'style':style}
    for k,lo,hi,default in [('before',.1,10,2.5),('after',.1,10,3.5),('threshold',-70,-10,-32),('silence',.1,5,.65)]:
        v=float(raw.get(k,default))
        if not lo<=v<=hi:raise ValueError('OTO ayar aralığı geçersiz.')
        out[k]=v
    from core.audio_events import GAMES
    game=raw.get('game','Genel');out['game']=game if game in GAMES else 'Genel'
    if 'use_candidates' not in raw and out['before']==1.5 and out['after']==2.:
        out['before'],out['after']=2.5,3.5
    out['use_candidates']=raw.get('use_candidates') is True
    out['death_calibrated']=bool(raw.get('death_calibrated',False))
    boundaries=raw.get('source_boundaries',[])
    out['source_boundaries']=sorted({t for t in boundaries if type(t) is int and 0<t<=1000000000})[:1000] if isinstance(boundaries,list) else []
    out['safe_fallback']=bool(raw.get('safe_fallback',True));out['strict_kills']=bool(raw.get('strict_kills',True));out['multiple_matches']=bool(raw.get('multiple_matches',False));out['require_zero']=bool(raw.get('require_zero',False))
    out['badges']=bool(raw.get('badges',False));out['protect_candidates']=out['use_candidates'];out['no_stutter']=bool(raw.get('no_stutter',True))
    out['music_folder']=str(raw.get('music_folder',''))[:2000]
    out['preview_quality']='fast' if raw.get('preview_quality')=='fast' else 'quality'
    out['intensity']=raw.get('intensity','Dengeli') if raw.get('intensity') in ('Güvenli','Dengeli','Agresif') else 'Dengeli'
    out['auto_proxy']=bool(raw.get('auto_proxy',True));out['sfx']=bool(raw.get('sfx',True));out['ramp']=bool(raw.get('ramp',True));out['flow']=bool(raw.get('flow',True))
    for k,default,lo,hi in [('horizontal_seconds',0,0,3600),('short_seconds',55,15,180)]:
        value=int(raw.get(k,default));out[k]=max(lo,min(hi,value))
    from core.auto_team import disabled_settings
    out['disabled_tasks']=disabled_settings(raw)
    return out


def serialize_analysis(events,signals,settings,*,source,report=()):
    from pathlib import Path
    stat=Path(source).stat()
    # Bound saved analysis; long sources can still use in-memory analysis.
    if max(map(len,(signals.motion,signals.light,signals.color,signals.audio)),default=0)>150000:return None
    return {'source_size':stat.st_size,'source_mtime':stat.st_mtime_ns,'events':events,'settings':validate_settings(settings),'report':list(report)[:2100],
            'signals':{k:[round(v,4) for v in getattr(signals,k)] for k in ('motion','light','color','audio')}|{'beats':list(signals.beats)[:10000],'motion_x':[round(v,4) for v in signals.motion_x],'sound_hits':signals.sound_hits[:10000],'death_ranges':signals.death_ranges[:10000],'sound_templates_available':signals.sound_templates_available,'death_scan_status':signals.death_scan_status}}


def restore_analysis(raw,source):
    from pathlib import Path
    if not isinstance(raw,dict):raise ValueError('Analiz yok.')
    stat=Path(source).stat()
    if (raw['source_size'],raw['source_mtime'])!=(stat.st_size,stat.st_mtime_ns):raise ValueError('Kaynak değişmiş.')
    data=raw['signals'];s=Signals()
    for k in ('motion','light','color','audio'):
        a=data[k]
        if not isinstance(a,list) or len(a)>150000 or any(type(v) not in (int,float) or not 0<=v<=1 for v in a):raise ValueError('Analiz serisi geçersiz.')
        setattr(s,k,a)
    beats=data.get('beats',[])
    if not isinstance(beats,list) or len(beats)>10000 or any(type(t) is not int or abs(t)>1000000000 for t in beats):raise ValueError('Ritim verisi geçersiz.')
    s.beats=beats
    s.motion_x=[float(v) for v in data.get("motion_x",[]) if isinstance(v,(int,float)) and 0<=v<=1][:150000]
    s.sound_hits=[(int(t),float(score)) for t,score in data.get("sound_hits",[]) if 0<=t<=1000000000 and 0<=score<=1][:10000]
    death=data.get('death_ranges',[])
    if not isinstance(death,list) or len(death)>10000 or any(not isinstance(r,(list,tuple)) or len(r)!=2 or any(type(t) is not int for t in r) or not 0<=r[0]<r[1]<=1000000000 for r in death):raise ValueError('Ölüm aralıkları geçersiz.')
    s.death_ranges=death
    s.sound_templates_available=bool(data.get('sound_templates_available',False))
    s.death_scan_status=data.get('death_scan_status','unknown')
    if s.death_scan_status not in ('unknown','uncalibrated','complete','failed'):s.death_scan_status='unknown'
    ev=raw['events']
    if not isinstance(ev,list) or len(ev)>10000 or any(not isinstance(e,(list,tuple)) or len(e)!=3 or any(type(v) is not int for v in e) or not (0<=e[0]<=1000000000 and 0<=e[1]<e[2]<=100) for e in ev):raise ValueError('Olay verisi geçersiz.')
    report=raw.get('report',[])
    if not isinstance(report,list) or any(not isinstance(t,str) for t in report):report=[]
    return (ev,s,validate_settings(raw['settings'])),report[:2100]
