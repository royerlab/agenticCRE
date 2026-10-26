#!/usr/bin/env bash
# cropglyph.sh  IN.pdf  OUT.pdf  X  Y_FROM_TOP  W  H
# Extracts a rectangular region of a one-page PDF as a standalone, tightly
# cropped, still-vector PDF. All coordinates are PostScript points, measured
# from the TOP-LEFT of the page (the way you read them off a render).
#
# Step 1: pdftocairo clips the content to the box but keeps the page size.
# Step 2: gs -sDEVICE=bbox measures the ink that survived.
# Step 3: gs -sDEVICE=pdfwrite shifts that ink to the origin on a tight page.
set -euo pipefail
IN="$1"; OUT="$2"; GX="$3"; GY="$4"; GW="$5"; GH="$6"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT

pdftocairo -pdf -x "$GX" -y "$GY" -W "$GW" -H "$GH" "$IN" "$TMP/clip.pdf"

BB=$(gs -q -dBATCH -dNOPAUSE -sDEVICE=bbox "$TMP/clip.pdf" 2>&1 | grep HiRes)
read -r _ x0 y0 x1 y1 <<< "$BB"
W=$(awk "BEGIN{printf \"%.3f\", $x1-$x0}")
H=$(awk "BEGIN{printf \"%.3f\", $y1-$y0}")

gs -q -o "$OUT" -sDEVICE=pdfwrite -dPDFSETTINGS=/prepress \
   -dDEVICEWIDTHPOINTS="$W" -dDEVICEHEIGHTPOINTS="$H" -dFIXEDMEDIA \
   -dAutoFilterColorImages=false -dColorImageFilter=/FlateEncode \
   -dAutoFilterGrayImages=false  -dGrayImageFilter=/FlateEncode \
   -dDownsampleColorImages=false -dDownsampleGrayImages=false \
   -c "<</PageOffset [-$x0 -$y0]>> setpagedevice" -f "$TMP/clip.pdf"

printf '%-46s %8s pt  %6s bytes  %s raster\n' "$(basename "$OUT")" \
  "$(pdfinfo "$OUT" | awk '/Page size/{printf "%.0fx%.0f", $3, $5}')" \
  "$(stat -c%s "$OUT")" \
  "$(pdfimages -list "$OUT" | tail -n +3 | wc -l)"
