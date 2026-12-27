"""Своя модульная арифметика: степень по модулю, алгоритм Евклида, проверка простоты.

Без pow(a, b, m), gcd и других готовых функций. Случайные байты берутся из os.urandom.
"""
import os

SMALL_PRIMES = [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59, 61, 67, 71, 73, 79, 83, 89, 97]


def mod_pow(base, exponent, modulus):
    """base^exponent mod modulus методом «возведение в квадрат и умножение»."""
    result = 1 % modulus
    base = base % modulus
    while exponent > 0:
        if exponent & 1:
            result = (result * base) % modulus
        base = (base * base) % modulus
        exponent >>= 1
    return result


def extended_gcd(a, b):
    """Расширенный алгоритм Евклида: (g, x, y), где a*x + b*y = g = НОД(a, b)."""
    old_r, r = a, b
    old_x, x = 1, 0
    old_y, y = 0, 1
    while r != 0:
        q = old_r // r
        old_r, r = r, old_r - q * r
        old_x, x = x, old_x - q * x
        old_y, y = y, old_y - q * y
    return old_r, old_x, old_y


def mod_inverse(a, modulus):
    """Обратное число: (a * результат) % modulus == 1."""
    g, x, _ = extended_gcd(a % modulus, modulus)
    if g != 1:
        raise ValueError("inverse does not exist")
    return x % modulus


def random_bits(bits):
    """Случайное число от 0 до 2^bits - 1."""
    size = (bits + 7) // 8
    return int.from_bytes(os.urandom(size), "big") >> (size * 8 - bits)


def is_probable_prime(n, rounds=40):
    """Тест Миллера-Рабина. Вероятность принять составное число не больше 4^-rounds."""
    if n < 2:
        return False
    for p in SMALL_PRIMES:
        if n % p == 0:
            return n == p
    # n - 1 = d * 2^s, где d нечётное
    d = n - 1
    s = 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for _ in range(rounds):
        a = 2 + random_bits(n.bit_length() + 8) % (n - 3)   # основание из [2, n-2]
        x = mod_pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(s - 1):
            x = (x * x) % n
            if x == n - 1:
                break
        else:
            return False   # a - свидетель того, что n составное
    return True


def random_prime(bits):
    """Простое число ровно из bits бит (два старших бита = 1, чтобы p*q имело 2*bits бит)."""
    while True:
        candidate = random_bits(bits) | (3 << (bits - 2)) | 1
        if is_probable_prime(candidate):
            return candidate
