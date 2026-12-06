"""Block Allocation Table (FAT-style) manager for VFS data blocks."""

import struct
from typing import List

from core.exceptions import VFSCorruptError, VFSDiskFullError

BLOCK_FREE = -2
BLOCK_EOF = -1
BLOCK_ENTRY_SIZE = 4  # int32 per block


class BlockManager:
    """Manages allocation, chaining, and deallocation of virtual data blocks."""

    def __init__(self, total_blocks: int, table: List[int] | None = None) -> None:
        self.total_blocks = total_blocks
        if table is not None:
            if len(table) != total_blocks:
                raise VFSCorruptError("Block table length does not match total_blocks.")
            self.table = list(table)
        else:
            self.table = [BLOCK_FREE] * total_blocks

    @property
    def free_blocks(self) -> int:
        return sum(1 for entry in self.table if entry == BLOCK_FREE)

    @property
    def used_blocks(self) -> int:
        return self.total_blocks - self.free_blocks

    def allocate(self, count: int) -> List[int]:
        """Allocate `count` free blocks and link them as a chain.

        Raises VFSDiskFullError without mutating state if insufficient blocks exist.
        """
        if count <= 0:
            return []

        allocated: List[int] = []
        for idx, entry in enumerate(self.table):
            if entry == BLOCK_FREE:
                allocated.append(idx)
                if len(allocated) == count:
                    break

        if len(allocated) < count:
            raise VFSDiskFullError(
                f"Disk penuh: membutuhkan {count} block, hanya tersedia {len(allocated)} block kosong."
            )

        for i in range(len(allocated) - 1):
            self.table[allocated[i]] = allocated[i + 1]
        self.table[allocated[-1]] = BLOCK_EOF
        return allocated

    def deallocate(self, first_block: int) -> List[int]:
        """Free all blocks in the chain starting at `first_block`."""
        if first_block < 0:
            return []

        chain = self.get_chain(first_block)
        for blk in chain:
            self.table[blk] = BLOCK_FREE
        return chain

    def get_chain(self, first_block: int) -> List[int]:
        """Return ordered list of block indices starting at `first_block`."""
        if first_block < 0:
            return []

        chain: List[int] = []
        visited = set()
        curr = first_block
        while curr != BLOCK_EOF:
            if curr < 0 or curr >= self.total_blocks:
                raise VFSCorruptError(f"Block index out of range: {curr}")
            if curr in visited:
                raise VFSCorruptError(f"Circular block reference detected at block {curr}")
            visited.add(curr)
            chain.append(curr)
            curr = self.table[curr]
        return chain

    def pack(self) -> bytes:
        """Serialize block table to bytes."""
        return struct.pack(f"<{self.total_blocks}i", *self.table)

    @classmethod
    def unpack(cls, data: bytes, total_blocks: int) -> "BlockManager":
        """Deserialize block table from bytes."""
        expected = total_blocks * BLOCK_ENTRY_SIZE
        if len(data) < expected:
            raise VFSCorruptError("Block allocation table is truncated.")
        table = list(struct.unpack(f"<{total_blocks}i", data[:expected]))
        return cls(total_blocks=total_blocks, table=table)
