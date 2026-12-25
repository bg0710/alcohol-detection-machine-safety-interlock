#!/usr/bin/env sh
# Build src/alcohol_detection.c with the free SDCC compiler and run the
# simulator checks. The source is written for Keil C51; the only Keil-specific
# lines are the `sbit` pin declarations and <reg51.h>, which are rewritten
# here into SDCC's <8051.h> names. The C logic itself is unchanged.
#
# Needs: sdcc and its s51 simulator (Debian/Ubuntu: apt install sdcc sdcc-ucsim)
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$HERE/.."
BUILD="$HERE/build"
mkdir -p "$BUILD"

sed -E \
  -e 's/#include *<reg51.h>/#include <8051.h>/' \
  -e 's/^sbit ([A-Za-z_]+) *= *P([0-3])\^([0-7]);/#define \1 P\2_\3/' \
  "$ROOT/src/alcohol_detection.c" > "$BUILD/alcohol_detection_sdcc.c"

( cd "$BUILD" && sdcc -mmcs51 alcohol_detection_sdcc.c )
packihx "$BUILD/alcohol_detection_sdcc.ihx" > "$ROOT/firmware/alcohol_detection_sdcc.hex"
echo "Built firmware/alcohol_detection_sdcc.hex"

python3 "$HERE/test_interlock.py" "$BUILD/alcohol_detection_sdcc.ihx"
