"""Local thumbnail + draft metadata, without upload or unverifiable game claims."""
from pathlib import Path
import subprocess, tempfile, re

def draft_metadata(stem,game,vertical,events=0):
    game=game if game and game!='Genel' else 'Oyun';kind='Shorts' if vertical else 'Öne Çıkan Anlar'
    title=f'{game} | {kind}'
    desc=f'{game} oyun kaydından hazırlanan montaj.\nKaynak: {stem}\n'
    if events:desc+=f'OCR ile tespit edilen sayaç artışı: {events} (yayından önce kontrol edin).\n'
    desc+='\nMüzik ve diğer materyallerin kullanım haklarını kontrol edin.\n'
    tags=[game,'oyun','gaming','montaj','highlights']+(['shorts'] if vertical else [])
    return 'BAŞLIK (taslak)\n'+title+'\n\nAÇIKLAMA (taslak)\n'+desc+'\nETİKETLER\n'+', '.join(tags)+'\n'

def create_pack(source,folder,at_ms,game='Genel',vertical=False,events=0):
    from engine.export_video import resolve_tool
    from PIL import Image,ImageDraw,ImageFont,ImageOps
    source=Path(source);folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    ff=resolve_tool('ffmpeg')
    if not ff:raise RuntimeError('FFmpeg gerekli.')
    base=folder/(source.stem+('_shorts' if vertical else '_youtube'))
    thumb=base.with_suffix('.jpg');meta=base.with_suffix('.txt')
    if thumb.exists() or meta.exists():raise FileExistsError('Aynı adlı yayın paketi zaten var.')
    with tempfile.TemporaryDirectory() as tmp:
        frame=Path(tmp)/'frame.png';r=subprocess.run([ff,'-v','error','-ss',str(max(0,at_ms)/1000),'-i',str(source),'-frames:v','1','-y',str(frame)],capture_output=True,timeout=30,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if r.returncode or not frame.is_file():raise RuntimeError('Thumbnail karesi alınamadı.')
        im=ImageOps.fit(Image.open(frame).convert('RGB'),(1280,720));d=ImageDraw.Draw(im);font=None
        for path in (r'C:\Windows\Fonts\segoeuib.ttf','/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'):
            try:font=ImageFont.truetype(path,68);break
            except OSError:pass
        font=font or ImageFont.load_default();d.rectangle((0,555,1280,720),fill='#101927');d.rectangle((0,555,14,720),fill='#32d6bd');d.text((50,595),'ÖNE ÇIKAN ANLAR',font=font,fill='white',stroke_width=1)
        im.save(Path(tmp)/'thumb.jpg',quality=93)
        with open(thumb,'xb') as f:f.write((Path(tmp)/'thumb.jpg').read_bytes())
        try:
            with open(meta,'x',encoding='utf-8') as f:f.write(draft_metadata(source.stem,game,vertical,events))
        except Exception:thumb.unlink(missing_ok=True);raise
    return thumb,meta
