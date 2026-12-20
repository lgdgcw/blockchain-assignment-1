"""Дерево Меркла. Листья - хеши записей одного блока; корень хранится в заголовке блока."""
from myhash import sha256_hex


def hash_pair(left, right):
    """Хеш пары: left + right как hex-текст в нижнем регистре."""
    return sha256_hex(left + right)


def _next_level(level):
    """Один шаг вверх по дереву. При нечётном числе хешей последний дублируется (как в Bitcoin)."""
    if len(level) % 2 == 1:
        level = level + [level[-1]]
    return [hash_pair(level[i], level[i + 1]) for i in range(0, len(level), 2)]


def merkle_root(records):
    """Корень Меркла по списку записей. Для одной записи корень = хеш этой записи."""
    if len(records) == 0:
        raise ValueError("Нельзя построить дерево Меркла без записей")
    level = [sha256_hex(record) for record in records]
    while len(level) > 1:
        level = _next_level(level)
    return level[0]


def merkle_proof(records, index):
    """Доказательство для записи records[index]: список (хеш_соседа, сторона_соседа).

    Сторона - "left" или "right": с какой стороны сосед стоит относительно нашего хеша.
    """
    if index < 0 or index >= len(records):
        raise IndexError("Нет записи с таким номером")
    level = [sha256_hex(record) for record in records]
    position = index
    proof = []
    while len(level) > 1:
        if len(level) % 2 == 1:
            level = level + [level[-1]]
        if position % 2 == 0:
            proof.append((level[position + 1], "right"))
        else:
            proof.append((level[position - 1], "left"))
        level = [hash_pair(level[i], level[i + 1]) for i in range(0, len(level), 2)]
        position = position // 2
    return proof


def proof_steps(record, proof):
    """Пошаговое вычисление по доказательству: список (сторона, сосед, получившийся_хеш)."""
    current = sha256_hex(record)
    steps = []
    for sibling, side in proof:
        if side == "right":
            current = hash_pair(current, sibling)
        else:
            current = hash_pair(sibling, current)
        steps.append((side, sibling, current))
    return steps


def verify_proof(record, proof, root):
    """Проверка принадлежности записи блоку без чтения остальных записей."""
    steps = proof_steps(record, proof)
    final = steps[-1][2] if steps else sha256_hex(record)
    return final == root
