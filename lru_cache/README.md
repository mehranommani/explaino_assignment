# LRU Cache

LeetCode 146. Design a cache with a fixed capacity that throws out the
**least recently used** entry when it is full. `get` and `put` must both run in O(1).

## The problem in plain words

Think of a small desk that fits only 2 books.

- `put(key, value)`: put a book on the desk. If the desk is full, remove the book
  that was touched longest ago.
- `get(key)`: pick up a book. It now counts as "just used", so it is the last one to be removed.

So the cache has to answer two questions fast: **where is this key?** and
**which key was used longest ago?**

## How I got to the solution

**1. First idea: dict + list (works, but O(n)).**
A `dict` stores `key -> value`, and a Python `list` stores the keys in order of use
(oldest first, newest last).

- `get`: take the key out of the list and append it again, so it is the newest.
- `put`: if full, `pop(0)` removes the oldest key, then append the new one.

This is correct and easy to read. The problem is `list.remove(key)`:
Python has to scan the list to find the key, which is **O(n)**. The task asks for O(1).

**2. Fix: dict + doubly linked list (O(1)).**
The slow part was finding and moving an element in the order list. A linked list
fixes this, if the dict can point **directly to the node**.

```
head <-> [oldest] <-> ... <-> [newest] <-> tail
```

- The `dict` maps `key -> Node`, so I find the node without searching.
- Each node knows its `prev` and `next`, so I can cut it out of the middle
  by re-connecting its two neighbours. That is O(1).
- The oldest entry is always `head.next`, the newest is always `tail.prev`.

**Why doubly linked?** To remove a node from the middle I need the node
*before* it and the node *after* it. With only `next`, finding the previous node
would need a scan again.

**Why dummy `head` and `tail`?** They are fake nodes that are always there, so I never
have to handle "list is empty" or "this is the first/last node" as special cases.

## How it works

| Operation | What happens |
|---|---|
| `get(key)` | Missing: return `-1`. Found: cut the node out, put it at the end (newest), return its value. |
| `put(key, value)` | Key exists: remove its old node. Else if full: remove `head.next` (oldest) from the list **and** the dict. Then add the new node at the end. |

Two small helpers do all the pointer work:

- `_remove(node)`: connects `node.prev` and `node.next` to each other.
- `_add_to_end(node)`: inserts the node just before `tail`.

### Example (capacity 2)

```
put(1,1)   head <-> 1 <-> tail
put(2,2)   head <-> 1 <-> 2 <-> tail
get(1)     head <-> 2 <-> 1 <-> tail      (1 was used, so it moves to the end)
put(3,3)   full, evict oldest = 2
           head <-> 1 <-> 3 <-> tail
get(2)     -1
```

## Complexity

- Time: `get` O(1), `put` O(1) (dict lookup + a fixed number of pointer changes).
- Space: O(capacity).

## Alternatives I considered

- **`collections.OrderedDict`**: `move_to_end` and `popitem(last=False)` give the same
  behaviour in a few lines and is faster in practice (it is implemented in C).
  I built the linked list by hand instead, because it shows the mechanism and
  because that was the requested approach.
- **Dict + list**: simplest, but O(n), see above.

## Edge cases covered by the tests

- capacity 1
- `put` on an existing key updates the value **and** makes it the newest
- `get` changes the order (a read counts as use)
- `get` of a missing key returns `-1`
- the LeetCode example from the problem statement

## Run

```
pip install pytest
pytest
```

Use it directly:

```python
from lru_cache import LRUCache

cache = LRUCache(2)
cache.put(1, 1)
cache.put(2, 2)
cache.get(1)      # 1
cache.put(3, 3)   # evicts key 2
cache.get(2)      # -1
```

## Files

- `lru_cache.py`: `Node` and `LRUCache`
- `test_lru_cache.py`: pytest tests
