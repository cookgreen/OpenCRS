"""Bounded immutable surface tint cache, with alpha preservation."""
from collections import OrderedDict
from functools import lru_cache
import sys
import pygame

NEUTRAL=(256,256,256)
_ALPHA_MASK=bytes(0 if v==0 else 255 for v in range(256))


@lru_cache(maxsize=128)
def _channel_lut(factor):
    # Match the reference Python round (ties to even) exactly.
    return bytes(min(255,round(v*factor/256)) for v in range(256))


def _brighten_reference(surface,factors):
    for y in range(surface.get_height()):
        for x in range(surface.get_width()):
            c=surface.get_at((x,y))
            if c.a:
                surface.set_at((x,y),tuple(min(255,round(c[i]*factors[i]/256))
                    for i in range(3))+(c.a,))


def _brighten_bytes(surface,factors):
    """Apply channel LUTs to a packed 32-bit surface, preserving hidden RGB.

    No NumPy/native DLL needed. A full alpha byte mask and integer bitwise
    operations operate on whole channel strings without per-pixel Python.
    Use the reference path for uncommon/padded/non-byte layouts.
    """
    masks=surface.get_masks()
    shifts=surface.get_shifts()
    if (surface.get_bytesize()!=4 or surface.get_pitch()!=surface.get_width()*4
            or any(m!=0xff<<shifts[i] or shifts[i]%8 for i,m in enumerate(masks[:3]))
            or masks[3] and (masks[3]!=0xff<<shifts[3] or shifts[3]%8)
            or any(not 0<=x<=4096 for x in factors)):
        return False
    channels=[shift//8 if sys.byteorder=='little' else 3-shift//8 for shift in shifts]
    view=None
    try:
        view=memoryview(surface.get_view('1')).cast('B')
        mask=None
        if masks[3]:
            alpha=view[channels[3]::4].tobytes()
            if not alpha: return True
            if 0 in alpha:
                # Mask is 0xFF for nontransparent pixels and zero otherwise.
                mask=int.from_bytes(alpha.translate(_ALPHA_MASK),'little')
        for i,factor in enumerate(factors):
            if factor==256: continue
            offset=channels[i]
            source=view[offset::4].tobytes()
            dest=source.translate(_channel_lut(factor))
            if mask is not None:
                a=int.from_bytes(source,'little')
                b=int.from_bytes(dest,'little')
                dest=(a ^ ((a ^ b)&mask)).to_bytes(len(source),'little')
            view[offset::4]=dest
        return True
    except (BufferError,ValueError,TypeError):
        # Acquisition is the only expected failure before writes. Do not
        # double-apply on a partially transformed pixel buffer.
        if view is not None: raise
        return False
    finally:
        if view is not None: view.release()


class LightingCache:
    def __init__(self,max_bytes=16*1024*1024):
        self.max_bytes=max_bytes
        self.entries=OrderedDict()
        self.bytes=0
    def tint(self,image,factors):
        if image is None or factors==NEUTRAL: return image
        key=(id(image),factors)
        if key in self.entries:
            self.entries.move_to_end(key)
            return self.entries[key][1]
        out=image.copy()
        if max(factors)<=256:
            out.fill(tuple(round(v*255/256) for v in factors),special_flags=pygame.BLEND_RGB_MULT)
        else:
            # Preserve exact RGBA and source format even on a cache miss.
            if not _brighten_bytes(out,factors):
                _brighten_reference(out,factors)
        size=out.get_width()*out.get_height()*out.get_bytesize()
        if size<=self.max_bytes:
            self.entries[key]=(image,out,size)
            self.bytes+=size
            while self.bytes>self.max_bytes:
                _,(_,_,n)=self.entries.popitem(last=False)
                self.bytes-=n
        return out
