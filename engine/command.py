import pyttsx3
import speech_recognition as sr
import eel
import time
def speak(text):
    text = str(text)
    print(f"SPEAK: {text}")
    import platform
    if platform.system() == 'Windows':
        engine = pyttsx3.init('sapi5')
    else:
        engine = pyttsx3.init()
    voices = engine.getProperty('voices') 
    engine.setProperty('voice', voices[0].id)
    engine.setProperty('rate', 174)
    try:
        eel.DisplayMessage(text)
    except Exception:
        pass

    engine.say(text)

    try:
        eel.receiverText(text)
    except Exception:
        pass

    engine.runAndWait()
    print(f"SPEAK DONE: {text}")


def takecommand():

    r = sr.Recognizer()

    try:
        with sr.Microphone() as source:
            print('listening....')
            eel.DisplayMessage('listening....')
            r.pause_threshold = 1
            r.adjust_for_ambient_noise(source)
            
            audio = r.listen(source, 10, 6)
    except Exception as e:
        print(f"Microphone error (is PyAudio installed?): {e}")
        eel.DisplayMessage("Microphone unavailable")
        time.sleep(2)
        return ""

    try:
        print('recognizing')
        eel.DisplayMessage('recognizing....')
        query = r.recognize_google(audio, language='en-in')
        print(f"user said: {query}")
        eel.DisplayMessage(query)
        time.sleep(2)
       
    except Exception as e:
        return ""
    
    return query.lower()

@eel.expose
def allCommands(message=1):

    if message == 1:
        query = takecommand()
        if query == "":
            speak("Microphone is unavailable. Please type your command in the chat box.")
            eel.ShowHood()
            return
        print(query)
        eel.senderText(query)
    else:
        query = message
        eel.senderText(query)
    
    query = query.lower().strip()
    # Normalize speech recognition typos
    for typo in ['opem', 'opn', 'opne', 'oppen']:
        if typo in query:
            query = query.replace(typo, 'open')

    try:
        print(f"DEBUG: query='{query}', type={type(query)}")
        
        # --- SEMANTIC INTENT ROUTER (Contextual Embeddings & Llama 3) ---
        from engine.semantic_router import SemanticRouter
        router = SemanticRouter()
        if router.process_and_execute(query):
            eel.ShowHood()
            return
            
        # --- CLAUDE ASSIGNMENT & PROJECT ENGINE (Fallback) ---
        if "assignment" in query or "make assignment" in query or "create assignment" in query or "write assignment" in query:
            from engine.claude_engine import makeAssignmentWithClaude
            makeAssignmentWithClaude(query)

        elif any(kw in query for kw in ['word document', 'word doc', 'docx', 'make document', 'create document', 'write document',
                                         'presentation', 'ppt', 'pptx', 'powerpoint', 'make ppt', 'create ppt']):
            from engine.claude_engine import generateDocument
            generateDocument(query)

        # --- CODE REVIEW, TEACHING & IMPROVEMENT ---
        elif any(kw in query for kw in ['explain code', 'teach me', 'teach code', 'what does this code',
                                         'how does this code', 'explain this', 'understand code',
                                         'explain file', 'teach file', 'walk me through']):
            from engine.claude_engine import explainCode
            explainCode(query)

        elif any(kw in query for kw in ['review code', 'debug code', 'fix code', 'correct code',
                                         'check code', 'find bugs', 'review file', 'debug file',
                                         'fix my code', 'correct my code']):
            from engine.claude_engine import reviewCode
            reviewCode(query)

        elif any(kw in query for kw in ['improve code', 'optimize code', 'suggest improvements',
                                         'make code better', 'improve file', 'optimize file',
                                         'refactor code', 'clean code']):
            from engine.claude_engine import suggestImprovements
            suggestImprovements(query)

        # --- LIVE WEB RESEARCH ---
        elif any(kw in query for kw in ['research', 'feed data', 'search and explain',
                                         'search chrome', 'web research', 'find and explain',
                                         'look up', 'learn about', 'deep dive']):
            from engine.claude_engine import researchAndExplain
            researchAndExplain(query)

        # --- ML/DL/LLM/TRANSFORMER PROJECT BUILDING ---
        elif any(kw in query for kw in ['build project', 'create project', 'generate project', 'build app',
                                         'claude project', 'make project', 'make me a project', 'make app',
                                         'write code', 'generate code', 'code for', 'build me',
                                         'make a website', 'make website', 'build website',
                                         'make a program', 'write a program', 'write program',
                                         'machine learning', 'ml model', 'ml project',
                                         'deep learning', 'dl model', 'dl project',
                                         'neural network', 'cnn', 'rnn', 'lstm',
                                         'transformer', 'bert', 'gpt model',
                                         'llm', 'large language model', 'chatbot project',
                                         'nlp project', 'computer vision', 'object detection',
                                         'build a model', 'train a model', 'create a model',
                                         'pytorch project', 'tensorflow project',
                                         'huggingface', 'langchain', 'rag project']):
            from engine.claude_engine import buildProjectWithClaude
            buildProjectWithClaude(query)

        # --- SAFARI EMAIL INTEGRATION (Fallback keyword check) ---
        elif any(kw in query for kw in [
            'check mail', 'check email', 'check mails', 'check emails', 'check my mail', 'check my email',
            'read mail', 'read email', 'read mails', 'read emails', 'open mail', 'open email',
            'safari email', 'safari mail', 'check gmail', 'check outlook', 'analyze outlook', 'analyze gmail',
            'analyze email', 'analyze mails', 'scan email', 'scan mail', 'email briefing', 'email summary',
            'reply safari', 'edit safari', 'compose safari', 'reply email', 'reply mail'
        ]):
            if any(kw in query for kw in ['reply', 'draft', 'compose', 'edit']):
                eel.openEmailDraftingUI("", "", "Type your draft or instruction here...", "gmail")
            else:
                from engine.email_engine import analyzeSafariMails
                analyzeSafariMails()

        # --- CHROME INTEGRATION ---
        elif "chrome" in query or "open google chrome" in query:
            from engine.features import openChromeBrowser, chromeSearch
            if "search" in query:
                chromeSearch(query)
            else:
                openChromeBrowser(query)

        elif "run command" in query or "execute command" in query or "terminal command" in query or "run terminal" in query or "run shell" in query:
            from engine.features import executeTerminalCommand
            executeTerminalCommand(query)

        # --- FILE ACCESS & MANAGEMENT ---
        elif "search file" in query or "find file" in query or "search for file" in query:
            from engine.features import searchFile
            searchFile(query)

        elif "read file" in query or "show file content" in query or "view file" in query:
            from engine.features import readFileContent
            readFileContent(query)

        elif "create file" in query or "write file" in query or "make file" in query:
            from engine.features import createOrWriteFile
            createOrWriteFile(query)

        elif "delete file" in query or "remove file" in query or "delete folder" in query:
            from engine.features import deleteFileOrFolder
            deleteFileOrFolder(query)

        elif "list files" in query or "show files" in query:
            from engine.features import listFilesInFolder
            listFilesInFolder(query)

        elif "open folder" in query or "show folder" in query:
            from engine.features import openFolderInExplorer
            openFolderInExplorer(query)

        # --- EXISTING & ENHANCED ROUTING ---
        elif "open" in query:
            from engine.features import openCommand
            openCommand(query)

        elif "on youtube" in query:
            from engine.features import PlayYoutube
            PlayYoutube(query)
        
        elif "send message" in query or "phone call" in query or "video call" in query:
            from engine.features import findContact, whatsApp, makeCall, sendMessage
            contact_no, name = findContact(query)
            if(contact_no != 0):
                speak("Which mode you want to use whatsapp or mobile")
                preferance = takecommand()
                print(preferance)

                if "mobile" in preferance:
                    if "send message" in query or "send sms" in query: 
                        speak("what message to send")
                        message = takecommand()
                        sendMessage(message, contact_no, name)
                    elif "phone call" in query:
                        makeCall(name, contact_no)
                    else:
                        speak("please try again")
                elif "whatsapp" in preferance:
                    message = ""
                    if "send message" in query:
                        message = 'message'
                        speak("what message to send")
                        query = takecommand()
                                        
                    elif "phone call" in query:
                        message = 'call'
                    else:
                        message = 'video call'
                                        
                    whatsApp(contact_no, query, message, name)

        else:
            from engine.features import chatBot
            chatBot(query)
    except Exception as e:
        import traceback
        print(f"Error executing command: {e}")
        traceback.print_exc()
    
    eel.ShowHood()