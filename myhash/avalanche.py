"""Вспомогательные функции для демонстрации лавинного эффекта."""


def count_different_bits(hex_a, hex_b):
    """Сколько битов отличается у двух hex-строк одинаковой длины."""
    if len(hex_a) != len(hex_b):
        raise ValueError("Строки должны быть одной длины")
    diff = int(hex_a, 16) ^ int(hex_b, 16)
    count = 0
    while diff > 0:
        count += diff & 1
        diff >>= 1
    return count
