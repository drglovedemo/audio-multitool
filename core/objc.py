"""The few calls into macOS' own classes that Qt does not offer, through ctypes. Mac only: nothing here is loaded elsewhere, and importing
this module loads nothing yet."""
from __future__ import annotations

import ctypes
import ctypes.util
from contextlib import contextmanager
from functools import cache

FRAMEWORKS = '/System/Library/Frameworks/{0}.framework/{0}'
Pointer = ctypes.c_void_p


@cache
def _runtime():
    library = ctypes.CDLL(ctypes.util.find_library('objc'))
    library.objc_getClass.restype = library.sel_registerName.restype = Pointer
    library.objc_getClass.argtypes = library.sel_registerName.argtypes = [ctypes.c_char_p]
    library.objc_autoreleasePoolPush.restype = Pointer
    library.objc_autoreleasePoolPop.argtypes = [Pointer]
    return library


@cache
def framework(name: str):
    return ctypes.CDLL(FRAMEWORKS.format(name))


@contextmanager
def pool():
    """What the calls inside make is let go at its end. Every thread that calls ``send`` needs one."""
    library = _runtime()
    held = library.objc_autoreleasePoolPush()
    try:
        yield
    finally:
        library.objc_autoreleasePoolPop(held)


def cls(name: str):
    """A class by its name, or None when this macOS has none of that name."""
    return _runtime().objc_getClass(name.encode())


def send(target, selector: str, *args, gives=Pointer):
    """``[target selector:args…]``. Whole numbers are passed as ``NSInteger``, everything else as a pointer. Nothing (None, 0) answers with nothing."""
    if not target:
        return None
    kinds = [ctypes.c_long if isinstance(arg, int) and not isinstance(arg, bool) and -2**31 < arg < 2**31 else Pointer for arg in args]
    call = ctypes.CFUNCTYPE(gives, Pointer, Pointer, *kinds)(('objc_msgSend', _runtime()))
    return call(target, _runtime().sel_registerName(selector.encode()), *args)


def string(text: str):
    framework('Foundation')
    return send(cls('NSString'), 'stringWithUTF8String:', ctypes.cast(ctypes.c_char_p(text.encode('utf-8', 'surrogateescape')), Pointer))


def text(value) -> str:
    """An ``NSString`` as Python's own ('' for nothing)."""
    found = send(value, 'UTF8String', gives=ctypes.c_char_p)
    return found.decode('utf-8', 'surrogateescape') if found else ''


def file_url(path):
    framework('Foundation')
    return send(cls('NSURL'), 'fileURLWithPath:', string(str(path)))


def path_of(url) -> str:
    return text(send(url, 'path'))


# ----- a block: what Apple's calls take for "tell me when it is done" -----

class _Descriptor(ctypes.Structure):
    _fields_ = [('reserved', ctypes.c_ulong), ('size', ctypes.c_ulong)]


class _Block(ctypes.Structure):
    _fields_ = [('isa', Pointer), ('flags', ctypes.c_int), ('reserved', ctypes.c_int), ('invoke', Pointer), ('descriptor', ctypes.POINTER(_Descriptor))]


_Answer = ctypes.CFUNCTYPE(None, Pointer, Pointer)
_kept: list = []            # macOS may answer long after nobody waits any more: these stay for as long as the app runs


def block(call) -> int:
    """``call(error)`` with an ``NSError`` or None, on a thread of macOS' own."""
    def answered(_block, error):
        call(error)
    function = _Answer(answered)
    descriptor = _Descriptor(0, ctypes.sizeof(_Block))
    kind = ctypes.addressof(Pointer.in_dll(ctypes.CDLL(None), '_NSConcreteGlobalBlock'))
    made = _Block(kind, 1 << 28, 0, ctypes.cast(function, Pointer), ctypes.pointer(descriptor))
    _kept.append((function, descriptor, made))
    return ctypes.addressof(made)
