"""Auditable non-destructive director. Each task really executes or reports why skipped.
Agents are roles in a deterministic pipeline, not independent AI models or OS mice.
"""
from dataclasses import dataclass, asdict
from copy import deepcopy
from statistics import median
from bisect import bisect_right
from core.edit_model import Segment
from core.flow_policy import aggressive, enforce, protected, safe_transition
from core.auto_director import build_plan, _merge
from core.rhythm import fit_cuts
from core.selection_policy import subtract, merge, can_trim
from engine.export_options import ExportOptions

AGENTS=(('cut','Kurgu','#42d8c2'),('color','Renk','#e89cca'),('fx','Efekt','#ffb477'),('transition','Geçiş','#bba0ed'),('audio','Ses','#79d9a5'),('platform','Yayın','#86b8f2'))
TASKS=(
 ('cut','select','Olay bazlı kurgu'),('cut','bounds','Kaynak sınırları'),('cut','merge','Çakışan aralıkları birleştir'),('cut','protect','Doğrulanmış kill koruması'),('cut','death','Ölüm / izleme şablonu filtresi'),('cut','precision','Hassas kesim noktası'),('cut','rhythm','Ritme güvenli kesim'),('cut','removed','Kaldırılan aralıkları hesapla'),
 ('color','natural','Doğal renk tabanı'),('color','shadow','Karanlık sahneyi düzelt'),('color','highlight','Parlak sahneyi dengele'),('color','saturation','Soluk renkleri canlandır'),('color','style','Stile göre hafif ton'),('color','consistency','Komşu renkleri dengele'),('color','exposure_guard','Değişken ışık koruması'),
 ('fx','speed','Akıcı oyun hızı'),('fx','motion','Gereksiz zoom kontrolü'),('fx','badge','Kill rozeti aralığı'),('fx','accent','Ölçülü olay vurgusu'),('fx','spacing','Efektler arası mesafe'),('fx','detail_guard','Kısa klipte vurgu koruması'),
 ('transition','continuity','Kesintisiz kaynak kontrolü'),('transition','choose','Sahneye göre geçiş'),('transition','guard','Kill etrafında geçiş koruması'),('transition','limit','Geçiş süre sınırı'),('transition','seam','Geçiş çevresindeki hareket ve ses'),('transition','last','Son klibi temizle'),
 ('audio','fades','Ses kenarlarını yumuşat'),('audio','attack_guard','Çatışma sesini koru'),('audio','music','Yerel müzik seçimi'),('audio','gain','Müzik ses dengesi'),('audio','duck','Oyun sesini öne çıkar'),('audio','sfx','Ölçülü ses efektleri'),('audio','sfx_mix','Ses efekti yoğunluğu'),('audio','normalize','Ses normalizasyonu'),
 ('platform','profile','Platform boyutu'),('platform','crop','Dikey güvenli kadraj'),('platform','quality','Kalite ayarı'),('platform','budget','Süre bütçesi kontrolü'),('platform','coverage','Olay kapsama raporu'),('platform','pace','Kurgu temposu raporu'),('platform','validate','Son güvenlik kontrolü'),
)
SAFETY_TASKS={'bounds','protect','death','guard','limit','seam','last','validate','exposure_guard','attack_guard','detail_guard','continuity'}
STYLE_TASKS={'natural','shadow','highlight','saturation','style','consistency','speed','motion','badge','accent','spacing','choose','sfx','sfx_mix','crop'}
REPORT_TASKS={'removed','coverage','pace','budget'}
def task_category(key):
    return 'Güvenlik' if key in SAFETY_TASKS else 'Rapor' if key in REPORT_TASKS else 'Stil / Cila' if key in STYLE_TASKS else 'Aktif Kurgu'
TASK_IDS={t[1] for t in TASKS}
AGENT_IDS={a[0] for a in AGENTS}

def disabled_settings(raw):
    items=raw.get('disabled_tasks',[]) if isinstance(raw,dict) else []
    return sorted(set(x for x in items if isinstance(x,str) and x in TASK_IDS)) if isinstance(items,list) else []

def complement(clips,total):
    pos=0;out=[]
    for a,b in _merge([(max(0,c.start),min(total,c.end)) for c in clips]):
        if a>pos:out.append((pos,a))
        pos=max(pos,b)
    if pos<total:out.append((pos,total))
    return out

def duration(clips):
    return sum(c.timeline_duration for c in clips)-sum(c.transition_ms for c in clips[:-1] if c.transition!='cut')

class DirectorSession:
    def __init__(self,total,events,signals,settings,original,options,vertical=False,music_path='',scope_start=0):
        self.total=int(total);self.events=sorted({tuple(e) for e in events if 0<=e[0]<total and 0<=e[1]<e[2]<=100 and e[2]==e[1]+1})
        self.scope_start=int(scope_start) if not vertical else 0;self.times=[t for t,_,_ in self.events if t>=self.scope_start];self.signals=signals;self.settings=deepcopy(settings);self.vertical=vertical;self.music_path=music_path
        self.original=deepcopy(original);self.locked=[deepcopy(c) for c in self.original if c.end<=self.scope_start] if self.scope_start else [];self.original_options=deepcopy(options);self.disabled=set(disabled_settings(settings));self.reset()
    def reset(self):
        self.candidate_kept=[];self.clips=deepcopy(self.original);self.options=deepcopy(self.original_options);self.log=[];self.exclusions={};self.range_decisions=[];self.index=0;self.removed=[];self.base=None;self.fallback=False;self.rejected=False;self.death_removed_count=0;self.death_removed_ms=0;self.protected_ranges=[]
    def set_disabled(self,ids):
        self.disabled=set(ids)&TASK_IDS;self.settings['disabled_tasks']=sorted(self.disabled);self.reset()
    @property
    def finished(self):return self.index>=len(TASKS)
    def stage_status(self,agent):
        tasks=[t for t in TASKS if t[0]==agent];done=[r for r in self.log if r['agent']==agent]
        if all(t[1] in self.disabled for t in tasks):return 'Kapalı'
        if len(done)==len(tasks):return 'Tamam'
        return f'{len(done)}/{len(tasks)}' if done else 'Bekliyor'
    def covered_times(self):
        spans=_merge([(c.start,c.end) for c in self.clips]);starts=[a for a,b in spans]
        covered=set()
        for t in self.times:
            i=bisect_right(starts,t)-1
            if i>=0 and t<spans[i][1]:covered.add(t)
        return covered
    def step(self):
        if self.finished:return None
        agent,key,label=TASKS[self.index];self.index+=1
        before=self.covered_times()
        old_clips=[asdict(c) for c in self.clips];old_options=asdict(self.options)
        previous_ranges=[(c.start,c.end) for c in self.clips]
        if self.rejected:
            status='Atlandı';detail='Güvenilir olay yok; mevcut kurgu korunur.'
        elif key in self.disabled:
            status='Atlandı';detail='Kullanıcı kapattı.'
        else:
            if self.scope_start:
                self.clips=[c for c in self.clips if c.end>self.scope_start]
                old_original=self.original;self.original=[c for c in old_original if c.end>self.scope_start]
                try:detail=getattr(self,'task_'+key)()
                finally:
                    self.original=old_original;self.clips=deepcopy(self.locked)+self.clips
            else:detail=getattr(self,'task_'+key)()
            status='İşlendi' 
        after=self.covered_times()
        from core.kill_review import subtract_ranges
        why=label
        if key=='select':
            why=('Açık izinli güçlü aday pencereleri dışında; kill olmadığı kesin değil' if self.fallback else
                 'Shorts: hedef süre / olay penceresi seçimi' if self.vertical else
                 'Uzun, eş zamanlı düşük ses ve hareket; koruma penceresi dışında')
        for a,b in subtract_ranges(previous_ranges,[(c.start,c.end) for c in self.clips]):
            self.range_decisions.append((a,b,why))
        for t in after:self.exclusions.pop(t,None)
        for t in before-after:
            why=label
            if key=='select':
                why=next((line.split(' | ',2)[2] for line in self.base.report if line.startswith(f'OLAY DIŞARIDA | {t} | ')), 'Shorts hedef süre / olay penceresi puanlaması') if self.vertical and self.base else 'Yatay hedef süre / olay penceresi puanlaması' if self.settings.get('horizontal_seconds') else 'Olay penceresi seçimi / klip sınırı'
            self.exclusions[t]=why
        new_clips=[asdict(c) for c in self.clips];new_options=asdict(self.options)
        old_by_range={(c['start'],c['end']):c for c in old_clips};new_by_range={(c['start'],c['end']):c for c in new_clips}
        changed=sum(old_by_range.get(k)!=new_by_range.get(k) for k in old_by_range.keys()|new_by_range.keys());option_changes=sum(old_options[k]!=new_options[k] for k in old_options)
        if status=='İşlendi':detail+=f' | {changed} klip/aralık, {option_changes} çıktı ayarı değişti.'
        record=dict(agent=agent,key=key,label=label,status=status,detail=detail,category=task_category(key),changed=changed,option_changes=option_changes)
        self.log.append(record);self.removed=complement(self.clips,self.total)
        return record
    def run(self):
        while not self.finished:self.step()
        self.validate_final();return self
    def _each(self,fn):
        count=0
        for c in self.clips:
            if fn(c):count+=1
        return count
    def _set(self,c,key,value):
        if getattr(c,key)==value:return False
        setattr(c,key,value);return True
    def _mean(self,c,name,default):return self.signals.mean(name,c.start,c.end,default)
    def _events(self,c):return [t for t in self.times if c.start<=t<c.end]
    def _disconnected(self,i):return i<len(self.clips)-1 and abs(self.clips[i].end-self.clips[i+1].start)>=100
    def task_select(self):
        cfg=dict(self.settings,flow=True,scope_start=self.scope_start)
        self.base=build_plan(self.total,[e for e in self.events if e[0]>=self.scope_start],self.signals,cfg,self.vertical)
        accepted=[t for t in self.base.candidate_times if t>=self.scope_start]
        self.fallback=bool(self.base.fallback and accepted)
        self.protected_ranges=self.base.protected_ranges
        for line in self.base.report:
            if line.startswith('OLAY DIŞARIDA | '):
                _,t,why=line.split(' | ',2)
                self.exclusions[int(t)]=why
        if not self.times and not accepted:
            self.base=None
            if not self.signals.death_ranges and not self.settings.get('safe_fallback',True):self.rejected=True
            return 'Doğrulanmış kill / izinli güçlü aday yok; mevcut sıra ve aralıklar korundu. Fallback kullanılmadı.'
        self.clips=[Segment(max(self.scope_start,c.start),c.end,event_ms=c.event_ms if c.event_ms>=self.scope_start else -1,audio_event_ms=c.audio_event_ms if c.audio_event_ms>=self.scope_start else -1,crop_x=c.crop_x) for c in self.base.clips if c.end-max(self.scope_start,c.start)>=100]
        for t in accepted:
            if any(c.start<=t<c.end for c in self.clips):self.log_candidate(t)
        return f'{len(self.clips)} klip · {len(self.times)} doğrulanmış artış · {len(self.candidate_kept)} izinli aday. '+ ' '.join(self.base.report[:2])
    def log_candidate(self,t):
        self.candidate_kept.append(t)
    def task_bounds(self):
        if not self.base or self.rejected:return 'Mevcut kurguya dokunulmadı.'
        n=0
        for c in self.clips:
            old=(c.start,c.end);c.start=max(0,c.start);c.end=min(self.total,c.end);n+=old!=(c.start,c.end)
        self.clips=[c for c in self.clips if c.duration>=100]
        return f'{n} sınır düzeltildi; {len(self.clips)} geçerli klip.'
    def task_merge(self):
        if not self.base or self.rejected:return 'Manuel klip sırası korundu.'
        n=len(self.clips);out=[]
        for c in self.clips:
            if out and c.start<=out[-1].end and c.start not in self.settings.get('source_boundaries',[]):
                out[-1].end=max(out[-1].end,c.end)
            else:out.append(c)
        self.clips=out;return f'{n-len(out)} çakışma giderildi; aradaki bilinmeyen görüntü eklenmedi.'
    def task_protect(self):
        missing=[t for t in self.times if not any(c.start<=t<c.end for c in self.clips)]
        if missing and self.base and not self.vertical:
            for t in missing:
                self.clips.append(Segment(max(0,t-round(self.settings.get('before',1.5)*1000)),min(self.total,t+round(self.settings.get('after',2)*1000)),event_ms=t))
            # preserve every confirmed event; union only actual overlapping windows.
            self.clips=[Segment(max(self.scope_start,a),b) for a,b in _merge([(c.start,c.end) for c in self.clips]) if b-max(self.scope_start,a)>=100]
            from core.highlight_guard import split_at_boundaries
            self.clips=split_at_boundaries(self.clips,self.settings.get('source_boundaries',[]),self.total)
        covered=sum(any(c.start<=t<c.end for c in self.clips) for t in self.times)
        return f'{covered}/{len(self.times)} doğrulanmış olay korunuyor; {len(self.times)-covered} dışarıda.'
    def task_death(self):
        if not self.signals.death_ranges:
            if self.signals.death_scan_status=='failed':return 'Ölüm şablonu taraması başarısız; tahminle kesilmedi, ölüm sahneleri kalabilir.'
            return 'Ölüm şablonu kalibre edilmedi, ölüm sahneleri kalabilir.' if not self.settings.get('death_calibrated',False) and self.signals.death_scan_status!='complete' else 'Ölüm şablonu eşleşmesi bulunmadı; ölüm olmadığı kesin değil.'
        from core.death_filter import trim_deaths
        old=[(c.start,c.end) for c in self.clips]
        self.clips,removed,conflicts=trim_deaths(self.clips,self.signals.death_ranges,self.times)
        actual=subtract(old,[(c.start,c.end) for c in self.clips])
        self.death_removed_count=sum(any(max(a,x)<min(b,y) for x,y in actual) for a,b in merge(self.signals.death_ranges))
        # Report unique source time, not duplicated clips on the timeline.
        matched_removed=merge([(max(a,x),min(b,y)) for a,b in merge(self.signals.death_ranges)
                               for x,y in actual if max(a,x)<min(b,y)])
        self.death_removed_ms=sum(b-a for a,b in matched_removed)
        return f'{len(self.signals.death_ranges)} eşleşme · {self.death_removed_count} aralıktan {self.death_removed_ms/1000:.2f} sn çıkarıldı · {conflicts} kill/güvenlik çakışması. Tamamen boş kurgu oluşursa kaynak korunur.'
    def task_precision(self):
        if not self.base or self.rejected:return 'Mevcut kurgu korunuyor.'
        from core.precision_edit import refine_boundaries
        proposed,_=refine_boundaries(self.clips,self.signals,self.times,round(self.settings.get('before',2.5)*1000),round(self.settings.get('after',3.5)*1000))
        n=0
        for c,p in zip(self.clips,proposed):
            for a,b,field,value in ((c.start,p.start,'start',p.start),(p.end,c.end,'end',p.end)):
                if can_trim(self.signals,a,b,self.settings,self.protected_ranges) and (c.end-value if field=='start' else value-c.start)>=100:
                    setattr(c,field,value);n+=1
        return f'{n} sessiz/hareketsiz sınır iyileştirildi; ateş ve tepki pencereleri korundu.'
    def task_rhythm(self):
        if not self.base or self.settings.get('style')!='Ritimli' or not self.signals.beats or not (self.original_options.music_path or (self.music_path and 'music' not in self.disabled)):return 'Ritimli stil ve gerçek müzik vuruşu gerekli.'
        original=self.clips;candidate,_=fit_cuts(original,self.signals.beats,self.events,max_trim=120);count=0
        for i,c in enumerate(candidate[:-1]):
            if self._disconnected(i) and c.end-original[i].start>=100 and can_trim(self.signals,c.end,original[i].end,self.settings,self.protected_ranges):
                original[i].end=c.end;count+=1
        return f'{count} kanıtlı sessiz/hareketsiz sınır ritme yaklaştırıldı; koruma aralığı değişmedi.' 
    def task_removed(self):
        r=complement(self.clips,self.total);return f'{len(r)} aralık / {sum(b-a for a,b in r)/1000:.1f} sn montaj dışında; kaynak dosya silinmez.'
    def task_natural(self):
        # Only auto-selected clips reset; when cut disabled preserve manual effects.
        n=self._each(lambda c:self._set(c,'color_effect','none')) if self.base and not self.rejected else 0
        return f'{n} otomatik renk katmanı sıfırlandı; doğal taban.'
    def _color(self,pred,key):
        return self._each(lambda c: self._set(c,'color_effect',key) if c.color_effect=='none' and pred(c) else False)
    def task_shadow(self):
        if not self.signals.light:return 'Işık verisi yok.'
        ref=median(self.signals.light);threshold=min(.28,max(.18,ref*.68))
        n=self._color(lambda c:self._mean(c,'light',.5)<threshold,'soft_lift');return f'{n} karanlık klip hafif açıldı (eşik {threshold:.2f}).'
    def task_highlight(self):
        if not self.signals.light:return 'Işık verisi yok.'
        ref=median(self.signals.light);threshold=max(.76,min(.88,ref*1.35))
        n=self._color(lambda c:self._mean(c,'light',.5)>threshold,'soft_highlight');return f'{n} aşırı parlak klip dengelendi.'
    def task_saturation(self):
        if not self.signals.color:return 'Renk verisi yok.'
        n=self._color(lambda c:self._mean(c,'color',.35)<.16 and .25<self._mean(c,'light',.5)<.76,'soft_vivid');return f'{n} soluk klip ölçülü canlandırıldı.'
    def task_style(self):
        style=self.settings.get('style');n=0
        if not aggressive(self.settings):return 'Doğal renk; stil zorlama kapalı.'
        if style=='Sinematik':n=self._color(lambda c:.28<self._mean(c,'light',.5)<.7 and self._mean(c,'motion',.1)<.045,'soft_cinema')
        elif style=='Hızlı Kill' and not self.settings.get('flow',True):n=self._color(lambda c:.30<self._mean(c,'light',.5)<.72 and .025<self._mean(c,'motion',0)<.13,'soft_game')
        return f'{n} klip stil tonuyla düzenlendi; diğerleri doğal.'
    def task_consistency(self):
        n=0
        for a,b in zip(self.clips,self.clips[1:]):
            if a.end==b.start and a.color_effect!=b.color_effect and abs(self._mean(a,'light',.5)-self._mean(b,'light',.5))<.08 and abs(self._mean(a,'color',.3)-self._mean(b,'color',.3))<.08:
                b.color_effect=a.color_effect;n+=1
        return f'{n} kesintisiz sahnede renk sıçraması azaltıldı.'
    def task_exposure_guard(self):
        n=0
        for c in self.clips:
            samples=self.signals.light[c.start//250:(c.end+249)//250]
            if len(samples)>=5 and max(samples)-min(samples)>.42 and c.color_effect in ('soft_lift','soft_highlight'):
                c.color_effect='none';n+=1
        return f'{n} değişken ışıklı klipte tek tip parlaklık düzeltmesi kaldırıldı.'
    def task_speed(self):
        n=self._each(lambda c:self._set(c,'speed',1.)) if self.settings.get('flow',True) else 0
        return f'{n} hız düzeltildi; doğal oyun hızı öncelikli.'
    def task_motion(self):
        n=self._each(lambda c:self._set(c,'motion','none') if self.settings.get('flow',True) or self._mean(c,'motion',0)>.07 else False)
        return f'{n} gereksiz kamera hareketi kaldırıldı.'
    def task_badge(self):
        last=-100000;n=0
        for c in self.clips:
            ts=self._events(c);t=ts[0] if ts else -1;c.event_ms=t
            c.kill_badge=bool(self.settings.get('badges',False)) and t>=0 and t-last>=4000
            if c.kill_badge:last=t;n+=1
        self.options.badges=bool(self.settings.get('badges',False));return f'{n} doğrulanmış olay rozeti; kullanıcı tercihi.'
    def task_accent(self):
        if not aggressive(self.settings):return 'Akıcı/Güvenli mod; flash, punch ve hız rampası zorlanmadı.'
        if not self.base or self.rejected:return 'Manuel kurgu bölünmedi.'
        last=-100000;n=0;out=[]
        for c in self.clips:
            ts=self._events(c);m=self._mean(c,'motion',.05);l=self._mean(c,'light',.5);energy=self.signals.peak('audio',c.start,c.end)
            t=next((t for t in ts if t-last>=(6500 if self.settings.get('intensity')=='Agresif' else 10000) and c.start+450<=t<=c.end-700),None)
            if t is None or not (m<.055 and .28<l<.7 and energy>.22 and c.effect=='none') or len(out)+len(self.clips)>=995:
                out.append(c);continue
            style=self.settings.get('style');lo=t+400;hi=min(c.end-250,t+950)
            if hi-lo<350 or protected(lo,hi,self.times):out.append(c);continue
            left=deepcopy(c);left.end=lo;right=deepcopy(c);right.start=hi
            middle=deepcopy(c);middle.start=lo;middle.end=hi;middle.motion='none';middle.audio_fade=False
            if style=='Sinematik' and self.settings.get('ramp',True):middle.speed=.9
            elif style=='Hızlı Kill':middle.effect='flash' if energy>.38 and l<.48 else 'punch'
            elif style=='Ritimli':middle.effect='punch'
            else:out.append(c);continue
            # Recompute event badges per piece, not per frame. Keep original color layer.
            for part in (left,middle,right):
                events=self._events(part);part.event_ms=events[0] if events else -1;part.kill_badge=bool(events) and c.kill_badge and part.start<=c.event_ms<part.end
                part.transition='cut'
            out.extend([left,middle,right]);last=t;n+=1
        self.clips=out
        return f'{n} kısa olay vurgusu; yoğun aksiyona ek efekt yok.'
    def task_spacing(self):
        last=-100000;n=0
        for c in self.clips:
            if c.effect not in ('flash','punch','shake','glitch'):continue
            if c.start-last<8000 or self.settings.get('flow',True):c.effect='none';n+=1
            else:last=c.start
        return f'{n} gereksiz vurgu kaldırıldı.'
    def task_detail_guard(self):
        n=0
        for c in self.clips:
            if c.duration<350 and c.effect in ('flash','punch','glitch','shake'):
                c.effect='none';n+=1
        return f'{n} çok kısa vurgu kaldırıldı; ayrıntı korunuyor.'
    def task_continuity(self):
        n=0
        for i,c in enumerate(self.clips[:-1]):
            if not self._disconnected(i) and c.transition!='cut':c.transition='cut';n+=1
        return f'{n} bitişik kaynak geçişi kaldırıldı.'
    def task_choose(self):
        n=0;previous='cut';last=-3500;elapsed=0
        for i,(a,b) in enumerate(zip(self.clips,self.clips[1:])):
            elapsed+=a.timeline_duration
            requested='dissolve' if self.settings.get('style')=='Sinematik' else 'smoothleft' if self.settings.get('style')=='Ritimli' else 'fade'
            key,ms=safe_transition(a,b,self.signals,self.times+self.candidate_kept,self.settings,requested)
            if key==previous or elapsed-last<3500:key='cut'
            a.transition=key
            if key!='cut':a.transition_ms=ms;last=elapsed;n+=1
            previous=key
        return f'{n} kanıtlı sakin bağlantı; diğerleri düz kesim.'
    def task_guard(self):
        n=0
        for a,b in zip(self.clips,self.clips[1:]):
            if a.transition=='cut':continue
            left=a.end-max(self._events(a),default=a.start);right=min(self._events(b),default=b.end)-b.start
            limit=min(round((left-350)/a.speed),round((right-350)/b.speed))
            if limit<150:a.transition='cut';n+=1
            elif a.transition_ms>limit:a.transition_ms=limit;n+=1
        return f'{n} geçiş kill anını örtmeyecek şekilde düzeltildi.'
    def task_limit(self):
        n=0
        for a,b in zip(self.clips,self.clips[1:]):
            if a.transition=='cut':continue
            lim=min(a.timeline_duration//4,b.timeline_duration//4,320 if self.settings.get('flow',True) else 500)
            if lim<150:a.transition='cut';n+=1
            elif a.transition_ms>lim:a.transition_ms=lim;n+=1
        return f'{n} geçiş süresi güvenli aralığa alındı.'
    def task_seam(self):
        from core.precision_edit import quiet_gap_guard
        n=0
        for a,b in zip(self.clips,self.clips[1:]):
            if a.transition!='cut' and not quiet_gap_guard(self.signals,a,b):a.transition='cut';n+=1
        return f'{n} bağlantıda çevredeki aksiyon nedeniyle düz kesim seçildi.'
    def task_last(self):
        n=bool(self.clips and self._set(self.clips[-1],'transition','cut'));return f'{int(n)} sonda geçiş kaldırıldı.'
    def task_fades(self):
        n=0
        for i,c in enumerate(self.clips):
            # No silence dip on contiguous source boundaries; export uses clip-level fades.
            connected=(i>0 and self.clips[i-1].end==c.start) or (i+1<len(self.clips) and c.end==self.clips[i+1].start)
            n+=self._set(c,'audio_fade',not connected and c.duration>=650)
        return f'{n} ses kenarı güncellendi; bitişik ses kesilmedi.'
    def task_attack_guard(self):
        n=0
        for c in self.clips:
            if c.audio_fade and (protected(c.start,c.start+100,self.times) or protected(c.end-100,c.end,self.times) or self.signals.peak('audio',c.start,c.start+250)>.22 or self.signals.peak('audio',max(c.start,c.end-250),c.end)>.22):
                c.audio_fade=False;n+=1
        return f'{n} güçlü ses kenarı fade ile zayıflatılmadı.'
    def task_music(self):
        if not self.options.music_path and self.music_path:
            self.options.music_path=self.music_path;self.options.music_offset_ms=0;self.options.music_source_ms=0;self.options.music_length_ms=0;return 'Yerel kütüphaneden seçilen müzik A2 planına eklendi.'
        return 'Mevcut A2 korundu.' if self.options.music_path else 'Müzik klasörü/uygun dosya yok; oyun sesi korunuyor.'
    def task_gain(self):
        if not self.options.music_path:return 'Müzik yok.'
        old=self.options.music_volume;self.options.music_volume=min(old,.22 if self.settings.get('style')=='Ritimli' else .17);return f'A2 seviyesi %{self.options.music_volume*100:.0f}; oyun sesine alan bırakıldı.'
    def task_duck(self):
        self.options.duck_music=bool(self.options.music_path);return 'Müzik oyun sesi altında kısılır.' if self.options.duck_music else 'Müzik yok.'
    def task_sfx(self):
        self.options.sfx=bool(self.settings.get('sfx',True) and self.times);self.options.sfx_volume=min(self.options.sfx_volume,.12 if self.settings.get('flow',True) else .18)
        return 'Doğrulanmış olaylara sınırlı SFX.' if self.options.sfx else 'SFX kapalı veya doğrulanmış olay yok.'
    def task_sfx_mix(self):
        if not self.options.sfx:return 'SFX kapalı.'
        if duration(self.clips)>0 and len(self.times)*1000/duration(self.clips)>.35:
            self.options.sfx_volume=min(self.options.sfx_volume,.085)
        return f'SFX seviyesi %{self.options.sfx_volume*100:.1f}; yoğun olaylarda daha düşük.'
    def task_normalize(self):
        self.options.normalize_audio=True;self.options.loudness=-14;return 'Yayın hedefi -14 LUFS (çıktıda uygulanır).'
    def task_profile(self):
        self.options.profile='vertical' if self.vertical else '1080p60';return '9:16 · 1080×1920' if self.vertical else '16:9 · 1920×1080; kaynak FPS.'
    def task_crop(self):
        if not self.vertical:return 'Yatay görüntü korunuyor.'
        # Blur keeps HUD intact, unless user explicitly set action crop.
        if self.options.vertical_mode=='action':
            for c in self.clips:c.crop_x=max(.25,min(.75,self._mean(c,'motion_x',.5)))
            return 'Hareket ağırlıklı klip kadrajı; nesne takibi değil.'
        return 'Bulanık arka plan / kullanıcının kadraj tercihi; HUD kaybını önle.'
    def task_quality(self):
        self.options.quality=min(self.options.quality,16)
        if self.options.encoder=='auto':self.options.encoder='cpu'
        return f'CRF {self.options.quality}; kaliteli tek kayıplı kodlama.'
    def task_budget(self):
        budget=self.settings.get('short_seconds',55) if self.vertical else self.settings.get('horizontal_seconds',0);d=duration(self.clips)/1000
        return f'{d:.1f} sn / hedef {budget or "olaylara göre"}'+(' · hedef aşıldı; güvenlik, kill ve belirsiz görüntü koruması öncelikli' if budget and d>budget else '')
    def task_coverage(self):
        missed=[t for t in self.times if not any(c.start<=t<c.end for c in self.clips)]
        return f'{len(self.times)-len(missed)}/{len(self.times)} doğrulanmış olay kurguda.'+(' Dışarıda: '+', '.join(f'{t/1000:.2f} sn' for t in missed[:20]) if missed else '')
    def task_pace(self):
        d=duration(self.clips);cuts=sum(self._disconnected(i) for i in range(len(self.clips)-1))
        return f'{d/1000:.1f} sn · {cuts} ayrı kaynak bağlantısı · ortalama {d/max(1,len(self.clips))/1000:.1f} sn/klip · {sum(3000<=c.duration<=7000 for c in self.clips)}/{len(self.clips)} klip 3–7 sn · {sum(c.transition!="cut" for c in self.clips)} geçiş. Uzun bağlam / belirsiz görüntü güvenlik için korunabilir.'
    def task_validate(self):
        self.validate_final();return f'{len(self.clips)} klip ve çıkış seçenekleri doğrulandı.'
    def validate_final(self):
        if self.rejected:
            self.removed=complement(self.clips,self.total);return
        if self.base and not self.vertical and set(self.times)-self.covered_times():
            raise ValueError('Doğrulanmış kill kapsamı eksik; montaj uygulanmadı.')
        if not self.clips or len(self.clips)>1000:raise ValueError('Geçerli montaj klibi yok veya klip sınırı aşıldı.')
        for c in self.clips:c.validate(self.total)
        # Unskippable structural safeguards. Disabled styling cannot invalidate export.
        for i,c in enumerate(self.clips):
            if self.scope_start and c.end<=self.scope_start:continue
            if i==len(self.clips)-1:c.transition='cut';continue
            if c.transition!='cut':
                lim=min(c.timeline_duration,self.clips[i+1].timeline_duration)//3
                if lim<150:c.transition='cut'
                else:c.transition_ms=min(c.transition_ms,lim)
        if not self.settings.get('badges',False) and not self.rejected:
            self.options.badges=False
            for c in self.clips:
                if not self.scope_start or c.end>self.scope_start:c.kill_badge=False
        if not self.rejected:
            enforce(self.clips,self.signals,self.times+self.candidate_kept,self.settings,preserve_manual=('select' in self.disabled or (not self.base and not self.death_removed_ms)),scope_start=self.scope_start)
        self.options.validate();self.removed=complement(self.clips,self.total)
    def report(self):
        included=self.covered_times()
        for t in set(self.times)-included:
            self.exclusions.setdefault(t,'Hedef süre / kullanıcı kurgu seçimi; incelemeden geri eklenebilir.')
        summary=[f'Doğrulanmış kill: {len(included)}/{len(self.times)} montajda.',
                 f'Ölüm: {self.death_removed_count} eşleşen aralıktan {self.death_removed_ms/1000:.2f} sn çıkarıldı.',
                 f'Fallback aday seçimi: {"kullanıldı" if self.fallback else "kullanılmadı"}.',
                 f'İzinli aksiyon adayı: {sum(any(c.start<=t<c.end for c in self.clips) for t in self.candidate_kept)} montajda; doğrulanmış kill değil.']
        if self.signals.death_scan_status=='failed':
            summary.append('Ölüm şablonu taraması başarısız, ölüm sahneleri kalabilir.')
        elif not self.settings.get('death_calibrated',False) and not self.signals.death_ranges and self.signals.death_scan_status!='complete':
            summary.append('Ölüm şablonu kalibre edilmedi, ölüm sahneleri kalabilir.')
        summary.append(f'Ölüm şablonu toplam eşleşme: {len(merge(self.signals.death_ranges))}. Eşleşmeyen ölüm görüntüsü kalmış olabilir.')
        from core.live_work import action_evidence
        summary+=action_evidence(self.events,self.signals,dict(self.settings,scope_start=self.scope_start),self.total,self.clips)
        return summary+[f'AKSİYON ADAYI | {t} | Açık izin; eş zamanlı güçlü ses ve hareket (varsa ses şablonu doğrulaması); kill değil.' for t in self.candidate_kept if any(c.start<=t<c.end for c in self.clips)]+[f'{r["label"]} · {r["status"]}: {r["detail"]}' for r in self.log]+[f'OLAY DIŞARIDA | {t} | {reason}' for t,reason in sorted(self.exclusions.items())]+[f'ARALIK DIŞARIDA | {a} | {b} | {why}' for a,b,why in self.range_decisions]
