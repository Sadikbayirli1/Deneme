"""Export settings and platform encoder detection."""
from dataclasses import dataclass
import subprocess

@dataclass
class ExportOptions:
    profile: str = 'source'
    encoder: str = 'auto'
    preset: str = 'medium'  # ultrafast, fast, medium, slow, slower
    music_path: str = ''
    music_volume: float = 0.25
    music_offset_ms: int = 0
    music_source_ms: int = 0
    music_length_ms: int = 0
    normalize_audio: bool = False
    duck_music: bool = False
    intro_title: str = ''
    overlay_text: str = ''
    outro_title: str = ''
    group_size: int = 10
    quality: int = 16
    sfx: bool = False
    badges: bool = False
    motion_interp: bool = False
    cleanup_audio: bool = False
    sfx_volume: float = 0.20
    lut_path: str = ''
    subtitles_path: str = ''
    vertical_mode: str = 'blur'
    loudness: int = -14
    two_pass: bool = False

    def validate(self):
        if self.profile not in {'source','1080p60','vertical','proxy','proxy_vertical','proxy720','proxy720_vertical','1440p','4k','tiktok','reels'}:raise ValueError('Çözünürlük profili geçersiz.')
        if self.encoder not in {'auto','cpu','nvenc'}:raise ValueError('Kodlayıcı seçimi geçersiz.')
        if type(self.music_offset_ms) is not int or not 0<=self.music_offset_ms<=1000000000:raise ValueError("Müzik başlangıcı geçersiz.")
        if any(type(v) is not int or not 0<=v<=1000000000 for v in (self.music_source_ms,self.music_length_ms)):raise ValueError('Müzik kırpma aralığı geçersiz.')
        if not 0<=self.music_volume<=1:raise ValueError('Müzik seviyesi geçersiz.')
        if not 2<=self.group_size<=50:raise ValueError('Grup boyutu geçersiz.')
        if any(len(v)>120 for v in (self.intro_title,self.overlay_text,self.outro_title)):raise ValueError('Başlık en fazla 120 karakter olmalı.')
        if type(self.quality) is not int or not 14<=self.quality<=28:raise ValueError('CRF 14–28 olmalı.')
        if not 0<=self.sfx_volume<=1:raise ValueError('SFX seviyesi geçersiz.')
        if self.vertical_mode not in ('blur','center','action'):raise ValueError('Kadraj geçersiz.')
        if self.loudness not in (-14,-16,-18):raise ValueError('LUFS hedefi geçersiz.')
        if self.preset not in ('ultrafast','fast','medium','slow','slower'):raise ValueError('Kodlama ön ayarı geçersiz.')
        return self

def nvenc_available(ffmpeg):
    try:
        result=subprocess.run([ffmpeg,'-hide_banner','-encoders'],capture_output=True,text=True,timeout=10)
        if 'h264_nvenc' not in result.stdout:return False
        # Encoder listed does not prove GPU can initialize; caller must fallback for auto.
        return True
    except (OSError,subprocess.TimeoutExpired):return False

def video_filter(profile):
    if profile=='1080p60':return ['scale=1920:1080:force_original_aspect_ratio=decrease','pad=1920:1080:(ow-iw)/2:(oh-ih)/2']
    if profile=='vertical':return ['scale=1080:1920:force_original_aspect_ratio=increase','crop=1080:1920:(iw-1080)/2:(ih-1920)/2']
    if profile=='proxy':return ['scale=640:360:force_original_aspect_ratio=decrease','pad=640:360:(ow-iw)/2:(oh-ih)/2']
    return []


def vertical_filter(width, height, mode='center', action_x=None):
    """9:16 TikTok kadraj filtresi.

    mode:
      - 'center': Merkezden kırp (varsayılan)
      - 'blur': Kenarlara bulanıklaştırılmış kenar çubuğu ekle
      - 'action': Aksiyon odaklı kırpma (action_x verildiğinde o nokta etrafında)
    """
    if mode == 'blur':
        return [
            f'scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,boxblur=luma_radius=50:luma_power=1:chroma_radius=50:chroma_power=1[bg];'
            f'[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920[fg];'
            f'[bg][fg]overlay=(W-w)/2:(H-h)/2'
        ]
    elif mode == 'action' and action_x is not None:
        cx = max(0, min(width - 1080, int(action_x) - 540))
        return [f'scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920:{cx}:0']
    else:  # center
        return [f'scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920:((iw-1080)/2):0']
