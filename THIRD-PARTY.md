# Third-party software

FunkTalk is under the BSD 3-Clause License, see `LICENSE`. It builds on two other
projects. The VMs (`funktalk.wasm` and `desktop.wasm`) and every image, including the ones that
`disco build` makes, contain parts of them, so these notices belong with any copy
you pass on.

## OpenSmalltalk VM

<https://github.com/OpenSmalltalk/opensmalltalk-vm>. The virtual machine. The files in
`vmmaker/`, `vm/upstream.patch` and `vm/fix_interp.py` quote and change its source.
`nix run .#ide` downloads Cuis Smalltalk, which is under the MIT license too and not
part of this repository.

```
License (MIT):
All contributions from 3D Immersive Collaboration Consulting in this release are
Copyright (c) 2013 3D Immersive Collaboration Consulting, LLC.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in
all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
THE SOFTWARE.
```

## SqueakJS

<https://github.com/codefrau/SqueakJS>. `vm/prebuilt/tiny.image`, their
`headless.image`: the small Smalltalk system that every FunkTalk image starts from.

```
The MIT License (MIT)

Copyright (c) 2013-2025 Vanessa Freudenberg
Copyright (c) 2016 Fabio Niephaus, Google Inc.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Squeak

The website has a copy of [Squeak](https://squeak.org) 6.1, unchanged, for its button "Run
Squeak". It is not in this repository. Squeak shows its licenses when it starts, under
"License", and they are at <https://squeak.org/license/>:

- Most of it is Copyright (c) The Squeak Community, 1996-2022, under the MIT license, whose
  text is above.
- Parts are Copyright (c) Xerox Corp. 1981, 1982 and Copyright (c) Apple Computer, Inc.
  1985-1996, under the [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0).
- The Bitstream Vera fonts are Copyright (c) Bitstream, Inc. They may be passed on as part
  of other software, but not sold by themselves.

## GitHub's logo

`website/github-mark.svg` is from <https://github.com/logos>. It marks the link to the source
code in the corner of the website, nothing else. GitHub and its logo are trademarks of
GitHub, Inc. The logo is not under FunkTalk's license, so GitHub's own rules apply to any
use of it. FunkTalk is not made, supported or endorsed by GitHub.

Thanks to GitHub for the logo, and for a free home for the code, the tests and the website.
