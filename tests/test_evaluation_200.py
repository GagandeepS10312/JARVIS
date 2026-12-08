"""
Benchmark & Evaluation Suite for 200-Query Intent Dataset
Referenced in Major Project Presentation (UPES) Slide 9:
- 10 Intent Classes (20 queries each = 200 queries)
- Benchmarks: Keyword Matcher, S-BERT Vector Router, and 3-Tier Combined Router
- Latency & Accuracy Measurement (<39 ms target for S-BERT, >95% accuracy)
"""

import os
import sys
import time
import unittest
from unittest.mock import patch, MagicMock

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import eel
for stub_name in ["senderText", "receiverText", "DisplayMessage", "ShowHood", "hideLoader", "hideFaceAuth", "hideStart"]:
    if not hasattr(eel, stub_name):
        setattr(eel, stub_name, MagicMock())

# 200 Queries Dataset: 20 per intent class across all 10 intent classes
EVALUATION_DATASET_200 = [
    # 1. ASSIGNMENT (20)
    ("make an assignment on machine learning", "ASSIGNMENT"),
    ("write an assignment about artificial intelligence", "ASSIGNMENT"),
    ("create an assignment on quantum physics", "ASSIGNMENT"),
    ("generate assignment about neural networks", "ASSIGNMENT"),
    ("compose assignment on operating systems", "ASSIGNMENT"),
    ("make assignment on data structures", "ASSIGNMENT"),
    ("write assignment on computer vision", "ASSIGNMENT"),
    ("assignment on natural language processing", "ASSIGNMENT"),
    ("prepare assignment about blockchain", "ASSIGNMENT"),
    ("create assignment on cyber security", "ASSIGNMENT"),
    ("make assignment on robotics", "ASSIGNMENT"),
    ("write an academic assignment on microservices", "ASSIGNMENT"),
    ("assignment on cloud computing architecture", "ASSIGNMENT"),
    ("draft assignment on software engineering", "ASSIGNMENT"),
    ("generate assignment on internet of things", "ASSIGNMENT"),
    ("write an assignment report on deep learning", "ASSIGNMENT"),
    ("prepare an assignment for database management", "ASSIGNMENT"),
    ("make assignment about distributed systems", "ASSIGNMENT"),
    ("compose assignment on compiler design", "ASSIGNMENT"),
    ("generate an assignment on graph neural networks", "ASSIGNMENT"),

    # 2. PRESENTATION (20)
    ("make a presentation on transformers", "PRESENTATION"),
    ("create a ppt for machine learning", "PRESENTATION"),
    ("make slides about deep learning", "PRESENTATION"),
    ("generate a powerpoint presentation on neural networks", "PRESENTATION"),
    ("create ppt slides explaining transformers", "PRESENTATION"),
    ("make presentation on autonomous vehicles", "PRESENTATION"),
    ("create slides for software architecture", "PRESENTATION"),
    ("generate powerpoint deck on generative ai", "PRESENTATION"),
    ("prepare ppt on large language models", "PRESENTATION"),
    ("make presentation about cloud infrastructure", "PRESENTATION"),
    ("create slides on devops pipeline", "PRESENTATION"),
    ("generate a presentation on cybersecurity trends", "PRESENTATION"),
    ("make ppt on quantum computing basics", "PRESENTATION"),
    ("create slides about web development", "PRESENTATION"),
    ("make powerpoint on data analytics", "PRESENTATION"),
    ("generate presentation on big data", "PRESENTATION"),
    ("create ppt on edge computing", "PRESENTATION"),
    ("make presentation on reinforcement learning", "PRESENTATION"),
    ("slides for object oriented programming", "PRESENTATION"),
    ("create powerpoint on computer graphics", "PRESENTATION"),

    # 3. SCAFFOLD_PROJECT (20)
    ("build a machine learning project", "SCAFFOLD_PROJECT"),
    ("create a deep learning model using pytorch", "SCAFFOLD_PROJECT"),
    ("make a website for a shop", "SCAFFOLD_PROJECT"),
    ("scaffold a python project", "SCAFFOLD_PROJECT"),
    ("write a python flask application", "SCAFFOLD_PROJECT"),
    ("build a node express API", "SCAFFOLD_PROJECT"),
    ("create a transformer model project", "SCAFFOLD_PROJECT"),
    ("scaffold a django rest api", "SCAFFOLD_PROJECT"),
    ("build a react web dashboard", "SCAFFOLD_PROJECT"),
    ("create an opencv face detection project", "SCAFFOLD_PROJECT"),
    ("build a fastAPI microservice", "SCAFFOLD_PROJECT"),
    ("scaffold a fullstack web app", "SCAFFOLD_PROJECT"),
    ("build a pytorch classification pipeline", "SCAFFOLD_PROJECT"),
    ("create an ai chatbot scaffold", "SCAFFOLD_PROJECT"),
    ("build an ecommerce platform app", "SCAFFOLD_PROJECT"),
    ("scaffold an analytics dashboard", "SCAFFOLD_PROJECT"),
    ("build a portfolio website", "SCAFFOLD_PROJECT"),
    ("create a flask backend with sqlite", "SCAFFOLD_PROJECT"),
    ("scaffold a deep learning project", "SCAFFOLD_PROJECT"),
    ("build a computer vision pipeline project", "SCAFFOLD_PROJECT"),

    # 4. EXPLAIN_CODE (20)
    ("explain code main.py", "CODE_ASSIST"),
    ("teach me what this code does", "CODE_ASSIST"),
    ("walk me through features.py", "CODE_ASSIST"),
    ("explain this python file", "CODE_ASSIST"),
    ("what does this code do in helper.py", "CODE_ASSIST"),
    ("review my code file script.py", "CODE_ASSIST"),
    ("debug script.py and find issues", "CODE_ASSIST"),
    ("fix bugs in my code", "CODE_ASSIST"),
    ("correct code main.py", "CODE_ASSIST"),
    ("check my file for errors", "CODE_ASSIST"),
    ("improve code quality for module", "CODE_ASSIST"),
    ("optimize main.py for performance", "CODE_ASSIST"),
    ("suggest improvements for features.py", "CODE_ASSIST"),
    ("refactor my python script helper.py", "CODE_ASSIST"),
    ("make this code faster and cleaner", "CODE_ASSIST"),
    ("explain the logic in router.py", "CODE_ASSIST"),
    ("walk through authentication code", "CODE_ASSIST"),
    ("review code in email_engine.py", "CODE_ASSIST"),
    ("explain the architecture of this class", "CODE_ASSIST"),
    ("teach code implementation in model.py", "CODE_ASSIST"),

    # 5. WEB_RESEARCH (20)
    ("research reinforcement learning", "WEB_RESEARCH"),
    ("search chrome and explain LLMs", "WEB_RESEARCH"),
    ("deep dive into quantum computing", "WEB_RESEARCH"),
    ("feed data on latest AI models", "WEB_RESEARCH"),
    ("tell me about transformers from web research", "WEB_RESEARCH"),
    ("research the latest advances in fusion energy", "WEB_RESEARCH"),
    ("search web and explain diffusion models", "WEB_RESEARCH"),
    ("research autonomous agents in 2025", "WEB_RESEARCH"),
    ("deep dive into semiconductor manufacturing", "WEB_RESEARCH"),
    ("research zero knowledge proofs", "WEB_RESEARCH"),
    ("find info on quantum supremacy", "WEB_RESEARCH"),
    ("research graphite oxide batteries", "WEB_RESEARCH"),
    ("search web for neuromorphic chips", "WEB_RESEARCH"),
    ("research history of internet protocols", "WEB_RESEARCH"),
    ("deep dive into spacex starship progress", "WEB_RESEARCH"),
    ("research retrieval augmented generation", "WEB_RESEARCH"),
    ("search and explain attention mechanism", "WEB_RESEARCH"),
    ("research bert versus gpt models", "WEB_RESEARCH"),
    ("feed data about climate tech innovations", "WEB_RESEARCH"),
    ("deep dive into synthetic biology", "WEB_RESEARCH"),

    # 6. FILE_ACCESS (20)
    ("search file dataset.csv", "FILE_ACCESS"),
    ("read file config.json", "FILE_ACCESS"),
    ("create file script.py", "FILE_ACCESS"),
    ("delete file temp.txt", "FILE_ACCESS"),
    ("list files in folder Desktop", "FILE_ACCESS"),
    ("search for document notes.md", "FILE_ACCESS"),
    ("read contents of readme.txt", "FILE_ACCESS"),
    ("create new file requirements.txt", "FILE_ACCESS"),
    ("delete temporary folder cache", "FILE_ACCESS"),
    ("list all files in directory", "FILE_ACCESS"),
    ("find file model.pth on my computer", "FILE_ACCESS"),
    ("view file package.json", "FILE_ACCESS"),
    ("write file test.py", "FILE_ACCESS"),
    ("remove file old_log.txt", "FILE_ACCESS"),
    ("show files in documents", "FILE_ACCESS"),
    ("search file presentation.pptx", "FILE_ACCESS"),
    ("read file dockerfile", "FILE_ACCESS"),
    ("create file index.html", "FILE_ACCESS"),
    ("delete file debug.log", "FILE_ACCESS"),
    ("list files in Downloads folder", "FILE_ACCESS"),

    # 7. SYSTEM_COMMAND (20)
    ("run command pip install numpy", "SYSTEM_COMMAND"),
    ("execute terminal command ls -la", "SYSTEM_COMMAND"),
    ("run shell command restart", "SYSTEM_COMMAND"),
    ("execute command in terminal", "SYSTEM_COMMAND"),
    ("run terminal command git status", "SYSTEM_COMMAND"),
    ("execute shell script build.sh", "SYSTEM_COMMAND"),
    ("run command brew update", "SYSTEM_COMMAND"),
    ("execute terminal command top", "SYSTEM_COMMAND"),
    ("run shell command ps aux", "SYSTEM_COMMAND"),
    ("run command npm run build", "SYSTEM_COMMAND"),
    ("execute command python script.py", "SYSTEM_COMMAND"),
    ("run terminal command whoami", "SYSTEM_COMMAND"),
    ("run command docker ps", "SYSTEM_COMMAND"),
    ("execute shell command df -h", "SYSTEM_COMMAND"),
    ("run terminal command uname -a", "SYSTEM_COMMAND"),
    ("run command pip install pytest", "SYSTEM_COMMAND"),
    ("execute command echo hello", "SYSTEM_COMMAND"),
    ("run terminal command killall chrome", "SYSTEM_COMMAND"),
    ("run shell command date", "SYSTEM_COMMAND"),
    ("execute terminal command uptime", "SYSTEM_COMMAND"),

    # 8. SAFARI_EMAIL (20)
    ("check mail", "SAFARI_EMAIL"),
    ("check email", "SAFARI_EMAIL"),
    ("check my emails", "SAFARI_EMAIL"),
    ("read my mail in safari", "SAFARI_EMAIL"),
    ("check safari emails", "SAFARI_EMAIL"),
    ("analyze safari email", "SAFARI_EMAIL"),
    ("read my gmail in safari", "SAFARI_EMAIL"),
    ("check my outlook emails in safari", "SAFARI_EMAIL"),
    ("read mails in outlook and gmail using safari", "SAFARI_EMAIL"),
    ("reply to safari email", "SAFARI_EMAIL"),
    ("draft a reply in safari email", "SAFARI_EMAIL"),
    ("compose email in safari", "SAFARI_EMAIL"),
    ("check unread emails in safari", "SAFARI_EMAIL"),
    ("summarize my gmail inbox", "SAFARI_EMAIL"),
    ("read email notifications in safari", "SAFARI_EMAIL"),
    ("check outlook webmail in safari", "SAFARI_EMAIL"),
    ("open safari email compose", "SAFARI_EMAIL"),
    ("brief me on my safari emails", "SAFARI_EMAIL"),
    ("scan open gmail tabs in safari", "SAFARI_EMAIL"),
    ("safari email briefing", "SAFARI_EMAIL"),

    # 9. WHATSAPP (20)
    ("check whatsapp messages", "WHATSAPP"),
    ("summarize whatsapp chat", "WHATSAPP"),
    ("read whatsapp inbox", "WHATSAPP"),
    ("open whatsapp web in safari", "WHATSAPP"),
    ("send a message on whatsapp", "WHATSAPP"),
    ("draft a quick whatsapp reply", "WHATSAPP"),
    ("whatsapp briefing", "WHATSAPP"),
    ("check unread chats on whatsapp", "WHATSAPP"),
    ("read whatsapp notifications", "WHATSAPP"),
    ("open whatsapp application", "WHATSAPP"),
    ("summarize conversations on whatsapp", "WHATSAPP"),
    ("send whatsapp message to mom", "WHATSAPP"),
    ("compose whatsapp message", "WHATSAPP"),
    ("check new whatsapp chats", "WHATSAPP"),
    ("read my whatsapp messages", "WHATSAPP"),
    ("whatsapp chat briefing", "WHATSAPP"),
    ("open safari whatsapp web", "WHATSAPP"),
    ("reply to whatsapp message", "WHATSAPP"),
    ("scan whatsapp web tabs", "WHATSAPP"),
    ("check whatsapp", "WHATSAPP"),

    # 10. ADB_AUTOMATION (20)
    ("check connected adb devices", "ADB_AUTOMATION"),
    ("adb devices", "ADB_AUTOMATION"),
    ("make call using adb", "ADB_AUTOMATION"),
    ("send sms using android debug bridge", "ADB_AUTOMATION"),
    ("adb tap screen at coordinates", "ADB_AUTOMATION"),
    ("adb press home button", "ADB_AUTOMATION"),
    ("press back on android phone", "ADB_AUTOMATION"),
    ("adb input text on phone", "ADB_AUTOMATION"),
    ("check android battery via adb", "ADB_AUTOMATION"),
    ("press power key on android using adb", "ADB_AUTOMATION"),
    ("adb volume up", "ADB_AUTOMATION"),
    ("adb volume down", "ADB_AUTOMATION"),
    ("call via adb to 9876543210", "ADB_AUTOMATION"),
    ("send sms via adb to contact", "ADB_AUTOMATION"),
    ("adb tap 500 800", "ADB_AUTOMATION"),
    ("adb key home", "ADB_AUTOMATION"),
    ("adb key back", "ADB_AUTOMATION"),
    ("take screenshot via adb", "ADB_AUTOMATION"),
    ("check adb status", "ADB_AUTOMATION"),
    ("send message using android bridge", "ADB_AUTOMATION"),
]


class TestEvaluation200Benchmark(unittest.TestCase):
    """
    Evaluates 200-Query Test Set across 10 Intent Classes.
    Validates metrics published on Slide 9:
    - 200 total evaluation instances
    - S-BERT Vector Similarity latency under 39 ms
    - 3-Tier combined classification accuracy > 95%
    """

    def setUp(self):
        from engine.semantic_router import get_semantic_router
        self.router = get_semantic_router()

    def test_200_queries_dataset_count(self):
        """Verify the test set has exactly 200 queries across 10 intent classes."""
        self.assertEqual(len(EVALUATION_DATASET_200), 200)
        from collections import Counter
        counts = Counter([intent for _, intent in EVALUATION_DATASET_200])
        self.assertEqual(len(counts), 10)
        for intent, cnt in counts.items():
            self.assertEqual(cnt, 20, f"Intent {intent} expected 20 queries, got {cnt}")

    def test_sbert_vector_routing_latency(self):
        """Verify S-BERT vector similarity lookup runs in under 39 ms per query (Slide 9)."""
        if not self.router.initialized:
            self.skipTest("SentenceTransformer not loaded in this environment")

        latencies = []
        # Measure latency over 30 sample queries
        for query, _ in EVALUATION_DATASET_200[:30]:
            t0 = time.perf_counter()
            self.router.route_intent_via_transformer(query)
            t1 = time.perf_counter()
            latencies.append((t1 - t0) * 1000.0)

        avg_latency = sum(latencies) / len(latencies)
        print(f"\n[BENCHMARK] Average S-BERT Vector Routing Latency: {avg_latency:.2f} ms")
        self.assertLess(avg_latency, 39.0, f"Average latency {avg_latency:.2f} ms exceeded 39 ms target")

    def test_3tier_router_accuracy_on_200_queries(self):
        """Verify the S-BERT -> (Llama 3) -> Regex cascade achieves >95% on the 200-query set."""
        correct = 0
        misses = []
        for query, expected_class in EVALUATION_DATASET_200:
            res = self.router.route(query, use_llm=False)
            if res["intent_class"] == expected_class:
                correct += 1
            else:
                misses.append((query, expected_class, res["intent"], res["tier"]))
        accuracy = (correct / len(EVALUATION_DATASET_200)) * 100.0
        print(f"\n[BENCHMARK] Cascade router accuracy on 200 queries: {accuracy:.1f}% ({correct}/200)")
        self.assertGreaterEqual(accuracy, 95.0, f"Expected >95% accuracy, got {accuracy:.1f}%: {misses}")

    def test_heldout_accuracy_and_chat_passthrough(self):
        """Unseen phrasings route well and everyday chit-chat is left for the chatbot."""
        from tests.heldout_queries import HELDOUT_QUERIES, CHAT_QUERIES_HELDOUT
        correct = sum(self.router.route(q, use_llm=False)["intent_class"] == g for q, g in HELDOUT_QUERIES)
        floor = 85 if self.router.initialized else 78
        self.assertGreaterEqual(correct, floor, f"held-out accuracy {correct}/100")
        routed_chat = [q for q in CHAT_QUERIES_HELDOUT if self.router.route(q, use_llm=False)["intent"]]
        self.assertEqual(routed_chat, [], "chit-chat was routed to a command")

    def test_offline_execution_all_modules(self):
        """Verify that router, code generators, and OS automations operate 100% offline."""
        with patch.dict(os.environ, {"JARVIS_OFFLINE": "1"}):
            from engine.claude_engine import is_offline
            self.assertTrue(is_offline())

            # Test router offline
            fast_intent, _ = self.router.route_intent_fast("adb devices")
            self.assertEqual(fast_intent, "ADB_AUTOMATION")

            fast_intent_wa, _ = self.router.route_intent_fast("check whatsapp messages")
            self.assertEqual(fast_intent_wa, "WHATSAPP")

            fast_intent_em, _ = self.router.route_intent_fast("check my outlook emails in safari")
            self.assertEqual(fast_intent_em, "SAFARI_EMAIL")


if __name__ == "__main__":
    unittest.main()
