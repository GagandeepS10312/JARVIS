# Router benchmark results

Generated 2026-12-07 14:27 on this machine. S-BERT loaded: **True**. Llama 3 tier: **off**.

Note: 61/200 queries in the 200-query set are identical to router S-BERT samples, so the held-out set (100 unseen phrasings) is the fairer accuracy figure.

| Configuration | 200-query acc | Held-out acc | Chit-chat left to chatbot | Mean latency | p95 latency |
|---|---|---|---|---|---|
| Regex / keyword only | 99.0% (198/200) | 82.0% (82/100) | 34/35 | 0.06 ms | 0.36 ms |
| S-BERT only (384-D) | 90.0% (180/200) | 83.0% (83/100) | 1/35 | 0.61 ms | 0.66 ms |
| Cascade S-BERT -> Regex | 99.5% (199/200) | 85.0% (85/100) | 35/35 | 0.67 ms | 1.01 ms |

**Cascade S-BERT -> Regex: tier usage** — regex: 168, sbert: 112, none: 12, sbert-low: 8

Misses on 200-query set:
- `read contents of readme.txt` — expected FILE_ACCESS, got SAFARI_EMAIL (sbert-low)

Misses on held-out set:
- `set up a fastapi backend for a library system` — expected SCAFFOLD_PROJECT, got None (none)
- `spin up a node project for a chat server` — expected SCAFFOLD_PROJECT, got None (none)
- `make a sentiment analysis project using bert` — expected SCAFFOLD_PROJECT, got ADB_AUTOMATION (sbert-low)
- `start a c++ project for a bank management system` — expected SCAFFOLD_PROJECT, got None (none)
- `there is a bug in parser.py can you find it` — expected CODE_ASSIST, got None (none)
- `make server.js more efficient` — expected CODE_ASSIST, got None (none)
- `restructure app.py so it is cleaner` — expected CODE_ASSIST, got None (none)
- `what is wrong with my code in index.js` — expected CODE_ASSIST, got None (none)
- `dig into recent work on brain computer interfaces` — expected WEB_RESEARCH, got None (none)
- `find information about lab grown meat regulation` — expected WEB_RESEARCH, got None (none)
- `gather web sources on 6g networks and explain` — expected WEB_RESEARCH, got ASSIGNMENT (sbert-low)
- `show me the contents of notes.txt` — expected FILE_ACCESS, got None (none)
- `make a new file called todo.md` — expected FILE_ACCESS, got None (none)
- `get rid of the file draft_old.docx` — expected FILE_ACCESS, got None (none)
- `scan my webmail for urgent messages` — expected SAFARI_EMAIL, got WHATSAPP (sbert-low)

### Held-out accuracy per class (Cascade S-BERT -> Regex)

| Class | Accuracy |
|---|---|
| ADB_AUTOMATION | 10/10 |
| ASSIGNMENT | 10/10 |
| CODE_ASSIST | 6/10 |
| FILE_ACCESS | 7/10 |
| PRESENTATION | 10/10 |
| SAFARI_EMAIL | 9/10 |
| SCAFFOLD_PROJECT | 6/10 |
| SYSTEM_COMMAND | 10/10 |
| WEB_RESEARCH | 7/10 |
| WHATSAPP | 10/10 |
