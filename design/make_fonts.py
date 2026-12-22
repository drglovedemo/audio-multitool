"""Cuts the static font weights in assets/fonts from the Google Fonts variable files (development tool).

    pip install fonttools            (in a throw-away venv, not the app's)
    download from github.com/google/fonts/tree/main/ofl: schibstedgrotesk, doto, redhatmono (the .ttf and OFL.txt)
    python design/make_fonts.py      (run where fontsrc/ holds those folders; writes fontout/)

Then copy fontout/*.ttf to assets/fonts and each OFL.txt as OFL-<name>.txt, and run design/doto_dots.py.
"""
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
jobs = [('fontsrc/schibstedgrotesk/SchibstedGrotesk[wght].ttf','SchibstedGrotesk',[400,500,600]),
        ('fontsrc/redhatmono/RedHatMono[wght].ttf','RedHatMono',[500]),
        ('fontsrc/doto/Doto[ROND,wght].ttf','Doto',[900])]
for src, name, weights in jobs:
    for w in weights:
        f = TTFont(src)
        loc = {'wght': w}
        if 'ROND' in [a.axisTag for a in f['fvar'].axes]: loc['ROND'] = 0
        s = instancer.instantiateVariableFont(f, loc, updateFontNames=True)
        n = s['name']
        out = f'fontout/{name}-{w}.ttf'; s.save(out)
        print(out, n.getDebugName(1), '|', n.getDebugName(2), '|', n.getDebugName(16), n.getDebugName(17), s['OS/2'].usWeightClass)
