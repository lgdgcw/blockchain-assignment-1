"""Цифровая подпись: свой хеш (Assignment 1) + свой RSA (Task 1). Ничего не переписано заново."""
from asymmetric import apply_key
from myhash import sha256_hex


def _hash_number(message, n):
    # при n из 512 бит хеш (256 бит) всегда меньше n; mod нужен только для маленьких ключей
    return int(sha256_hex(message), 16) % n


def sign(message, private_key):
    """Подпись = операция закрытым ключом над хешем сообщения."""
    return apply_key(_hash_number(message, private_key[0]), private_key)


def verify(message, signature, public_key):
    """True, если операция открытым ключом над подписью даёт хеш сообщения."""
    n = public_key[0]
    if type(signature) is not int or not 0 <= signature < n:
        return False
    return apply_key(signature, public_key) == _hash_number(message, n)


__all__ = ["sign", "verify"]
