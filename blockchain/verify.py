"""Верификация всей цепочки, начиная с genesis-блока."""
from .block import GENESIS_PREV_HASH, DIFFICULTY_PREFIX, compute_block_hash
from .merkle import merkle_root

_FIELD_TYPES = {
    "index": int, "timestamp": int, "prev_hash": str, "merkle_root": str,
    "miner": str, "nonce": int, "hash": str, "records": list,
}


def _has_valid_structure(block):
    """Все поля на месте и нужного типа (иначе блок испорчен вручную)."""
    if not isinstance(block, dict):
        return False
    for name, expected_type in _FIELD_TYPES.items():
        if name not in block or type(block[name]) is not expected_type:
            return False
    if len(block["records"]) == 0:
        return False
    for record in block["records"]:
        if type(record) is not str:
            return False
    return True


def verify_chain(blocks):
    """Возвращает (True, 'Blockchain is valid') или (False, 'Block N: причина') для первой ошибки."""
    if type(blocks) is not list or len(blocks) == 0:
        return False, "Chain is empty: genesis block is missing"

    for position in range(len(blocks)):
        block = blocks[position]
        label = "Block " + str(position)

        if not _has_valid_structure(block):
            return False, label + ": malformed block"

        # 1. Номера по порядку и ссылка на хеш предыдущего блока
        if block["index"] != position:
            return False, label + ": wrong block number"
        expected_prev = GENESIS_PREV_HASH if position == 0 else blocks[position - 1]["hash"]
        if block["prev_hash"] != expected_prev:
            return False, label + ": wrong previous block hash"

        # 2. Корень Меркла, заново вычисленный по записям
        if merkle_root(block["records"]) != block["merkle_root"]:
            return False, label + ": wrong Merkle root"

        # 3. Хеш блока, заново вычисленный по заголовку
        if compute_block_hash(block) != block["hash"]:
            return False, label + ": wrong block hash"

        # 4. Proof of Work (кроме genesis-блока)
        if position > 0 and not block["hash"].startswith(DIFFICULTY_PREFIX):
            return False, label + ": Proof of Work is not satisfied (hash must start with " + DIFFICULTY_PREFIX + ")"

    return True, "Blockchain is valid"
