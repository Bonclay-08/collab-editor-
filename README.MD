\# collab-editor



A small real-time multiplayer text editor built to learn networking,

data formats and visualization.



\- \*\*Server:\*\* Python, `websockets`. Relays operations and keeps a history log.

\- \*\*Client:\*\* a single HTML/JS page.

\- \*\*Conflict handling:\*\* a simple CRDT (RGA-style). Every character has a unique ID.



\## Run it



```

python -m pip install websockets

python server.py

```



Then open `index.html` in two browser windows.



\## Messages



| type | fields | meaning |

|------|--------|---------|

| `insert` | `id`, `after`, `ch` | add a character after the character with ID `after` |

| `delete` | `id` | mark a character deleted (it stays as a tombstone) |

| `presence` | `user`, `name`, `start`, `end` | a user's cursor/selection, stored as character IDs |

| `history` | `ops` | server to client: all past operations, sent on join |

| `leave` | `user` | server to client: a user disconnected |



IDs look like `{c, u}`: a Lamport counter and a random client name.



\## How conflicts are resolved



Inserts say "after character X" instead of "at position N", so they keep their

meaning when other edits arrive first. If two inserts target the same spot,

the higher ID goes first, and every client applies the same rule, so all

clients converge on the same text.



\## Known limits



\- The history only grows (tombstones are never cleaned up).

\- No reconnect logic: refresh the page after a server restart.

\- One document, no authentication.





IF YOU SUPPORT MANU MAN WHATS WRONG WOTH OUR FUCKING TEAM BROTHER , CAN WE WIN THE UCL 

I DONT KNOW MAYBE WE CAN 

