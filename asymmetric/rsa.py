"""RSA с нуля. Открытый ключ: (n, e). Закрытый ключ: (n, d).

Учебный вариант без случайного дополнения (padding): одинаковый текст даёт одинаковый шифртекст.
"""
from .mathutils import mod_pow, mod_inverse, extended_gcd, random_prime

PUBLIC_EXPONENT = 65537
DEFAULT_BITS = 512


def generate_keys(bits=DEFAULT_BITS):
    """Новая пара (открытый, закрытый) при каждом вызове."""
    e = PUBLIC_EXPONENT
    while True:
        p = random_prime(bits // 2)
        q = random_prime(bits - bits // 2)
        if p == q:
            continue
        phi = (p - 1) * (q - 1)
        if extended_gcd(e, phi)[0] != 1:
            continue
        n = p * q
        return (n, e), (n, mod_inverse(e, phi))


def apply_key(number, key):
    """Основная операция RSA: number^k mod n. Годится и для открытого, и для закрытого ключа."""
    n, k = key
    if not 0 <= number < n:
        raise ValueError("number must be in range [0, n)")
    return mod_pow(number, k, n)


def _chunk_size(n):
    # один байт занят меткой 0x01, и всё число должно оставаться меньше n
    size = (n.bit_length() - 1) // 8 - 1
    if size < 1:
        raise ValueError("modulus is too small to encrypt text")
    return size


def encrypt(message, public_key):
    """Шифрует текст. Возвращает список чисел: по одному на каждую часть."""
    data = message.encode("utf-8")
    size = _chunk_size(public_key[0])
    blocks = []
    for start in range(0, len(data), size):
        # метка 0x01 впереди сохраняет ведущие нулевые байты
        number = int.from_bytes(b"\x01" + data[start:start + size], "big")
        blocks.append(apply_key(number, public_key))
    return blocks


def decrypt(ciphertext, private_key):
    """Расшифровывает список чисел. С чужим ключом вызывает ValueError."""
    data = b""
    for block in ciphertext:
        number = apply_key(block, private_key)
        raw = number.to_bytes((number.bit_length() + 7) // 8, "big")
        if not raw or raw[0] != 1:
            raise ValueError("wrong key or damaged ciphertext")
        data += raw[1:]
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        raise ValueError("wrong key or damaged ciphertext")
