"""One lossy video encode. Large montages use bounded, lossless FFV1 groups."""
from pathlib import Path
from fractions import Fraction
import math, shutil, tempfile
from engine.export_options import ExportOptions, nvenc_available
from core.edit_model import Segment
from core.safety_tools import safe_output
from effects import EFFECTS, TRANSITIONS

VERTICAL={'vertical','tiktok','reels','proxy_vertical','proxy720_vertical'}

def export(source,clips,output,ffmpeg='ffmpeg',ffprobe='ffprobe',progress=None,cancel=None,options=None):
    from engine.export_video import (resolve_tool,probe_video,_sizes,_atempo_filters,_execute,_exclusive_publish,_intro_image,probe_audio_duration)
    from core.sound_design import cue_points,render_cues
    source=Path(source).resolve();out=safe_output(str(source),str(output));opts=(options or ExportOptions()).validate()
    ffmpeg=resolve_tool(ffmpeg);ffprobe=resolve_tool(ffprobe)
    if not ffmpeg or not ffprobe:raise RuntimeError('FFmpeg ve FFprobe gerekli.')
    meta=probe_video(source,ffprobe);clips=[Segment(**vars(c)).validate(meta['duration_ms']) for c in clips]
    if not clips:raise ValueError('Montaj boş.')
    for i,c in enumerate(clips[:-1]):
        if c.transition!='cut' and c.transition_ms>=min(c.timeline_duration,clips[i+1].timeline_duration)-80:raise ValueError('Geçiş süresi klipten uzun.')
    music=Path(opts.music_path).resolve() if opts.music_path else None
    for p in (music,Path(opts.lut_path).resolve() if opts.lut_path else None,Path(opts.subtitles_path).resolve() if opts.subtitles_path else None):
        if p and (not p.is_file() or p in (source,out)):raise ValueError('Ek dosya bulunamadı veya geçersiz: '+str(p))
    if opts.lut_path and Path(opts.lut_path).suffix.lower()!='.cube':raise ValueError('LUT .cube olmalı.')
    if opts.subtitles_path and Path(opts.subtitles_path).suffix.lower() not in ('.srt','.ass'):raise ValueError('Altyazı SRT veya ASS olmalı.')
    w,h,_=_sizes(meta,opts.profile)
    fps=Fraction(min(meta['fps'],60) if opts.profile!='source' else meta['fps']).limit_denominator(1001)
    rate=str(fps);f=float(fps);tb=f'1/({rate})'; frame=lambda ms:max(1,round(ms*f/1000));sec=lambda n:n/f
    lengths=[frame(c.timeline_duration) for c in clips]
    fades=[min(frame(c.transition_ms),lengths[i]-1,lengths[i+1]-1) if c.transition!='cut' and i<len(clips)-1 else 0 for i,c in enumerate(clips)]
    if any(v<0 for v in fades):raise ValueError('Geçiş için yeterli kare yok.')
    total=sum(lengths)-sum(fades);encoder='cpu' if opts.encoder=='cpu' else 'nvenc' if nvenc_available(ffmpeg) else 'cpu'
    if opts.encoder=='nvenc' and encoder!='nvenc':raise RuntimeError('NVENC bulunamadı.')
    hdr=meta['color_transfer'] in ('smpte2084','arib-std-b67')
    def check():
        if cancel and cancel():raise InterruptedError('Dışa aktarma iptal edildi.')
    def notify(p,msg):
        if progress:progress(p,msg)
    def codec(enc):
        if enc=='lossless':return ['-c:v','ffv1','-level','3','-threads','2','-c:a','pcm_s16le']
        v=['-c:v','h264_nvenc','-preset','p5','-rc','vbr','-cq',str(opts.quality),'-b:v','0'] if enc=='nvenc' else ['-c:v','libx264','-preset',opts.preset if opts.profile not in ('proxy','proxy_vertical','proxy720','proxy720_vertical') else 'ultrafast','-crf',str(opts.quality),'-threads','4']
        return v+['-pix_fmt','yuv420p','-c:a','aac','-b:a','256k','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart']
    def standard(n):return f'fps={rate},settb=expr={tb},setpts=N,format=yuv420p,setsar=1,tpad=stop_mode=clone:stop_duration=1,trim=end_frame={n},setpts=N,fps={rate}'
    def audio_standard(n):return f'aresample=48000,aformat=channel_layouts=stereo,apad,atrim=duration={sec(n):.9f},asetpts=PTS-STARTPTS'
    def concat(g,items):
        v,a,n,_,_=items[0]
        for j,(rv,ra,rn,tr,fade) in enumerate(items[1:],1):
            # Transition belongs to preceding item.
            _,_,_,tr,fade=items[j-1];vv=f'joinv{j}';aa=f'joina{j}'
            if fade:
                g.append(f'[{v}][{rv}]xfade=transition={TRANSITIONS[tr][1]}:duration={sec(fade):.9f}:offset={sec(n-fade):.9f},format=yuv420p,settb=expr={tb},setpts=N,fps={rate}[{vv}]')
                g.append(f'[{a}][{ra}]acrossfade=d={sec(fade):.9f}:c1=tri:c2=tri[{aa}]')
            else:
                g.append(f'[{v}][{rv}]concat=n=2:v=1:a=0,fps={rate},settb=expr={tb},setpts=N,fps={rate}[{vv}]')
                g.append(f'[{a}][{ra}]concat=n=2:v=0:a=1[{aa}]')
            v,a,n=vv,aa,n+rn-fade
        return v,a,n
    with tempfile.TemporaryDirectory(prefix='.sb_export_',dir=out.parent) as temp:
        root=Path(temp);check()
        if opts.lut_path:shutil.copyfile(opts.lut_path,root/'grade.cube')
        if opts.subtitles_path:shutil.copyfile(opts.subtitles_path,root/('captions'+Path(opts.subtitles_path).suffix.lower()))
        def prepare(indices):
            args=[];g=[];items=[]
            for j,i in enumerate(indices):
                c=clips[i];n=lengths[i];idx=j
                args+=['-ss',f'{c.start/1000:.6f}','-t',f'{c.duration/1000:.6f}','-threads','2','-i',str(source)]
                vf=['setpts=PTS-STARTPTS']
                if hdr:vf+=['zscale=t=linear:npl=100','format=gbrpf32le','zscale=p=bt709','tonemap=tonemap=hable:desat=2','zscale=t=bt709:m=bt709:r=tv','format=yuv420p']
                if c.color_effect!='none' and c.color_effect!=c.effect and EFFECTS[c.color_effect][1]:vf.append(EFFECTS[c.color_effect][1])
                if EFFECTS[c.effect][1]:vf.append(EFFECTS[c.effect][1])
                if opts.lut_path:vf.append('lut3d=file=grade.cube')
                vf.append(f'setpts=PTS/{c.speed:.6f}')
                g.append(f'[{idx}:v]'+','.join(vf)+f'[raw{j}]')
                if opts.profile in VERTICAL and opts.vertical_mode=='blur':
                    g.append(f'[raw{j}]split[bg{j}][fg{j}];[bg{j}]scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={w}:{h},gblur=sigma=30[blur{j}];[fg{j}]scale={w}:{h}:force_original_aspect_ratio=decrease:flags=lanczos[fit{j}];[blur{j}][fit{j}]overlay=(W-w)/2:(H-h)/2[size{j}]')
                elif opts.profile in VERTICAL:
                    x=c.crop_x if opts.vertical_mode=='action' else .5
                    g.append(f"[raw{j}]scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={w}:{h}:x='max(0,min(iw-ow,iw*{x:.4f}-ow/2))':y=(ih-oh)/2[size{j}]")
                else:g.append(f'[raw{j}]scale={w}:{h}:force_original_aspect_ratio=decrease:flags=lanczos,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2[size{j}]')
                post=[f'minterpolate=fps={rate}:mi_mode=mci' if opts.motion_interp and c.speed<.95 and c.duration>=500 else f'fps={rate}']
                # Oversample before zoom to reduce integer-coordinate jitter; centered crop.
                if c.motion!='none' or c.effect=='punch':
                    if c.effect=='punch':z=f'1+0.15*max(0,1-on/{max(1,round(f*.38))})'
                    else:z=f'1+0.12*min(on/{max(1,n-1)},1)' if c.motion=='zoom_in' else f'1.12-0.12*min(on/{max(1,n-1)},1)'
                    post.extend([f'scale={w*2}:{h*2}:flags=bicubic',f"zoompan=z='{z}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s={w}x{h}:fps={rate}"])
                if c.effect=='shake':post.extend([f'scale={w+32}:{h+32}',f'crop={w}:{h}:16+12*sin(t*55):16+12*cos(t*49)'])
                post.append(standard(n));g.append(f'[size{j}]'+','.join(post)+f'[v{j}]')
                if meta['has_audio']:
                    af=['asetpts=PTS-STARTPTS',_atempo_filters(c.speed)]
                    for a,b in c.muted_ranges:
                        a,b=max(a,c.start),min(b,c.end)
                        if b>a:af.append(f"volume=0:enable='between(t,{(a-c.start)/c.speed/1000:.6f},{(b-c.start)/c.speed/1000:.6f})'")
                    if c.audio_fade:
                        d=min(.12,sec(n)/2);af+= [f'afade=t=in:d={d:.6f}',f'afade=t=out:st={sec(n)-d:.6f}:d={d:.6f}']
                    g.append(f'[{idx}:a]'+','.join(af+[audio_standard(n)])+f'[a{j}]')
                else:g.append(f'anullsrc=r=48000:cl=stereo,{audio_standard(n)}[a{j}]')
                items.append((f'v{j}',f'a{j}',n,c.transition,fades[i]))
            return args,g,items
        def existing(group):
            args=[];g=[];items=[]
            for j,(p,n,tr,fade) in enumerate(group):
                args+=['-threads','2','-i',str(p)];g.extend([f'[{j}:v]{standard(n)}[v{j}]',f'[{j}:a]{audio_standard(n)}[a{j}]']);items.append((f'v{j}',f'a{j}',n,tr,fade))
            return args,g,items
        def run(args,g,v,a,n,target,enc,final=False):
            check();script=root/'graph.txt';script.write_text(';\n'.join(g),encoding='utf-8')
            cmd=[ffmpeg,'-hide_banner','-loglevel','error','-y',*args,'-filter_complex_script',str(script),'-map',f'[{v}]','-map',f'[{a}]','-r',rate,'-fps_mode','cfr',*codec(enc),'-ar','48000','-ac','2','-t',f'{sec(n):.9f}',str(target)]
            code,err=_execute(cmd,cancel=cancel,timeout=7200,cwd=root,progress=(lambda p:notify(35+round(p*.64),'Son kodlama · %'+str(p))) if final else None,duration_ms=round(sec(n)*1000))
            if code and enc=='nvenc' and opts.encoder=='auto':
                target.unlink(missing_ok=True);return run(args,g,v,a,n,target,'cpu',final)
            if code:raise RuntimeError('FFmpeg: '+err[-1700:])
        limit=min(8,max(2,opts.group_size));notify(1,'Çıktı grafiği hazırlanıyor')
        if len(clips)>limit:
            groups=[]
            for k in range(0,len(clips),limit):
                ix=range(k,min(k+limit,len(clips)));args,g,items=prepare(ix);v,a,n=concat(g,items);p=root/f'g{k}.mkv';run(args,g,v,a,n,p,'lossless');last=ix[-1];groups.append((p,n,clips[last].transition,fades[last]));notify(round(30*(k+len(ix))/len(clips)),'Kayıpsız klip grubu hazır')
            level=0
            while len(groups)>limit:
                next_groups=[]
                for k in range(0,len(groups),limit):
                    group=groups[k:k+limit];args,g,items=existing(group);v,a,n=concat(g,items);p=root/f'l{level}_{k}.mkv';run(args,g,v,a,n,p,'lossless');next_groups.append((p,n,group[-1][2],group[-1][3]));[x[0].unlink() for x in group]
                groups=next_groups;level+=1
            args,g,items=existing(groups)
        else:args,g,items=prepare(range(len(clips)))
        v,a,n=concat(g,items);input_count=len(items)
        def add_input(path,loop=False):
            nonlocal input_count
            idx=input_count;input_count+=1
            if loop:args.extend(['-loop','1','-framerate',rate])
            args.extend(['-i',str(path)]);return idx
        if opts.cleanup_audio:
            g.append(f'[{a}]afftdn=nf=-30,acompressor=threshold=0.125:ratio=2.5:attack=15:release=180[clean]');a='clean'
        if music:
            idx=add_input(music);dur=f':duration={opts.music_length_ms/1000:.6f}' if opts.music_length_ms else ''
            g.append(f'[{idx}:a]atrim=start={opts.music_source_ms/1000:.6f}{dur},asetpts=PTS-STARTPTS,aresample=48000,aformat=channel_layouts=stereo,volume={opts.music_volume},adelay={opts.music_offset_ms}:all=1,apad[bgmusic]')
            if opts.duck_music:
                hits=[t/1000 for t,k in cue_points(clips) if k in ('kill','impact')]
                if hits:
                    expr='+'.join(f'max(0,1-abs(t-{t:.6f})/0.45)' for t in hits);g.append(f"[bgmusic]volume='1-0.55*min(1,{expr})':eval=frame[eventduck]")
                    g.append('[eventduck]anull[duckinput]')
                else:g.append('[bgmusic]anull[duckinput]')
            if opts.duck_music:
                g.extend([f'[{a}]asplit[game][side]','[duckinput][side]sidechaincompress=threshold=0.025:ratio=8:attack=20:release=250[duck]','[game][duck]amix=inputs=2:duration=first:normalize=0[mix]'])
            else:g.append(f'[{a}][bgmusic]amix=inputs=2:duration=first:normalize=0[mix]')
            a='mix'
        if opts.sfx:
            cues=cue_points(clips)
            if cues:
                idx=add_input(render_cues(root/'sfx.wav',cues,round(sec(n)*1000)));g.append(f'[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,volume={opts.sfx_volume}[fxaudio];[{a}][fxaudio]amix=inputs=2:duration=first:normalize=0[fxmix]');a='fxmix'
        if opts.badges:
            from PIL import Image,ImageDraw,ImageFont
            times=[];elapsed=0
            for i,c in enumerate(clips):
                if c.kill_badge and c.start<=c.event_ms<c.end:times.append(sec(elapsed)+(c.event_ms-c.start)/c.speed/1000)
                elapsed+=lengths[i]-fades[i]
            if times:
                im=Image.new('RGBA',(w,h));d=ImageDraw.Draw(im);font=None
                for path in (r'C:\Windows\Fonts\segoeuib.ttf','/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'):
                    try:font=ImageFont.truetype(path,max(16,min(64,w//18)));break
                    except OSError:pass
                font=font or ImageFont.load_default();x=int(w*.075);y=int(h*.17);text='KILL';box=d.textbbox((x,y),text,font=font);d.rounded_rectangle((x-8,y-8,box[2]+12,box[3]+12),radius=8,fill=(10,21,31,215),outline=(49,221,183,255),width=2);d.text((x,y),text,font=font,fill='white');p=root/'badge.png';im.save(p);idx=add_input(p)
                enable='+'.join(f'between(t,{t:.6f},{min(sec(n),t+.65):.6f})' for t in times)
                g.append(f"[{v}][{idx}:v]overlay=0:0:enable='{enable}'[badgev]");v='badgev'
        if opts.overlay_text.strip():
            from PIL import Image,ImageDraw,ImageFont
            im=Image.new('RGBA',(w,h));draw=ImageDraw.Draw(im);font=None
            for path in (r'C:\Windows\Fonts\segoeuib.ttf','/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'):
                try:font=ImageFont.truetype(path,max(16,min(54,w//18)));break
                except OSError:pass
            font=font or ImageFont.load_default();text=opts.overlay_text.strip()
            while len(text)>1 and draw.textbbox((0,0),text,font=font)[2]>w*.85:text=text[:-1]
            draw.text((w*.075,h*.78),text,font=font,fill='white',stroke_width=2,stroke_fill='black');p=root/'overlay.png';im.save(p);idx=add_input(p);g.append(f'[{v}][{idx}:v]overlay=0:0[overlayv]');v='overlayv'
        if opts.subtitles_path:
            suffix=Path(opts.subtitles_path).suffix.lower();g.append(f"[{v}]subtitles=filename=captions{suffix}:force_style='FontSize=20,Outline=2,MarginV=35'[subv]");v='subv'
        if opts.normalize_audio:g.append(f'[{a}]loudnorm=I={opts.loudness}:TP=-1.5:LRA=11,aresample=48000[norma]');a='norma'
        g.append(f'[{a}]alimiter=limit=0.95:level=0,{audio_standard(n)}[maina]');a='maina'
        for tag,title in [('intro',opts.intro_title),('outro',opts.outro_title)]:
            if not title.strip():continue
            p=root/(tag+'.png');_intro_image(p,title,w,h);idx=add_input(p,True);k=frame(2000)
            g.append(f"[{idx}:v]zoompan=z='1+0.08*on/{max(1,k-1)}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s={w}x{h}:fps={rate},fade=t=in:d=0.35,fade=t=out:st=1.6:d=0.4,{standard(k)}[{tag}v]")
            g.append(f'anullsrc=r=48000:cl=stereo,{audio_standard(k)}[{tag}a]')
            order=f'[{tag}v][{tag}a][{v}][{a}]' if tag=='intro' else f'[{v}][{a}][{tag}v][{tag}a]'
            g.append(f'{order}concat=n=2:v=1:a=1[{tag}outv][{tag}outa]');v,a,n=tag+'outv',tag+'outa',n+k
        g.append(f'[{v}]{standard(n)},setparams=range=limited:color_primaries=bt709:color_trc=bt709:colorspace=bt709[finalv]');g.append(f'[{a}]{audio_standard(n)}[finala]')
        target=root/'final.mp4';run(args,g,'finalv','finala',n,target,encoder,True);check()
        if not target.is_file() or probe_video(target,ffprobe)['duration_ms']<=0:raise RuntimeError('Çıktı doğrulanamadı.')
        _exclusive_publish(target,out)
    notify(100,'MP4 başarıyla oluşturuldu');return out
