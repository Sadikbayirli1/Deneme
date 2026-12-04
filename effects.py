"""FFmpeg filter presets. All inserted filters operate on video only."""
EFFECTS={
    'none':('Doğal / Efektsiz',''),
    'vivid':('Canlı · PUBG','eq=saturation=1.23:contrast=1.08:brightness=0.015'),
    'cinema':('Sinematik','eq=saturation=0.84:contrast=1.15:gamma=0.95'),
    'warm':('Sıcak Ton','colorbalance=rs=0.07:gs=0.012:bs=-0.06'),
    'cool':('Soğuk Ton','colorbalance=rs=-0.04:gs=0.01:bs=0.09'),
    'bw':('Siyah Beyaz','hue=s=0'),
    'contrast':('Yüksek Kontrast','eq=contrast=1.25'),
    'bright':('Aydınlık','eq=brightness=0.055:gamma=1.06'),
    'game':('Keskin Oyun','eq=contrast=1.08:saturation=1.12,unsharp=5:5:0.7:3:3:0.0'),
    'sharpen':('Netleştir','unsharp=5:5:0.8'),
}
TRANSITIONS={
    'cut':('Düz Kesme',''),
    'fade':('Yumuşak Geçiş','fade'),
    'wipeleft':('Sola Silme','wipeleft'),
    'wiperight':('Sağa Silme','wiperight'),
    'slideleft':('Sola Kaydırma','slideleft'),
    'slideright':('Sağa Kaydırma','slideright'),
    'dissolve':('Yumuşak Çözünme','dissolve'),
    'circleopen':('Dairesel Açılma','circleopen'),
    'pixelize':('Pikselli Geçiş','pixelize'),
}

EFFECTS.update({
 'flash':('Işık patlaması',"eq=brightness=0.35:enable='lt(t,0.25)'"),
 'glitch':('RGB kayması','rgbashift=rh=5:bh=-5'),
 'vignette':('Vinyet','vignette=PI/4'),
 'shake':('Titreme',''), 'punch':('Vuruş zoom',''),
})
TRANSITIONS.update({k:(n,k) for k,n in [
 ('fadeblack','Siyaha geçiş'),('fadewhite','Beyaza geçiş'),('radial','Radyal'),('hblur','Yatay bulanıklık'),('wipeup','Yukarı silme'),('wipedown','Aşağı silme'),('slideup','Yukarı kaydırma'),('slidedown','Aşağı kaydırma'),('circleclose','Dairesel kapanma'),('smoothleft','Yumuşak kaydırma'),('zoomin','Zoom geçişi')]})

# Restrained automatic grading, not stacked heavy filters.
EFFECTS.update({
 'soft_lift':('Hafif gölge açma','eq=brightness=0.025:gamma=1.07'),
 'soft_highlight':('Parlaklık dengesi','eq=brightness=-0.025:gamma=0.96'),
 'soft_vivid':('Hafif canlılık','eq=saturation=1.10:contrast=1.025'),
 'soft_cinema':('Hafif sinematik','eq=saturation=0.96:contrast=1.045'),
 'soft_game':('Doğal oyun rengi','eq=saturation=1.045:contrast=1.025'),
 # Kill effects (shake and flash already defined above)
 'zoom':('Hafif zoom','scale=iw*1.08:ih*1.08,crop=iw:ih'),
 'speed_ramp':('Hız rampa','setpts=PTS-STARTPTS'),
})

# Kill effect presets for beat-sync editing
KILL_EFFECT_PRESETS = {
    'none': ('Doğal', []),
    'subtle': ('Hafif Vurgu', ['zoom']),
    'energetic': ('Enerjik', ['zoom', 'flash']),
    'intense': ('Şiddetli', ['zoom', 'shake', 'flash']),
}

# Automated corrections are deliberately separate from manually available presets.
HEAVY_EFFECTS = frozenset(('flash','punch','shake','glitch','bw','contrast','vignette','zoom','speed_ramp'))
AUTO_COLOR_EFFECTS = frozenset(('none','soft_lift','soft_highlight','soft_vivid','soft_cinema','soft_game'))
