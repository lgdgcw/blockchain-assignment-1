"""Собственная хеш-функция (отдельный пакет, не зависит от блокчейна)."""
from .sha256 import sha256_hex
from .avalanche import count_different_bits

__all__ = ["sha256_hex", "count_different_bits"]
