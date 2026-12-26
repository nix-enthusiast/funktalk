#pragma once
#include <stdio.h>
typedef FILE *sqImageFile;
typedef long squeakFileOffsetType;
#define invalidSqImageFile(f) (!(f))
#define sqImageFileOpen fopen
#define sqImageFileClose fclose
#define sqImageFilePosition ftell
#define sqImageFileRead fread
#define sqImageFileWrite fwrite
#define sqImageFileSeek(f, o) fseek(f, o, SEEK_SET)
#define sqImageFileSeekEnd(f, o) fseek(f, o, SEEK_END)
#define sqImageFileStartLocation(f, n, s) 0
#define sqImageFileIsEmbedded() 0
