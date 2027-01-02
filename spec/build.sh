#!/usr/bin/env bash
# Makes funktalk.pdf. In the shell of `nix develop .#spec`, or with asciidoctor-pdf and rouge installed.
set -e
cd "$(dirname "$0")"
asciidoctor-pdf \
  -r ./resources/extensions/lexers.rb \
  -r ./resources/extensions/theme.rb \
  --theme funktalk \
  -a pdf-themesdir=resources/themes \
  -a pdf-fontsdir=resources/fonts \
  -a reproducible \
  --failure-level=WARN \
  funktalk.adoc -o "${1:-funktalk.pdf}"
