"""songs for the real phone only (black keys allowed: F#4 is key 3.5). Notes from notesandsargam.com and synthesizernotes.com, moved to easy keys; rhythms by ear."""
import re, piano
def P(t):
    o = []
    for x in t.replace('|', ' ').split():
        n, d = x.split(':'); m = re.fullmatch(r'([A-G])(#?)(\d?)', n); o.append((piano.NOTE.index(m[1] + (m[3] or '4')) + (.5 if m[2] else 0), float(d)))
    return [(int(k) if k == int(k) else k, d) for k, d in o]
piano.SONGS.update({
 'humhonge': ('Hum Honge Kamyab', .50, P('G:1 G:1 A:1 A:1 | G:1.5 F:.7 E:1.8 | G:1 G:1 A:1 A:1 | G:1.5 F:.7 E:1.8 | G:1 G:1 A:1 B:1 | C5:2 D5:1 C5:1 | B:1.5 A:.7 B:.8 A:1 G:3 | '
   'A:1 B:1 C5:3 C5:1 B:1 A:1 G:1 | A:1 A:1 G:1 F:1 E:4 | G:1 G:1 C:1 F:1 | E:2 D:2 C:4'), 'hum honge kamyab, we shall overcome'),
 'ekpyar': ('Ek Pyar Ka Nagma Hai', .60, P('C:.5 D:.5 E:2 F:1 | G:.5 F:.5 F:1 E:1 | E:2 C:.5 D:.5 | E:2 E:1 | F:.5 G:.5 F:.5 F:.5 E:1 | E:2 E:.5 F:.5 | G:1 B:2 | A:.5 G:.5 F:1 G:1 | A:2 G:.5 F:.5 | '
   'D:2 G:1 | G:.5 F:1 A:.5 G:.5 F:.5 | E:2 C:.5 D:.5 | E:2 F:1 | G:.5 F:.5 F:1 E:1 | E:3'), 'ek pyar ka nagma hai'),
 'raghupati': ('Raghupati Raghav', .68, P('G:.5 G:.5 G:.5 G:.5 G:1 F:.5 E:.5 | F:1 A:1 B:.5 C5:1.5 | A:.5 A:.5 A:1 G:1 F:.5 E:.5 | F:1 A:1 G:2 | G:1 B:1 B:2 | G:.5 A:.5 C5:.5 B:.5 C5:2 | A:.5 C5:.5 C5:.5 C5:.5 D5:2 | C5:1 A:1 G:2 | '
   'G:.5 G:.5 G:.5 G:.5 G:1 F:.5 E:.5 | F:1 A:1 B:.5 C5:1.5 | A:.5 A:.5 A:1 G:1 F:.5 E:.5 | F:1 A:1 G:3'), 'raghupati raghav raja ram'),
 'lagja': ('Lag Ja Gale', .60, P('D:1 B:2 A:.6 B:2.4 | B:.6 A:.6 B:.8 B:2 | B:.6 A:.6 B:.6 A:.6 G:1.6 | G:.6 A:.6 C5:1.4 B:.8 A:2 G:.6 F#:.6 E:.6 D:1.6 | D:1 E:2 E:.7 E:.7 E:1.6 | F#:.6 A:.6 F#:.6 E:.6 D:1.6 | D:.6 D:.6 D5:1.4 D5:.6 E5:.8 C5:.7 D5:1.6 C5:.8 B:1.4 A:.6 G:3'), 'lag ja gale'),
})
_h = 'C5:2 C5 C5 C5:2 C5:1.5 D5:.5 D5 C5 B:2 C5 D5 E5 F5 E5 D5 C5 D5 B C5 '
piano.SONGS['sukhkarta'] = (*piano.SONGS['sukhkarta'][:2], piano.S('G ' + _h + 'C5 G ' + _h + 'C5:2'), piano.SONGS['sukhkarta'][3])      # even bars, so the band fits
_a = 'E E E:2 E E E:2 E G C D E:4 F F F F F E E E '      # the quick half notes are evened out for his arm
piano.SONGS['jinglereal'] = ('Jingle Bells with the real recording', .36, piano.S(_a + 'E D D E D:2 G:2 ' + _a + 'G G F D C:4'), 'real jingle bells')
_e = piano.SONGS['ekpyar'][2]; piano.SONGS['ekpyar'] = ('Ek Pyar Ka Nagma Hai', .52, _e[:-1] + [(_e[-1][0], 2.)] + _e, 'ek pyar ka nagma hai')      # twice through
_h2 = piano.SONGS['humhonge'][2]; piano.SONGS['humhonge'] = ('Hum Honge Kamyab', .46, _h2 + _h2, 'hum honge kamyab, we shall overcome')      # twice through
# Ganpati Apne Gaon Chale (Agneepath 1990), notes from pianodaddy.com moved down one semitone; rhythm by ear
_m1 = 'B:.5 C5:.5 B:.5 A:.5 G:1 E:1 G:.5 A:.5 B:.5 C5:.5 B:.5 A:.5 G:1 '; _m2 = 'C5:.5 C5:.5 C5:.5 C5:.5 B:1 C5:1 D5:.5 E5:.5 D5:1 C5:.5 B:1.5 '
_g = 'G:.5 G:.5 G:.5 A:.5 A:.5 B:.5 B:1 B:1 C5:.5 B:.5 A:2 A:.5 F#:.5 F#:.5 G:.5 G:.5 A:.5 A:.5 G:.5 A:.5 B:.5 B:.5 A:.5 G:2 '
_j = 'D5:.5 D5:.5 D5:.5 D5:.5 D5:1 D5:.5 E5:.5 D5:.5 D5:.5 D5:1 D5:2 D5:.5 E5:.5 D5:.5 C5:.5 C5:1 C5:.5 D5:.5 D5:.5 C5:.5 B:1 A:2 '
piano.SONGS['ganpati'] = ('Ganpati Apne Gaon Chale', .58, P(_m1 + _m2 + _g + _g + _j + _g + _m1 + _m2 + _m1), 'ganpati bappa morya apne gaon chale morya re')
_v = 'G C5:2 C5 C5 C5:2 C5 D5 D5 C5 B:2 C5 D5 E5 F5 E5 D5 C5 D5 B C5 C5 '
piano.SONGS['sukhdance'] = ('Sukhkarta, dhol-tasha version', .34, piano.S(_v * 5 + _v.strip() + ':2'), 'sukhkarta dance dhol')
_w = _v.strip()
piano.SONGS['nashik'] = ('Sukhkarta with Nashik dhol', .34, piano.S(_v + _w + ':9 ' + _v + _w + ':9 ' + _v + _w + ':2'), 'nashik dhol sukhkarta')
for _k, _t, _b in (('dhol1', 'Sukhkarta with real dhol 1', .30), ('dhol2', 'Sukhkarta with real dhol 2', .30), ('dhol3', 'Sukhkarta with real dhol 3', .448)):
    piano.SONGS[_k] = (_t, _b, piano.S(_v + _w + ':9 ' + _v + _w + ':2'), _t.lower())
piano.SONGS['dholfast'] = ('Sukhkarta, fastest, real dhol', .225, piano.SONGS['dhol1'][2], 'fast dhol sukhkarta')
