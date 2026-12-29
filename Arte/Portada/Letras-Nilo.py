"""Genera la tipografía de los menús desde los trazos de Nilo.svg. Usa FontTools."""

from pathlib import Path
from xml.etree import ElementTree

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.svgLib.path import parse_path


HERE = Path(__file__).resolve().parent
LOGO = ElementTree.parse(HERE / 'Nilo.svg')
SVG = '{http://www.w3.org/2000/svg}'
OUTLINES = dict(zip('NILO', (path.get('d') for path in LOGO.findall(f'.//{SVG}g[@id="letras"]/{SVG}path'))))

# The other capitals use the same tapered stems, staggered serifs and low crossbars.
OUTLINES.update({
    'A': 'M4 189 Q21 178 29 154 L75 8 89 4 Q102 62 138 159 Q147 183 159 187 L158 191 Q125 185 106 192 L107 187 Q117 181 112 163 L101 127 54 130 44 163 Q37 183 52 184 L52 191 Q23 186 4 192 Z M58 118 97 115 79 52 Z',
    'B': 'M8 13 Q30 18 60 9 C106 1 134 13 134 49 Q134 74 108 89 C147 97 153 126 143 155 C133 188 92 196 63 189 Q35 185 8 193 L9 187 Q26 177 26 151 L28 44 Q28 24 8 19 Z M53 24 51 83 C87 89 111 74 109 49 C106 26 91 17 53 24 Z M51 96 53 173 C85 186 115 174 117 137 C118 105 93 96 51 96 Z',
    'C': 'M137 11 Q140 54 150 67 L143 68 C130 37 113 15 88 18 C50 22 31 58 32 104 C32 153 59 181 86 178 C107 176 130 159 144 136 L151 140 C139 171 118 191 87 193 C38 196 8 157 7 109 C4 49 43 4 87 5 Q111 4 127 15 Z',
    'D': 'M7 12 Q33 17 65 8 C128 -3 160 31 162 91 C164 150 131 192 75 190 Q38 185 8 193 L7 187 Q26 175 25 153 L29 42 Q27 23 8 18 Z M56 25 51 146 Q51 163 55 174 C102 188 135 154 136 94 C137 41 107 12 56 25 Z',
    'E': 'M8 13 Q65 20 111 7 Q119 5 125 7 L132 51 127 53 Q117 24 99 24 L54 26 51 88 79 87 Q94 86 100 68 L106 69 105 121 99 121 Q94 100 76 100 L51 102 51 167 Q51 176 59 175 L98 175 Q119 173 133 143 L138 146 126 190 Q66 183 7 193 L7 188 Q25 176 26 155 L28 43 Q28 24 8 19 Z',
    'G': 'M145 14 151 67 145 68 Q123 17 91 20 C52 20 30 61 30 107 C30 151 56 180 88 180 Q109 180 123 167 L125 135 Q125 115 108 112 L108 108 Q132 111 160 103 L160 109 Q146 119 146 141 L144 173 Q114 192 87 193 C33 195 3 158 6 105 C9 49 44 5 88 6 Q117 6 135 18 Z',
    'H': 'M5 14 Q36 18 66 8 L66 14 Q50 20 50 43 L49 87 111 84 113 45 Q113 25 98 18 L98 13 Q128 14 155 5 L154 13 Q139 19 138 42 L134 157 Q134 179 153 186 L153 192 Q125 185 95 193 L95 187 Q112 177 112 153 L112 98 49 101 49 150 Q49 177 66 183 L66 190 Q36 187 7 194 L7 188 Q23 180 24 153 L26 43 Q26 22 5 19 Z',
    'J': 'M43 12 Q74 15 109 6 L108 13 Q91 22 91 45 L87 135 C86 171 70 192 42 192 Q21 191 8 181 L10 147 16 147 Q20 179 40 177 C58 175 63 156 63 128 L65 44 Q65 26 43 18 Z',
    'K': 'M8 15 Q37 16 66 6 L66 13 Q50 23 50 46 L49 95 107 34 Q118 20 101 17 L101 11 Q124 13 154 5 L154 11 Q138 17 124 33 L78 80 Q116 153 154 185 L154 192 Q125 186 96 193 L96 187 Q111 175 96 153 L62 99 49 112 49 153 Q49 178 65 184 L65 190 Q36 187 8 194 L8 188 Q25 177 25 153 L27 46 Q27 26 8 20 Z',
    'M': 'M6 16 47 8 Q61 59 89 129 Q115 66 130 12 L169 4 170 11 Q152 21 154 48 L160 155 Q161 177 179 185 L179 192 Q148 185 117 193 L117 187 Q134 178 135 154 L131 50 79 173 73 172 37 67 36 151 Q34 176 52 185 L52 191 Q28 189 4 196 L4 189 Q19 181 22 155 L25 44 Q25 24 6 21 Z',
    'P': 'M8 13 Q34 15 61 9 C105 0 141 15 141 58 C141 98 98 117 52 108 L52 154 Q52 180 74 185 L73 192 Q38 188 7 194 L7 188 Q25 179 26 153 L27 46 Q27 25 8 20 Z M54 25 52 95 C91 105 113 84 114 57 C114 31 92 15 54 25 Z',
    'Q': 'M94 4 C145 0 165 43 165 90 C165 125 155 154 132 173 Q149 198 171 205 L169 213 Q131 215 110 187 C50 211 4 170 5 104 C5 52 40 9 94 4 Z M90 18 C54 20 31 59 31 103 C31 147 54 182 82 180 Q92 180 102 175 L78 142 84 138 Q103 147 119 160 C133 141 139 117 139 92 C139 43 122 15 90 18 Z',
    'R': 'M7 13 Q35 16 61 10 C106 0 141 17 141 57 C140 89 119 100 96 104 Q121 156 157 187 L156 193 Q125 186 97 193 L96 187 Q105 179 95 159 L69 108 52 108 51 155 Q51 179 68 185 L68 192 Q37 187 7 194 L7 188 Q25 178 26 155 L28 43 Q28 23 7 19 Z M54 25 52 95 C88 103 114 87 114 58 C114 32 94 17 54 25 Z',
    'S': 'M118 14 124 64 118 65 Q102 21 78 20 C56 18 39 31 39 53 C39 82 83 83 109 103 C136 122 139 157 113 180 C85 202 54 186 36 181 L23 192 19 185 10 137 17 135 C29 161 52 180 74 178 C101 175 112 154 103 135 C94 113 50 109 29 91 C-2 65 16 17 54 8 Q82 1 109 17 Z',
    'T': 'M9 16 Q76 16 146 6 L154 55 149 56 Q137 25 121 24 L94 25 92 153 Q92 178 110 185 L110 191 Q77 186 46 195 L46 189 Q65 177 66 150 L68 27 42 27 Q20 28 10 58 L4 57 Z',
    'U': 'M5 14 Q38 19 69 8 L69 14 Q51 24 51 48 L50 120 C50 158 58 176 87 176 C115 176 124 151 125 113 L126 49 Q126 25 110 19 L109 13 Q134 15 155 6 L155 13 Q141 23 139 48 L137 119 C136 172 117 192 82 192 C43 192 25 170 25 125 L26 48 Q27 24 5 20 Z',
    'V': 'M5 14 Q36 19 68 8 L68 15 Q53 23 60 45 L93 154 127 51 Q137 22 119 19 L119 13 Q147 15 165 6 L165 13 Q150 20 142 45 L91 191 80 194 Q62 126 31 46 Q23 25 5 20 Z',
    'W': 'M4 14 Q35 17 64 8 L63 15 Q50 23 57 45 L79 145 113 42 Q118 23 104 19 L104 12 Q129 14 151 7 L151 14 Q137 24 145 50 L173 149 203 44 Q208 24 194 19 L194 14 Q217 15 235 8 L235 14 Q224 21 216 44 L170 192 160 194 122 69 79 193 69 194 31 47 Q25 23 4 20 Z',
})
OUTLINES['Ñ'] = OUTLINES['N'] + ' M57 14 Q65 -14 87 -8 Q104 3 111 -12 L117 -10 Q110 14 97 13 Q91 13 80 6 Q70 0 63 16 Z'
OUTLINES['…'] = 'M10 182 Q10 173 19 173 Q30 173 29 182 Q29 192 19 192 Q10 192 10 182 Z M47 179 Q48 169 56 170 Q67 170 66 179 Q66 189 56 189 Q47 189 47 179 Z M84 177 Q84 167 94 167 Q103 167 103 177 Q103 187 93 187 Q84 187 84 177 Z'


def build_glyph(character, outline):
    bounds = BoundsPen(None)
    parse_path(outline, bounds)
    left, top, right, bottom = bounds.bounds
    height = 741 + (ord(character) % 5 - 2) * 8
    scale = height / (bottom - top)
    if character == 'Ñ':
        # Match the N exactly, keeping the tilde above the cap line.
        base = BoundsPen(None)
        parse_path(OUTLINES['N'], base)
        scale = (741 + (ord('N') % 5 - 2) * 8) / (base.bounds[3] - base.bounds[1])
    elif character == '…':
        scale = 3.9
    width_scale = scale * .86
    x_offset = 36 - left * width_scale
    y_offset = bottom * scale + (ord(character) % 4 - 1) * 6
    pen = TTGlyphPen(None)
    parse_path(outline, TransformPen(Cu2QuPen(pen, .55, reverse_direction=True),
        (width_scale, 0, 0, -scale, x_offset, y_offset)))
    return pen.glyph(), (round((right - left) * width_scale + 90), 36)


glyphs = {'.notdef': TTGlyphPen(None).glyph(), 'space': TTGlyphPen(None).glyph()}
metrics = {'.notdef': (400, 0), 'space': (245, 0)}
character_map = {32: 'space'}
for character, outline in OUTLINES.items():
    name = f'uni{ord(character):04X}'
    glyphs[name], metrics[name] = build_glyph(character, outline)
    character_map[ord(character)] = name

font = FontBuilder(1000, isTTF=True)
font.setupGlyphOrder(glyphs)
font.setupCharacterMap(character_map)
font.setupGlyf(glyphs)
font.setupHorizontalMetrics(metrics)
font.setupHorizontalHeader(ascent=945, descent=-140)
font.setupNameTable({'familyName': 'Nilo Tallado', 'styleName': 'Regular', 'fullName': 'Nilo Tallado',
    'psName': 'NiloTallado-Regular', 'uniqueFontIdentifier': 'NiloTallado-Regular-1', 'version': 'Version 1.0'})
font.setupOS2(sTypoAscender=945, sTypoDescender=-140, usWinAscent=945, usWinDescent=140, sCapHeight=741)
font.setupPost()
font.save(HERE.parents[1] / 'Assets' / 'Resources' / 'Portada' / 'Nilo-Tallado.ttf')
