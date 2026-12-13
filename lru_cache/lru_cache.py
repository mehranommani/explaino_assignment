class Node:
    """One entry of the doubly linked list."""

    def __init__(self, key, value):
        self.key = key
        self.value = value
        self.prev = None
        self.next = None


class LRUCache:
    """LRU cache with O(1) get/put: dict (key -> Node) + doubly linked list.

    List order: head <-> [least recently used ... most recently used] <-> tail
    """

    def __init__(self, capacity: int):
        self.capacity = capacity
        self.cache = {}                  # key -> Node
        self.head = Node(0, 0)           # dummy left end (oldest side)
        self.tail = Node(0, 0)           # dummy right end (newest side)
        self.head.next = self.tail
        self.tail.prev = self.head

    def _remove(self, node):
        prev = node.prev
        nxt = node.next
        prev.next = nxt
        nxt.prev = prev

    def _add_to_end(self, node):
        last = self.tail.prev
        last.next = node
        node.prev = last
        node.next = self.tail
        self.tail.prev = node

    def get(self, key: int) -> int:
        if key not in self.cache:
            return -1
        node = self.cache[key]
        self._remove(node)
        self._add_to_end(node)
        return node.value

    def put(self, key: int, value: int) -> None:
        if key in self.cache:
            self._remove(self.cache[key])
        elif len(self.cache) == self.capacity:
            oldest = self.head.next
            self._remove(oldest)
            del self.cache[oldest.key]
        node = Node(key, value)
        self.cache[key] = node
        self._add_to_end(node)
