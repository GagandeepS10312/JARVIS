import os
import re
import numpy as np
from engine.command import speak

# We define pre-defined intents and their sample utterances for semantic matching
INTENT_SAMPLES = {
    "ASSIGNMENT": [
        "make an assignment on deep learning",
        "write an assignment about transformers",
        "create assignment on neural networks",
        "generate assignment on machine learning",
        "write a report on artificial intelligence"
    ],
    "PRESENTATION": [
        "make a presentation on transformers",
        "create a ppt for machine learning",
        "make slides about deep learning",
        "generate a powerpoint presentation on neural networks",
        "create ppt slides explaining transformers"
    ],
    "SCAFFOLD_PROJECT": [
        "build a machine learning project",
        "create a deep learning model using pytorch",
        "make a website for a shop",
        "scaffold a python project",
        "write a python flask application",
        "build a node express API",
        "create a transformer model project"
    ],
    "EXPLAIN_CODE": [
        "explain code main.py",
        "teach me what this code does",
        "walk me through features.py",
        "explain this python file",
        "what does this code do"
    ],
    "REVIEW_CODE": [
        "review my code file",
        "debug script.py",
        "fix bugs in my code",
        "correct code main.py",
        "check my file for errors"
    ],
    "IMPROVE_CODE": [
        "improve code quality",
        "optimize main.py",
        "suggest improvements for features.py",
        "refactor my python script",
        "make this code faster"
    ],
    "WEB_RESEARCH": [
        "research reinforcement learning",
        "search chrome and explain LLMs",
        "deep dive into quantum computing",
        "feed data on latest AI models",
        "tell me about transformers from web research"
    ],
    "FILE_ACCESS": [
        "search file dataset.csv",
        "read file config.json",
        "create file script.py",
        "delete file temp.txt",
        "list files in folder Desktop"
    ],
    "SYSTEM_COMMAND": [
        "run command pip install numpy",
        "execute terminal command ls -la",
        "run shell command restart",
        "execute command in terminal"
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
        "compose email in safari"
    ]
}

class SemanticRouter:
    def __init__(self):
        self.model = None
        self.sample_embeddings = {}
        self.initialized = False
        
        # Try loading transformer model locally for contextual embeddings
        try:
            from sentence_transformers import SentenceTransformer
            print("Loading local Transformer model (all-MiniLM-L6-v2) for contextual embeddings...")
            self.model = SentenceTransformer('all-MiniLM-L6-v2')
            self.initialized = True
            print("Transformer embedding model loaded successfully!")
        except ImportError:
            print("sentence-transformers/torch package not found. Falling back to local Llama 3 semantic router.")
            
    def _cosine_similarity(self, a, b):
        return np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b))
        
    def get_embedding(self, text):
        """Generates a contextual embedding vector using the local Transformer model."""
        if self.initialized and self.model:
            return self.model.encode(text)
        return None

    def route_intent_via_transformer(self, query):
        """Uses local transformer embeddings to match query to nearest intent."""
        if not self.initialized:
            return None, 0.0
            
        query_emb = self.get_embedding(query)
        if query_emb is None:
            return None, 0.0
            
        best_intent = None
        best_score = -1.0
        
        for intent, samples in INTENT_SAMPLES.items():
            for sample in samples:
                # Compute sample embedding
                sample_emb = self.get_embedding(sample)
                similarity = self._cosine_similarity(query_emb, sample_emb)
                if similarity > best_score:
                    best_score = similarity
                    best_intent = intent
                    
        return best_intent, float(best_score)

    def route_intent_via_llama(self, query):
        """Fallback: Queries local Llama 3 (transformer architecture) to classify intent contextually."""
        from engine.claude_engine import queryClaude
        
        prompt = f"""
Identify the user's intent for the command: "{query}"

Available Intents:
- ASSIGNMENT: Make/write/create academic assignments on a topic.
- PRESENTATION: Create PPT/PowerPoint/slides/presentations.
- SCAFFOLD_PROJECT: Build/scaffold code projects, websites, apps (ML, DL, LLM, Web, Python, Node, C++).
- EXPLAIN_CODE: Explain code, teach code, walk through a file.
- REVIEW_CODE: Review, debug, check, or fix code for bugs.
- IMPROVE_CODE: Suggest improvements, refactor, optimize code.
- WEB_RESEARCH: Research a topic, search and explain, feed data.
- FILE_ACCESS: Search, read, write, create, or delete local files/folders.
- SYSTEM_COMMAND: Execute shell/terminal commands.
- SAFARI_EMAIL: Analyze Outlook and Gmail in Safari, check safari emails, or reply/draft email replies.

Return ONLY one of the intent names above, followed by a colon and the extracted parameter (topic, filename, or command description). Do not include explanation.
Examples:
"make a presentation on neural networks" -> PRESENTATION: neural networks
"explain code main.py" -> EXPLAIN_CODE: main.py
"review code features.py" -> REVIEW_CODE: features.py
"build a website for an ecommerce store" -> SCAFFOLD_PROJECT: website for an ecommerce store
"research reinforcement learning" -> WEB_RESEARCH: reinforcement learning
"run pip install pandas" -> SYSTEM_COMMAND: pip install pandas
"check my outlook emails in safari" -> SAFARI_EMAIL: check safari emails
"reply to the email from Ayush" -> SAFARI_EMAIL: reply to the email from Ayush

Intents classification:
"""
        response = queryClaude(prompt, system_prompt="You are an intent classification routing engine. Return only the intent name and parameters.")
        if response:
            clean_resp = response.strip()
            match = re.search(r'(ASSIGNMENT|PRESENTATION|SCAFFOLD_PROJECT|EXPLAIN_CODE|REVIEW_CODE|IMPROVE_CODE|WEB_RESEARCH|FILE_ACCESS|SYSTEM_COMMAND|SAFARI_EMAIL):\s*(.*)', clean_resp)
            if match:
                return match.group(1), match.group(2).strip()
        return None, None

    def process_and_execute(self, query):
        """Processes the query, finds semantic match, and triggers exact function."""
        print(f"\n--- SEMANTIC INTENT ROUTER ---")
        print(f"User Input: {query}")
        
        intent = None
        extracted_param = ""
        
        # 1. Try Transformer Embeddings Matcher first
        if self.initialized:
            matched_intent, score = self.route_intent_via_transformer(query)
            print(f"Transformer similarity score: {score:.4f} for intent: {matched_intent}")
            if matched_intent and score > 0.45:
                intent = matched_intent
                # Extract parameters using regex or query
                extracted_param = query
                
        # 2. Fall back to local Llama 3 contextual matcher
        if not intent:
            print("Using local Llama 3 contextual transformer matcher...")
            intent, extracted_param = self.route_intent_via_llama(query)
            print(f"Llama 3 classified intent: {intent} (Parameters: {extracted_param})")
            
        if not intent:
            print("Routing to general chatbot fallback.")
            return False # Fallback to default chatbot
            
        # Execute the exact mapped function
        from engine.claude_engine import (
            makeAssignmentWithClaude,
            generateDocument,
            buildProjectWithClaude,
            explainCode,
            reviewCode,
            suggestImprovements,
            researchAndExplain
        )
        from engine.features import (
            searchFile,
            readFileContent,
            createOrWriteFile,
            deleteFileOrFolder,
            listFilesInFolder,
            executeTerminalCommand
        )
        from engine.email_engine import (
            analyzeSafariMails
        )
        
        speak(f"Semantic match found: {intent.replace('_', ' ').title()}")
        
        try:
            if intent == "ASSIGNMENT":
                makeAssignmentWithClaude(extracted_param or query)
            elif intent == "PRESENTATION":
                generateDocument(extracted_param or query)
            elif intent == "SCAFFOLD_PROJECT":
                buildProjectWithClaude(extracted_param or query)
            elif intent == "EXPLAIN_CODE":
                explainCode(extracted_param or query)
            elif intent == "REVIEW_CODE":
                reviewCode(extracted_param or query)
            elif intent == "IMPROVE_CODE":
                suggestImprovements(extracted_param or query)
            elif intent == "WEB_RESEARCH":
                researchAndExplain(extracted_param or query)
            elif intent == "FILE_ACCESS":
                if "search" in query or "find" in query:
                    searchFile(extracted_param or query)
                elif "read" in query or "view" in query or "show" in query:
                    readFileContent(extracted_param or query)
                elif "create" in query or "write" in query:
                    createOrWriteFile(extracted_param or query)
                elif "delete" in query or "remove" in query:
                    deleteFileOrFolder(extracted_param or query)
                else:
                    listFilesInFolder(extracted_param or query)
            elif intent == "SYSTEM_COMMAND":
                executeTerminalCommand(extracted_param or query)
            elif intent == "SAFARI_EMAIL":
                if any(kw in query for kw in ["reply", "draft", "compose", "edit"]):
                    # Trigger drafting window in Jarvis UI
                    eel.openEmailDraftingUI("", "", "Type your draft or instruction here...", "gmail")
                else:
                    analyzeSafariMails()
            return True
        except Exception as e:
            print(f"Error executing semantic intent: {e}")
            return False
