"""
J.A.R.V.I.S. Semantic Intent Router
===================================

Routes a spoken / typed command to one of 10 intent classes using the cascade
described in the project report:

    1. S-BERT   - all-MiniLM-L6-v2 (384-D) nearest-sample cosine similarity
    2. Llama 3  - local Ollama model, consulted only when S-BERT is unsure
    3. Regex    - high-precision verb/object rules + keyword patterns

The 10 intent classes (what the evaluation measures):

    ASSIGNMENT, PRESENTATION, SCAFFOLD_PROJECT, CODE_ASSIST, WEB_RESEARCH,
    FILE_ACCESS, SYSTEM_COMMAND, SAFARI_EMAIL, WHATSAPP, ADB_AUTOMATION

Some classes have finer sub-intents (e.g. CODE_ASSIST -> REVIEW_CODE) that pick
the exact executor; CLASS_OF maps every sub-intent to its class.

S-BERT is accepted when it is confident (score >= SBERT_ACCEPT and a clear
margin over the runner-up class) AND no high-precision regex rule contradicts
it. Otherwise the query is "ambiguous": Llama 3 is asked (if Ollama is
running), and if that is unavailable or unsure, the regex tier decides. If the
regex tier is silent too, a lower-confidence S-BERT match is used as a last
resort before handing the query to the general chatbot.
"""

import os
import sys
import re
import time
import json
import threading

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
if "torch" in sys.modules:
    try:
        sys.modules["torch"].set_num_threads(1)
    except Exception:
        pass

import numpy as np

from engine.command import speak, ui_call

# ---------------------------------------------------------------------------
#  Intent taxonomy
# ---------------------------------------------------------------------------

INTENT_CLASSES = [
    "ASSIGNMENT", "PRESENTATION", "SCAFFOLD_PROJECT", "CODE_ASSIST", "WEB_RESEARCH",
    "FILE_ACCESS", "SYSTEM_COMMAND", "SAFARI_EMAIL", "WHATSAPP", "ADB_AUTOMATION",
]

CLASS_OF = {
    "ASSIGNMENT": "ASSIGNMENT",
    "PRESENTATION": "PRESENTATION",
    "DOCUMENT": "PRESENTATION",            # DOCX artifacts share the artifact-builder class
    "SCAFFOLD_PROJECT": "SCAFFOLD_PROJECT",
    "FULL_CODING_LIFECYCLE": "SCAFFOLD_PROJECT",
    "EXPLAIN_CODE": "CODE_ASSIST",
    "REVIEW_CODE": "CODE_ASSIST",
    "IMPROVE_CODE": "CODE_ASSIST",
    "PLAN_CODING": "CODE_ASSIST",
    "MODULAR_DESIGN": "CODE_ASSIST",
    "TEST_CODE": "CODE_ASSIST",
    "REFACTOR_CODE": "CODE_ASSIST",
    "DOCUMENT_CODE": "CODE_ASSIST",
    "WEB_RESEARCH": "WEB_RESEARCH",
    "FILE_ACCESS": "FILE_ACCESS",
    "SYSTEM_COMMAND": "SYSTEM_COMMAND",
    "SAFARI_EMAIL": "SAFARI_EMAIL",
    "WHATSAPP": "WHATSAPP",
    "ADB_AUTOMATION": "ADB_AUTOMATION",
}


def class_of(intent):
    """Maps a sub-intent (or class) to one of the 10 intent classes."""
    return CLASS_OF.get(intent, intent)


# Sample utterances (S-BERT "prototypes"). Each sub-intent's samples are embedded
# once at start-up; a query is matched to its nearest sample.
INTENT_SAMPLES = {
    "ASSIGNMENT": [
        "make an assignment on deep learning",
        "write an assignment about transformers",
        "create assignment on neural networks",
        "generate assignment on machine learning",
        "write a report on artificial intelligence",
        "prepare a college assignment on economics",
        "draft my homework assignment on thermodynamics",
        "write an essay style assignment on climate change",
    ],
    "PRESENTATION": [
        "make a presentation on transformers",
        "create a ppt for machine learning",
        "make slides about deep learning",
        "generate a powerpoint presentation on neural networks",
        "create ppt slides explaining transformers",
        "build a slide deck on product strategy",
        "prepare presentation slides for my seminar on 5g",
    ],
    "DOCUMENT": [
        "write a word document on neural networks",
        "create a docx report about solar energy",
        "make a document on cloud computing",
        "generate a word file explaining blockchain",
    ],
    "SCAFFOLD_PROJECT": [
        "build a machine learning project",
        "create a deep learning model using pytorch",
        "make a website for a shop",
        "scaffold a python project",
        "write a python flask application",
        "build a node express API",
        "create a transformer model project",
        "build a todo list app in react",
        "create a django blog project",
        "code a c++ calculator program",
    ],
    "FULL_CODING_LIFECYCLE": [
        "engineer project for ecommerce platform",
        "solve coding task with full lifecycle",
        "develop software with requirements tests and docs",
        "execute complete 6-stage engineering lifecycle",
        "engineer robust fullstack project",
    ],
    "EXPLAIN_CODE": [
        "explain code main.py",
        "teach me what this code does",
        "walk me through features.py",
        "explain this python file",
        "what does this code do",
        "help me understand the function in utils.py",
    ],
    "REVIEW_CODE": [
        "review my code file",
        "debug script.py",
        "fix bugs in my code",
        "correct code main.py",
        "check my file for errors",
        "why is my python script crashing",
    ],
    "IMPROVE_CODE": [
        "improve code quality",
        "optimize main.py",
        "suggest improvements for features.py",
        "make this code faster",
        "speed up my sorting function",
    ],
    "PLAN_CODING": [
        "plan coding task for cache",
        "analyze requirements for authentication system",
        "outline architecture and logic flow for rate limiter",
        "plan code inputs outputs and edge cases",
        "write pseudocode and plan for binary search",
    ],
    "MODULAR_DESIGN": [
        "modular design for microservice",
        "break down into modules for payment gateway",
        "design modular architecture for chat app",
        "component design and interfaces for system",
        "decouple classes and modules for project",
    ],
    "TEST_CODE": [
        "write unit tests for helper.py",
        "generate unit tests with edge cases for features.py",
        "create pytest suite for my code",
        "test edge cases and boundaries for module",
        "write tests for authentication service",
    ],
    "REFACTOR_CODE": [
        "refactor code helper.py",
        "refactor my python script",
        "clean up code and remove redundancy in main.py",
        "optimize code for performance and maintainability",
        "refactor functions and improve naming",
        "clean code with type annotations",
    ],
    "DOCUMENT_CODE": [
        "document code helper.py",
        "generate documentation and docstrings for features.py",
        "create API documentation for module",
        "write docstrings and usage guide for file",
        "generate api docs for python script",
    ],
    "WEB_RESEARCH": [
        "research reinforcement learning",
        "search chrome and explain LLMs",
        "deep dive into quantum computing",
        "feed data on latest AI models",
        "tell me about transformers from web research",
        "look up the latest news on electric cars and summarize",
        "find recent papers about protein folding",
    ],
    "FILE_ACCESS": [
        "search file dataset.csv",
        "read file config.json",
        "create file script.py",
        "delete file temp.txt",
        "list files in folder Desktop",
        "find my resume pdf on the laptop",
        "show what is inside the downloads folder",
        "open the folder called projects",
    ],
    "SYSTEM_COMMAND": [
        "run command pip install numpy",
        "execute terminal command ls -la",
        "run shell command restart",
        "execute command in terminal",
        "run git pull in the terminal",
        "type a bash command for me",
    ],
    "SAFARI_EMAIL": [
        "check mail",
        "check email",
        "check my emails",
        "read my mail",
        "check safari emails",
        "analyze safari email",
        "read my gmail in safari",
        "check my outlook emails in safari",
        "read mails in outlook and gmail using safari",
        "reply to safari email",
        "draft a reply in safari email",
        "compose email in safari",
        "any new emails from my professor",
        "write an email reply to the hr team",
    ],
    "WHATSAPP": [
        "check whatsapp messages",
        "summarize whatsapp chat",
        "read whatsapp inbox",
        "open whatsapp web in safari",
        "send a message on whatsapp",
        "draft a quick whatsapp reply",
        "whatsapp briefing",
        "did anyone text me on whatsapp",
    ],
    "ADB_AUTOMATION": [
        "check connected adb devices",
        "adb devices",
        "make call using adb",
        "send sms using android debug bridge",
        "adb tap screen at coordinates",
        "adb press home button",
        "press back on android phone",
        "adb input text on phone",
        "check android battery via adb",
        "take a screenshot of my android phone",
    ],
}

_INTENT_NAMES = "|".join(sorted(CLASS_OF, key=len, reverse=True))

# Questions that should go straight to the chatbot unless a regex rule says otherwise.
_QUESTION_RE = re.compile(r"^(what|who|whom|whose|why|when|where|which|how|is|are|can|could|does|do|tell me a joke)\b")
_CODE_HINT_RE = re.compile(r"\b(code|codes|coding|script|program|function|class|module|repo|repository|bug|tests?)\b|\b[\w-]+\.(py|js|ts|jsx|tsx|java|cpp|c|go|rs|sh|rb|php|cs|kt|swift)\b")
_ROUTABLE_HINT_RE = re.compile(r"\b(files?|folders?|director(y|ies)|code|script|program|phone|android|inbox|e-?mails?|mails?|whatsapp|slides?|ppt|assignment)\b|\b[\w-]+\.(py|js|ts|jsx|tsx|txt|md|csv|json|pdf|docx?|xlsx|pptx|html|css|java|cpp|c|go|rs|sh)\b")
_COMMAND_VERB_RE = re.compile(r"\b(build|create|make|generate|write|train|run|execute|open|delete|remove|search|find|list|read|check|send|reply|draft|summari[sz]e|explain|review|debug|fix|refactor|research|adb)\b")

from engine.config import LITE_MODE


class LiteEmbedder:
    """
    Torch-free sentence embedder for lite mode: TF-IDF over words, word pairs and
    character 3-5 grams, L2-normalised. Uses ~1 MB of RAM and loads in milliseconds,
    so the router runs on any laptop. Same encode() signature as SentenceTransformer.
    """

    def __init__(self, corpus):
        docs = [self._features(t) for t in corpus]
        df = {}
        for d in docs:
            for f in set(d):
                df[f] = df.get(f, 0) + 1
        n = len(docs)
        self.vocab = {f: i for i, f in enumerate(sorted(df))}
        self.idf = np.zeros(len(self.vocab), dtype=np.float32)
        for f, i in self.vocab.items():
            self.idf[i] = np.log((1 + n) / (1 + df[f])) + 1.0

    @staticmethod
    def _features(text):
        words = re.findall(r"[a-z0-9]+", str(text).lower())
        feats = ["w:" + w for w in words]
        feats += ["b:" + a + "_" + b for a, b in zip(words, words[1:])]
        for w in words:
            p = f"<{w}>"
            for k in (3, 4, 5):
                feats += ["c:" + p[i:i + k] for i in range(max(1, len(p) - k + 1))]
        return feats

    def _vec(self, text):
        v = np.zeros(len(self.vocab), dtype=np.float32)
        counts = {}
        for f in self._features(text):
            i = self.vocab.get(f)
            if i is not None:
                counts[i] = counts.get(i, 0) + 1
        for i, c in counts.items():
            v[i] = (1.0 + np.log(c)) * self.idf[i]
        nrm = float(np.linalg.norm(v))
        return v / nrm if nrm else v

    def encode(self, texts, show_progress_bar=False, normalize_embeddings=True):
        if isinstance(texts, str):
            return self._vec(texts)
        return np.stack([self._vec(t) for t in texts]) if texts else np.zeros((0, len(self.vocab)), np.float32)


def _env_float(name, default):
    try:
        return float(os.environ.get(name, default))
    except (TypeError, ValueError):
        return float(default)


class SemanticRouter:
    # Tunables (override via environment for experiments)
    SBERT_ACCEPT = _env_float("JARVIS_SBERT_ACCEPT", 0.70)   # confident S-BERT match
    SBERT_MARGIN = _env_float("JARVIS_SBERT_MARGIN", 0.04)   # lead over the runner-up class
    SBERT_LAST_RESORT = _env_float("JARVIS_SBERT_FLOOR", 0.40)

    def __init__(self, load_model=True):
        self.model = None
        self.sample_embeddings = {}
        self.initialized = False
        self.embedder = None
        self.last_route = None
        self._llm_checked_at = 0.0
        self._llm_available = False
        if load_model and os.environ.get("JARVIS_DISABLE_SBERT") not in ("1", "true", "True"):
            self._load_sbert()

    # ------------------------------------------------------------------ S-BERT
    def _load_lite(self, reason="lite mode"):
        corpus = [t for samples in INTENT_SAMPLES.values() for t in samples]
        self.model = LiteEmbedder(corpus)
        for intent, samples in INTENT_SAMPLES.items():
            self.sample_embeddings[intent] = self.model.encode(samples)
        # TF-IDF similarities are lower than S-BERT's, so the cut-offs are lower too.
        self.SBERT_ACCEPT = _env_float("JARVIS_LITE_ACCEPT", 0.60)
        self.SBERT_MARGIN = _env_float("JARVIS_LITE_MARGIN", 0.08)
        self.SBERT_LAST_RESORT = _env_float("JARVIS_LITE_FLOOR", 0.30)
        self.embedder = "lite"
        self.initialized = True
        print(f"Lite intent router ready ({reason}; no torch needed).")

    def _load_sbert(self):
        if LITE_MODE and os.environ.get("JARVIS_FORCE_SBERT") not in ("1", "true", "True"):
            return self._load_lite("lite mode")
        try:
            import torch
            torch.set_num_threads(1)
            if os.environ.get("JARVIS_OFFLINE") in ("1", "true", "True"):
                os.environ.setdefault("HF_HUB_OFFLINE", "1")
                os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
            from sentence_transformers import SentenceTransformer
            local_dir = os.environ.get("JARVIS_SBERT_PATH") or os.path.join(
                os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models", "sbert-minilm")
            source = local_dir if os.path.isdir(local_dir) else "all-MiniLM-L6-v2"
            print(f"Loading S-BERT model ({source}) for intent routing...")
            # MiniLM is tiny and fast on CPU. Running it on the Apple GPU (MPS) shares memory
            # with Ollama/Llama 3 and crashes with "MPS ... Insufficient Memory", so default to CPU.
            device = os.environ.get("JARVIS_SBERT_DEVICE", "cpu")
            self.model = SentenceTransformer(source, device=device)
            for intent, samples in INTENT_SAMPLES.items():
                embs = self.model.encode(samples, show_progress_bar=False, normalize_embeddings=True)
                self.sample_embeddings[intent] = np.asarray(embs, dtype=np.float32)
            self.initialized = True
            self.embedder = "sbert"
            print("S-BERT router ready.")
        except Exception as e:
            print(f"S-BERT unavailable ({e.__class__.__name__}); using the lite router instead.")
            self.sample_embeddings = {}
            self._load_lite("S-BERT unavailable")

    def _cosine_similarity(self, a, b):
        norm_a = np.linalg.norm(a)
        norm_b = np.linalg.norm(b)
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return float(np.dot(a, b) / (norm_a * norm_b))

    def get_embedding(self, text):
        if self.initialized and self.model:
            try:
                return self.model.encode(text, show_progress_bar=False, normalize_embeddings=True)
            except Exception as e:
                # Never let an embedding failure kill the command: fall through to Llama 3 / regex.
                print(f"S-BERT encode failed ({e.__class__.__name__}: {str(e)[:120]}); using fallback tiers.")
                return None
        return None

    def sbert_scores(self, query):
        """Returns [(sub_intent, best_score)] sorted high->low, or [] if S-BERT is off."""
        if not self.initialized:
            return []
        q = self.get_embedding(query)
        if q is None:
            return []
        q = np.asarray(q, dtype=np.float32)
        qn = float(np.linalg.norm(q))
        if qn == 0:
            return []
        out = []
        for intent, embs in self.sample_embeddings.items():
            norms = np.linalg.norm(embs, axis=1) * qn
            scores = np.divide(embs @ q, norms, out=np.zeros(len(embs), dtype=np.float32), where=norms != 0)
            out.append((intent, float(scores.max())))
        out.sort(key=lambda t: t[1], reverse=True)
        return out

    def route_intent_via_transformer(self, query):
        """Nearest-sample S-BERT match. Returns (sub_intent, score)."""
        scores = self.sbert_scores(query)
        if not scores:
            return None, 0.0
        return scores[0]

    # ------------------------------------------------------------------ Regex
    # Unambiguous verb/object rules. Used as the regex tier and as a veto on S-BERT.
    PRIORITY_RULES = [
        ("SYSTEM_COMMAND", r'^(run|execute)\s+(\w+\s+){0,1}(command|script)\b'),
        ("DOCUMENT", r'^(create|make|write|generate|prepare)\s+(a\s+|an\s+)?(\w+\s+)?document\s+(on|about|regarding|explaining|for)\b'),
        ("FILE_ACCESS", r'^(search|find|read|view|open|create|write|delete|remove|list|show)\s+(\w+\s+){0,2}(file|files|folder|folders|document|directory)\b'),
        ("ADB_AUTOMATION", r'\badb\b|android debug bridge|android bridge'),
        ("WHATSAPP", r'\bwhatsapp\b'),
        ("WEB_RESEARCH", r'^(search (the )?web|find info|look up|research)\b'),
        ("PRESENTATION", r'\b(ppt|pptx|powerpoint|slides?|slide deck|presentation|deck)\b'),
        ("DOCUMENT", r'\b(word document|word doc|word file)\b|(?<![\w.])docx\b'),
        ("ASSIGNMENT", r'\bassignments?\b(?!\s+(tracker|app|application|manager|management system|portal|system|website|api|dashboard))'),
        ("SAFARI_EMAIL", r'\b(e-?mails?|gmail|outlook|inbox)\b'),
        ("SCAFFOLD_PROJECT", r'^(build|scaffold|create)\s+(a|an)\s+.*\b(app|application|website|dashboard|microservice|pipeline|backend|api|project)\b'),
    ]

    ACTION_PATTERNS = [
        ("FULL_CODING_LIFECYCLE", ["engineer project", "engineering lifecycle", "software lifecycle", "full lifecycle", "6-stage"]),
        ("PLAN_CODING", ["plan coding", "plan code", "analyze requirement", "requirements plan", "pseudocode", "plan task"]),
        ("MODULAR_DESIGN", ["modular design", "design module", "component design", "system design", "decouple"]),
        ("TEST_CODE", ["unit test", "write test", "generate test", "test code", "pytest", "test file", "test edge"]),
        ("REFACTOR_CODE", ["refactor code", "refactor file", "clean code", "clean up code", "remove redundancy"]),
        ("DOCUMENT_CODE", ["document code", "generate doc", "write docstring", "api doc", "document file"]),
        ("EXPLAIN_CODE", ["explain code", "teach code", "teach me", "what does this code", "walk through"]),
        ("REVIEW_CODE", ["review code", "debug code", "fix code", "find bugs", "correct code"]),
        ("IMPROVE_CODE", ["improve code", "optimize code", "make code better", "suggest improvement"]),
        ("ASSIGNMENT", ["assignment", "make assignment", "write assignment", "create assignment"]),
        ("PRESENTATION", ["presentation", "powerpoint", "make ppt", "create ppt", "slides"]),
        ("DOCUMENT", ["word document", " docx", "make document", "create document", "write document"]),
        ("SCAFFOLD_PROJECT", ["build project", "create project", "scaffold", "make project", "make app"]),
        ("WEB_RESEARCH", ["research", "deep dive", "search chrome and explain", "feed data"]),
        ("SAFARI_EMAIL", ["safari email", "safari mail", "check mail", "check email", "inbox", "gmail", "outlook", "mail summary", "email summary", "briefing"]),
        ("WHATSAPP", ["check whatsapp", "read whatsapp", "whatsapp summary", "whatsapp briefing", "whatsapp messages", "summarize whatsapp", "open whatsapp", "whatsapp"]),
        ("ADB_AUTOMATION", ["adb", "android debug bridge", "adb devices", "adb tap", "adb key", "adb input", "adb screenshot", "make call via adb", "call using adb", "sms via adb"]),
        ("SYSTEM_COMMAND", ["run command", "terminal command", "execute command", "pip install"]),
        ("FILE_ACCESS", ["search file", "read file", "create file", "delete file", "list files"]),
    ]

    def priority_rule(self, query):
        q = query.lower().strip()
        for intent, pattern in self.PRIORITY_RULES:
            if re.search(pattern, q):
                return intent
        return None

    def route_intent_fast(self, query):
        """Regex / keyword tier (<0.1 ms). Returns (sub_intent, confidence)."""
        q = query.lower().strip()

        rule = self.priority_rule(q)
        if rule:
            return rule, 0.97

        for intent, samples in INTENT_SAMPLES.items():
            for sample in samples:
                if sample.lower() in q:
                    return intent, 1.0

        for intent, patterns in self.ACTION_PATTERNS:
            if any(p in q for p in patterns):
                return intent, 0.95

        # Generic verbs/fillers carry no intent signal for token overlap.
        stop_words = {"a", "an", "the", "on", "in", "for", "to", "my", "and", "with", "of", "about",
                      "make", "using", "use", "me", "i", "please", "can", "you", "do", "is", "it", "this",
                      "that", "via", "some", "new", "what", "at", "from", "by"}
        q_tokens = set(re.findall(r'\b\w+\b', q)) - stop_words
        best_intent, max_matches = None, 0
        for intent, samples in INTENT_SAMPLES.items():
            for sample in samples:
                s_tokens = set(re.findall(r'\b\w+\b', sample.lower())) - stop_words
                if s_tokens and s_tokens.issubset(q_tokens):
                    return intent, 0.90
                overlap = len(s_tokens & q_tokens)
                if overlap >= 2 and overlap > max_matches:
                    max_matches, best_intent = overlap, intent
        if best_intent and max_matches >= 2:
            return best_intent, 0.70
        return None, 0.0

    # ------------------------------------------------------------------ Llama 3
    def llm_available(self):
        """True when a local Ollama server with at least one model is reachable (cached 30 s)."""
        # Lite mode: the Llama 3 tier is off unless JARVIS_ROUTER_LLM=1 (it costs GBs of RAM and seconds).
        default = "0" if LITE_MODE else "1"
        if os.environ.get("JARVIS_ROUTER_LLM", default) in ("0", "off", "false", "False"):
            return False
        now = time.time()
        if now - self._llm_checked_at < 30:
            return self._llm_available
        self._llm_checked_at = now
        try:
            from engine.claude_engine import get_installed_ollama_models
            self._llm_available = bool(get_installed_ollama_models())
        except Exception:
            self._llm_available = False
        return self._llm_available

    def _pick_router_model(self):
        from engine.claude_engine import get_installed_ollama_models
        models = get_installed_ollama_models()
        # Lite mode reuses the chat model so only one model is ever loaded in memory.
        wanted = os.environ.get("JARVIS_ROUTER_MODEL",
                                os.environ.get("OLLAMA_MODEL", "qwen2.5") if LITE_MODE else "llama3").lower()
        for m in models:
            if wanted in m.lower():
                return m
        for pref in ("llama3", "qwen2.5", "mistral", "phi3"):
            for m in models:
                if pref in m.lower():
                    return m
        return models[0] if models else None

    def route_intent_via_llama(self, query):
        """Asks the local Llama 3 model (via Ollama) to classify. Returns (sub_intent, parameter)."""
        prompt = f"""Classify this desktop-assistant command into exactly one intent.

Command: "{query}"

Intents:
ASSIGNMENT (academic assignment) | PRESENTATION (ppt/slides) | DOCUMENT (word/docx)
SCAFFOLD_PROJECT (build an app/website/model project) | FULL_CODING_LIFECYCLE
EXPLAIN_CODE | REVIEW_CODE | IMPROVE_CODE | PLAN_CODING | MODULAR_DESIGN | TEST_CODE | REFACTOR_CODE | DOCUMENT_CODE
WEB_RESEARCH (research a topic on the web) | FILE_ACCESS (search/read/create/delete/list files)
SYSTEM_COMMAND (run a terminal command) | SAFARI_EMAIL (gmail/outlook in safari, check or reply)
WHATSAPP | ADB_AUTOMATION (android phone via adb) | NONE (general question or chit-chat)

Answer as INTENT: parameter
Examples:
"make a presentation on neural networks" -> PRESENTATION: neural networks
"review code features.py" -> REVIEW_CODE: features.py
"run pip install pandas" -> SYSTEM_COMMAND: pip install pandas
"what is the capital of france" -> NONE:
Answer:"""
        response = None
        try:
            from engine.claude_engine import queryOllama
            model = self._pick_router_model()
            if model:
                response = queryOllama(
                    prompt,
                    system_prompt="You are an intent classifier. Reply with one line: INTENT: parameter.",
                    model=model,
                    num_predict=24,
                    timeout=float(os.environ.get("JARVIS_ROUTER_LLM_TIMEOUT", "3.5")),
                    temperature=0.0,
                )
        except Exception as e:
            print(f"Llama 3 router tier error: {e}")
        if not response:
            # Ollama is busy/slow (e.g. still loading the model): skip the LLM tier for 60 s.
            self._llm_available = False
            self._llm_checked_at = time.time() + 30
        if response:
            match = re.search(rf'\b({_INTENT_NAMES}|NONE)\b\s*:?\s*(.*)', response.strip())
            if match and match.group(1) != "NONE":
                return match.group(1), match.group(2).strip().strip('"')
        return None, None

    # ------------------------------------------------------------------ Cascade
    def route(self, query, use_llm=None):
        """
        Runs the S-BERT -> Llama 3 -> Regex cascade.

        Returns a dict: {intent, intent_class, tier, score, param, latency_ms}
        intent is None when the query should go to the general chatbot.
        """
        t0 = time.perf_counter()
        q = query.lower().strip()
        rule = self.priority_rule(q)
        result = {"intent": None, "intent_class": None, "tier": "none", "score": 0.0, "param": query}

        def done(intent, tier, score, param=None):
            result.update(intent=intent, intent_class=class_of(intent) if intent else None,
                          tier=tier, score=round(float(score), 4), param=param or query)
            result["latency_ms"] = round((time.perf_counter() - t0) * 1000, 2)
            self.last_route = dict(result)
            return result

        # General questions go to the chatbot unless a hard rule claims them.
        if not rule and _QUESTION_RE.match(q) and not _COMMAND_VERB_RE.search(q) and not _ROUTABLE_HINT_RE.search(q):
            return done(None, "chat", 0.0)

        # Tier 1: S-BERT
        scores = self.sbert_scores(q)
        best = scores[0] if scores else (None, 0.0)
        if scores:
            best_class = class_of(best[0])
            runner_up = next((s for i, s in scores[1:] if class_of(i) != best_class), 0.0)
            confident = best[1] >= self.SBERT_ACCEPT and (best[1] - runner_up) >= self.SBERT_MARGIN
            vetoed = rule is not None and class_of(rule) != best_class
            if confident and not vetoed:
                return done(best[0], "sbert", best[1])

        # Tier 2: local Llama 3 (only for ambiguous queries)
        if use_llm is None:
            use_llm = self.llm_available()
        if use_llm:
            intent, param = self.route_intent_via_llama(query)
            if intent:
                return done(intent, "llama3", 0.8, param or query)

        # Tier 3: Regex / keyword rules
        intent, conf = self.route_intent_fast(q)
        if intent and conf >= 0.70:
            return done(intent, "regex", conf)

        # Last resort: weaker S-BERT match beats sending a command to the chatbot.
        if best[0] and best[1] >= self.SBERT_LAST_RESORT:
            # A weak match may only pick a coding tool when the query mentions code or a file.
            if class_of(best[0]) == "CODE_ASSIST" and not _CODE_HINT_RE.search(q):
                return done(None, "none", best[1])
            return done(best[0], "sbert-low", best[1])

        return done(None, "none", best[1])

    # ------------------------------------------------------------------ Execute
    def process_and_execute(self, query):
        """Routes the query and runs the mapped executor. Returns False to fall back to chat."""
        route = self.route(query)
        intent = route["intent"]
        print(f"[ROUTER] '{query}' -> {intent} ({route['intent_class']}) via {route['tier']} "
              f"score={route['score']} in {route.get('latency_ms')} ms")
        _log_route(query, route)
        emb = "Lite" if self.embedder == "lite" else "S-BERT"
        tier_name = {"sbert": emb, "sbert-low": f"{emb} (low)", "llama3": "Llama 3",
                     "regex": "Regex", "chat": "chat", "none": "chat"}.get(route["tier"], route["tier"])
        ui_call("showRouteInfo", f"{route['intent_class'] or 'CHAT'} · {tier_name} · {route.get('latency_ms', 0)} ms")
        if not intent:
            return False
        try:
            execute_intent(intent, query, route.get("param") or query)
            return True
        except Exception as e:
            import traceback
            print(f"Error executing intent {intent}: {e}")
            traceback.print_exc()
            speak(f"Something went wrong while running {intent.replace('_', ' ').lower()}.")
            return True


# ---------------------------------------------------------------------------
#  Executors
# ---------------------------------------------------------------------------

def execute_intent(intent, query, param=None):
    """Runs the function mapped to a routed sub-intent."""
    from engine import claude_engine as ce
    from engine import features as ft
    from engine.command import request_confirmation

    q = query.lower()
    arg = query  # executors parse their own arguments from the full command

    if intent == "ASSIGNMENT":
        ce.makeAssignmentWithClaude(arg)
    elif intent in ("PRESENTATION", "DOCUMENT"):
        ce.generateDocument(arg)
    elif intent == "SCAFFOLD_PROJECT":
        ce.buildProjectWithClaude(arg)
    elif intent == "FULL_CODING_LIFECYCLE":
        ce.executeCodingLifecycle(arg)
    elif intent == "EXPLAIN_CODE":
        ce.explainCode(arg)
    elif intent == "REVIEW_CODE":
        ce.reviewCode(arg)
    elif intent == "IMPROVE_CODE":
        ce.suggestImprovements(arg)
    elif intent == "PLAN_CODING":
        ce.planCodingTask(arg)
    elif intent == "MODULAR_DESIGN":
        ce.designModularArchitecture(arg)
    elif intent == "TEST_CODE":
        ce.generateUnitTests(arg)
    elif intent == "REFACTOR_CODE":
        ce.refactorCode(arg)
    elif intent == "DOCUMENT_CODE":
        ce.documentCode(arg)
    elif intent == "WEB_RESEARCH":
        ce.researchAndExplain(arg)
    elif intent == "FILE_ACCESS":
        if re.search(r'\b(delete|remove|erase|trash)\b', q):
            target = ft.describe_delete_target(arg)
            request_confirmation(f"delete {target}", ft.deleteFileOrFolder, arg)
        elif re.search(r'\b(create|write|make)\b', q):
            ft.createOrWriteFile(arg)
        elif re.search(r'\b(read|view|show content|cat)\b', q):
            ft.readFileContent(arg)
        elif re.search(r'\bopen\b', q) and re.search(r'\b(folder|directory)\b', q):
            ft.openFolderInExplorer(arg)
        elif re.search(r'\b(list|show)\b', q):
            ft.listFilesInFolder(arg)
        else:
            ft.searchFile(arg)
    elif intent == "SYSTEM_COMMAND":
        ft.runTerminalCommandSafely(arg)
    elif intent == "SAFARI_EMAIL":
        from engine.email_engine import analyzeSafariMails
        if re.search(r'\b(reply|draft|compose|write|send)\b', q):
            ui_call("openEmailDraftingUI", "", "", "Type your draft or instruction here...",
                    "outlook" if "outlook" in q else "gmail")
            speak("Opening the email drafting panel.")
        else:
            analyzeSafariMails()
    elif intent == "WHATSAPP":
        from engine.whatsapp_engine import analyzeWhatsApp
        wants_draft = re.search(r'\b(reply|draft|write|compose|send)\b', q)
        wants_read = re.search(r'\b(summary|summari[sz]e|briefing|check|read|scan|any|did)\b', q)
        if wants_draft and not wants_read:
            recipient, body = "", ""
            m = re.search(r'\bto\s+(\w+)\s*(.*)$', q)
            if m:
                recipient, body = m.group(1), m.group(2)
            ui_call("openWhatsAppDraftingUI", recipient, body)
            speak("Opening the WhatsApp drafting panel.")
        else:
            analyzeWhatsApp()
    elif intent == "ADB_AUTOMATION":
        ft.automateADB(arg)
    else:
        raise ValueError(f"No executor for intent {intent}")


# ---------------------------------------------------------------------------
#  Routing log (feeds the results section: tier usage + latency per query)
# ---------------------------------------------------------------------------

_log_lock = threading.Lock()


def _log_route(query, route):
    if os.environ.get("JARVIS_ROUTE_LOG") in ("0", "off", "false"):
        return
    try:
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        path = os.path.join(root, "docs", "route_log.jsonl")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        entry = {"ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "query": query, **route}
        with _log_lock, open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
    except Exception:
        pass


_shared_router = None
_router_lock = threading.Lock()


def get_semantic_router():
    global _shared_router
    if _shared_router is None:
        with _router_lock:
            if _shared_router is None:
                _shared_router = SemanticRouter()
    return _shared_router


def warm_up_router_async():
    """Loads S-BERT and pre-loads the local Llama 3 model in the background so the first command isn't slow."""
    def _warm():
        r = get_semantic_router()
        if LITE_MODE:
            return  # models load on first use instead of filling RAM at startup
        try:
            if r.llm_available():
                from engine.claude_engine import queryOllama
                model = r._pick_router_model()
                if model:
                    queryOllama("ok", model=model, num_predict=1, timeout=60, temperature=0.0)
                    print(f"Router LLM {model} warmed up.")
        except Exception as e:
            print(f"Router LLM warm-up skipped: {e}")
    threading.Thread(target=_warm, daemon=True).start()
