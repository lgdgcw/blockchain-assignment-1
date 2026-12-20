"""SHA-256, реализованный с нуля (FIPS 180-4).

Внутри используются только переменные, базовые операторы (+, &, |, ^, ~, <<, >>, %),
циклы, if, списки и собственные функции. Никаких криптографических библиотек.
Константы K и начальные значения H_INIT взяты из опубликованного стандарта.
"""

MASK32 = 0xFFFFFFFF
HEX_DIGITS = "0123456789abcdef"

# Первые 32 бита дробных частей кубических корней первых 64 простых чисел.
K = [
    0x428A2F98, 0x71374491, 0xB5C0FBCF, 0xE9B5DBA5, 0x3956C25B, 0x59F111F1, 0x923F82A4, 0xAB1C5ED5,
    0xD807AA98, 0x12835B01, 0x243185BE, 0x550C7DC3, 0x72BE5D74, 0x80DEB1FE, 0x9BDC06A7, 0xC19BF174,
    0xE49B69C1, 0xEFBE4786, 0x0FC19DC6, 0x240CA1CC, 0x2DE92C6F, 0x4A7484AA, 0x5CB0A9DC, 0x76F988DA,
    0x983E5152, 0xA831C66D, 0xB00327C8, 0xBF597FC7, 0xC6E00BF3, 0xD5A79147, 0x06CA6351, 0x14292967,
    0x27B70A85, 0x2E1B2138, 0x4D2C6DFC, 0x53380D13, 0x650A7354, 0x766A0ABB, 0x81C2C92E, 0x92722C85,
    0xA2BFE8A1, 0xA81A664B, 0xC24B8B70, 0xC76C51A3, 0xD192E819, 0xD6990624, 0xF40E3585, 0x106AA070,
    0x19A4C116, 0x1E376C08, 0x2748774C, 0x34B0BCB5, 0x391C0CB3, 0x4ED8AA4A, 0x5B9CCA4F, 0x682E6FF3,
    0x748F82EE, 0x78A5636F, 0x84C87814, 0x8CC70208, 0x90BEFFFA, 0xA4506CEB, 0xBEF9A3F7, 0xC67178F2,
]

# Первые 32 бита дробных частей квадратных корней первых 8 простых чисел.
H_INIT = [
    0x6A09E667, 0xBB67AE85, 0x3C6EF372, 0xA54FF53A,
    0x510E527F, 0x9B05688C, 0x1F83D9AB, 0x5BE0CD19,
]


def _rotr(x, n):
    """Циклический сдвиг 32-битного слова вправо на n бит."""
    return ((x >> n) | (x << (32 - n))) & MASK32


def _to_byte_list(data):
    """Текст (UTF-8) или байты -> список чисел 0..255."""
    if isinstance(data, str):
        return list(data.encode("utf-8"))
    if isinstance(data, (bytes, bytearray)):
        return list(data)
    raise TypeError("sha256_hex принимает str или bytes")


def _pad(message):
    """Дополнение (padding): бит 1, нули, затем длина сообщения в битах (8 байт, big-endian)."""
    bit_length = len(message) * 8
    message.append(0x80)
    while len(message) % 64 != 56:
        message.append(0x00)
    for shift in range(56, -8, -8):
        message.append((bit_length >> shift) & 0xFF)
    return message


def _compress(state, chunk):
    """Обработка одного 64-байтного блока: расписание сообщения и 64 раунда."""
    w = [0] * 64
    for t in range(16):
        i = t * 4
        w[t] = (chunk[i] << 24) | (chunk[i + 1] << 16) | (chunk[i + 2] << 8) | chunk[i + 3]
    for t in range(16, 64):
        s0 = _rotr(w[t - 15], 7) ^ _rotr(w[t - 15], 18) ^ (w[t - 15] >> 3)
        s1 = _rotr(w[t - 2], 17) ^ _rotr(w[t - 2], 19) ^ (w[t - 2] >> 10)
        w[t] = (w[t - 16] + s0 + w[t - 7] + s1) & MASK32

    a, b, c, d, e, f, g, h = state
    for t in range(64):
        big_s1 = _rotr(e, 6) ^ _rotr(e, 11) ^ _rotr(e, 25)
        choice = (e & f) ^ ((~e) & g)
        temp1 = (h + big_s1 + choice + K[t] + w[t]) & MASK32
        big_s0 = _rotr(a, 2) ^ _rotr(a, 13) ^ _rotr(a, 22)
        majority = (a & b) ^ (a & c) ^ (b & c)
        temp2 = (big_s0 + majority) & MASK32
        h = g
        g = f
        f = e
        e = (d + temp1) & MASK32
        d = c
        c = b
        b = a
        a = (temp1 + temp2) & MASK32

    working = [a, b, c, d, e, f, g, h]
    return [(state[i] + working[i]) & MASK32 for i in range(8)]


def sha256_hex(data):
    """Возвращает SHA-256 от текста или байтов как строку из 64 hex-символов (нижний регистр)."""
    message = _pad(_to_byte_list(data))
    state = list(H_INIT)
    for start in range(0, len(message), 64):
        state = _compress(state, message[start:start + 64])

    result = ""
    for word in state:
        for shift in range(28, -4, -4):
            result += HEX_DIGITS[(word >> shift) & 0xF]
    return result
