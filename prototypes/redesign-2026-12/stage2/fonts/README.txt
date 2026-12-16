Typefaces for the stage 2 prototype, all under the SIL Open Font License 1.1 (texts beside this file).
Sources: the variable TTFs in github.com/google/fonts (ofl/figtree, ofl/instrumentsans, ofl/archivo).

  Figtree.woff2          weight 300-900                         25 KB
  InstrumentSans.woff2   weight 400-700, width fixed at 100%    45 KB
  Archivo.woff2          weight 400-800, width fixed at 100%    56 KB

Each is cut to Latin, Latin Extended-A and -B, Latin Extended Additional and common punctuation
(pyftsubset --unicodes=U+0000-024F,U+0259,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0300-0304,U+0308,U+0323,
U+1E00-1EFF,U+2000-206F,U+20AC,U+2122,U+2190-2199,U+2212,U+2215 --layout-features='*').
That covers Welsh (ŵ, ŷ), Irish and Gaelic accents. The live site's Figtree-latin.woff2 lacks ŵ and ŷ.

The map labels use the same faces as SDF glyph sheets in ../glyphs/<face>-<weight>/, made with fontnik from
static 500 and 700 instances (fontTools instancer).
