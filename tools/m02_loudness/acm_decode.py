"""Decode radio lines using the Windows ACM driver and the game's trim and fact logic."""
import ctypes as c
import struct
import numpy as np


api = c.WinDLL('msacm32')
driver = c.c_void_p()


class Header(c.Structure):
    _pack_ = 1
    _layout_ = 'ms'
    _fields_ = [
        ('size', c.c_uint), ('flags', c.c_uint), ('user', c.c_size_t),
        ('src', c.c_void_p), ('length', c.c_uint), ('used', c.c_uint), ('src_user', c.c_size_t),
        ('dst', c.c_void_p), ('capacity', c.c_uint), ('written', c.c_uint), ('dst_user', c.c_size_t),
        ('reserved', c.c_uint * (15 if c.sizeof(c.c_void_p) == 8 else 10)),
    ]


def check(status):
    if status:
        raise RuntimeError(f'ACM error {status}')


@c.WINFUNCTYPE(c.c_int, c.c_void_p, c.c_size_t, c.c_uint)
def select_driver(handle, user, flags):
    size = 916 + c.sizeof(c.c_void_p)
    info = c.create_string_buffer(size)
    struct.pack_into('<I', info, 0, size)
    if api.acmDriverDetailsA(c.c_void_p(handle), info, 0) == 0:
        if b'Fraunhofer IIS MPEG Layer-3 Codec (' in info.raw:
            if api.acmDriverOpen(c.byref(driver), c.c_void_p(handle), 0) == 0:
                return 0
    return 1


def open_driver():
    check(api.acmDriverEnum(select_driver, 0, 0))
    if not driver.value:
        raise RuntimeError('No Fraunhofer IIS ACM decoder')


def decode(raw):
    pos = 12
    chunks = {}
    while pos + 8 <= len(raw):
        key, size = struct.unpack_from('<4sI', raw, pos)
        pos += 8
        chunks[key] = raw[pos:pos + size]
        pos += size
    fmt = c.create_string_buffer(chunks[b'fmt '])
    pcm = c.create_string_buffer(18)
    struct.pack_into('<H', pcm, 0, 1)
    check(api.acmFormatSuggest(driver, fmt, pcm, 18, 0x10000))
    rate, _, block, bits = struct.unpack_from('<IIHH', pcm, 4)
    assert bits == 16 and block == 2
    stream = c.c_void_p()
    check(api.acmStreamOpen(c.byref(stream), driver, fmt, pcm, None, 0, 0, 4))
    try:
        cap = c.c_uint()
        length = len(chunks[b'data'])
        check(api.acmStreamSize(stream, length, c.byref(cap), 0))
        data = c.create_string_buffer(chunks[b'data'])
        result = c.create_string_buffer(cap.value + 8192)
        h = Header(size=c.sizeof(Header), src=c.addressof(data), length=length,
                   dst=c.addressof(result), capacity=len(result))
        check(api.acmStreamPrepareHeader(stream, c.byref(h), 0))
        try:
            check(api.acmStreamConvert(stream, c.byref(h), 32))
            if h.used != length or not h.written:
                raise ValueError(f'ACM consumed {h.used}/{length} bytes')
        finally:
            check(api.acmStreamUnprepareHeader(stream, c.byref(h), 0))
        trim = int.from_bytes(chunks.get(b'trim', b''), 'little')
        count = int.from_bytes(chunks[b'fact'][:4], 'little')
        samples = np.frombuffer(result, dtype='<i2', count=h.written // 2)
        return rate, samples[trim:trim + count].copy()
    finally:
        check(api.acmStreamClose(stream, 0))
