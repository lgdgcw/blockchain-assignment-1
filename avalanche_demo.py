"""Демонстрация лавинного эффекта: меняем один символ / один бит и считаем изменившиеся биты хеша."""
from myhash import sha256_hex, count_different_bits


def show_pair(text_a, text_b):
    hash_a = sha256_hex(text_a)
    hash_b = sha256_hex(text_b)
    changed = count_different_bits(hash_a, hash_b)
    print("Вход 1 :", repr(text_a))
    print("Хеш 1  :", hash_a)
    print("Вход 2 :", repr(text_b))
    print("Хеш 2  :", hash_b)
    print("Изменилось битов: " + str(changed) + " из 256 (" + str(round(changed * 100 / 256, 1)) + "%)")
    print()


def average_single_bit_flip(base_text):
    """Переворачиваем по очереди каждый бит каждого байта входа и усредняем результат."""
    data = list(base_text.encode("utf-8"))
    original = sha256_hex(bytes(data))
    total = 0
    flips = 0
    for i in range(len(data)):
        for bit in range(8):
            changed = list(data)
            changed[i] = changed[i] ^ (1 << bit)
            total += count_different_bits(original, sha256_hex(bytes(changed)))
            flips += 1
    return total / flips, flips


if __name__ == "__main__":
    print("=== Лавинный эффект SHA-256 (собственная реализация) ===\n")
    show_pair("Hello, blockchain!", "Hello, blockchain?")
    show_pair("Alice -> Bob: 30", "Alice -> Bob: 31")
    show_pair("abc", "abd")
    text = "Alice -> Bob: 30"
    average, flips = average_single_bit_flip(text)
    print("Среднее по " + str(flips) + " переворотам одного бита во входе " + repr(text) + ": "
          + str(round(average, 2)) + " битов из 256 (идеал = 128)")
