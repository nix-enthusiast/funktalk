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

## wasi-libc and musl

<https://github.com/WebAssembly/wasi-libc>, the C library for WebAssembly. The parts of it that
the VMs need are inside `funktalk.wasm` and `desktop.wasm`. Most of it comes from musl,
<https://musl.libc.org>.

- wasi-libc is used under the MIT license, whose text is above.
- musl is Copyright © 2005-2020 Rich Felker, et al., under the MIT license, whose text is above.
- The memory allocator, dlmalloc by Doug Lea, is in the public domain (CC0).
- cloudlibc, which talks to the system, has this license:

```
Copyright (c) 2015-2017 Nuxi (https://nuxi.nl/) and contributors.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions
are met:
1. Redistributions of source code must retain the above copyright
   notice, this list of conditions and the following disclaimer.
2. Redistributions in binary form must reproduce the above copyright
   notice, this list of conditions and the following disclaimer in the
   documentation and/or other materials provided with the distribution.

THIS SOFTWARE IS PROVIDED BY THE AUTHOR AND CONTRIBUTORS ``AS IS'' AND
ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE
ARE DISCLAIMED.  IN NO EVENT SHALL THE AUTHOR OR CONTRIBUTORS BE LIABLE
FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS
OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION)
HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT
LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY
OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF
SUCH DAMAGE.
```

## Unicode

`vm/marks.h` was made from the data files of the [Unicode Character Database](https://www.unicode.org/ucd/),
and FunkTalk needs it to see `ç` or an emoji as one letter.

```
UNICODE LICENSE V3

COPYRIGHT AND PERMISSION NOTICE

Copyright © 1991-2026 Unicode, Inc.

NOTICE TO USER: Carefully read the following legal agreement. BY
DOWNLOADING, INSTALLING, COPYING OR OTHERWISE USING DATA FILES, AND/OR
SOFTWARE, YOU UNEQUIVOCALLY ACCEPT, AND AGREE TO BE BOUND BY, ALL OF THE
TERMS AND CONDITIONS OF THIS AGREEMENT. IF YOU DO NOT AGREE, DO NOT
DOWNLOAD, INSTALL, COPY, DISTRIBUTE OR USE THE DATA FILES OR SOFTWARE.

Permission is hereby granted, free of charge, to any person obtaining a
copy of data files and any associated documentation (the "Data Files") or
software and any associated documentation (the "Software") to deal in the
Data Files or Software without restriction, including without limitation
the rights to use, copy, modify, merge, publish, distribute, and/or sell
copies of the Data Files or Software, and to permit persons to whom the
Data Files or Software are furnished to do so, provided that either (a)
this copyright and permission notice appear with all copies of the Data
Files or Software, or (b) this copyright and permission notice appear in
associated Documentation.

THE DATA FILES AND SOFTWARE ARE PROVIDED "AS IS", WITHOUT WARRANTY OF ANY
KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT OF
THIRD PARTY RIGHTS.

IN NO EVENT SHALL THE COPYRIGHT HOLDER OR HOLDERS INCLUDED IN THIS NOTICE
BE LIABLE FOR ANY CLAIM, OR ANY SPECIAL INDIRECT OR CONSEQUENTIAL DAMAGES,
OR ANY DAMAGES WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS,
WHETHER IN AN ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION,
ARISING OUT OF OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THE DATA
FILES OR SOFTWARE.

Except as contained in this notice, the name of a copyright holder shall
not be used in advertising or otherwise to promote the sale, use or other
dealings in these Data Files or Software without prior written
authorization of the copyright holder.

SPDX-License-Identifier: Unicode-3.0
```

## GitHub's logo

`website/github-mark.svg` is from <https://github.com/logos>. It marks the link to the source
code in the corner of the website, nothing else. GitHub and its logo are trademarks of
GitHub, Inc. The logo is not under FunkTalk's license, so GitHub's own rules apply to any
use of it. FunkTalk is not made, supported or endorsed by GitHub.

Thanks to GitHub for the logo, and for a free home for the code, the tests and the website.
