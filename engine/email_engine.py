"""
J.A.R.V.I.S. Email Intelligence Engine
========================================
Reads, analyzes, and composes emails using Apple Mail via AppleScript.
Provides daily email briefings and smart email management.
"""

import os
import re
import subprocess
import datetime
from engine.command import speak
import eel


def _run_applescript(script):
    """Runs an AppleScript and returns the output."""
    try:
        result = subprocess.run(
            ['osascript', '-e', script],
            capture_output=True, text=True, timeout=15
        )
        return result.stdout.strip()
    except Exception as e:
        print(f"AppleScript error: {e}")
        return ""


def analyzeEmails(query=""):
    """Reads recent unread emails from Apple Mail and provides a summary."""
    speak("Scanning your inbox for recent emails...")

    # AppleScript to read unread emails from Apple Mail
    script = '''
    tell application "Mail"
        set output to ""
        set unreadMessages to (messages of inbox whose read status is false)
        set maxEmails to 15
        set counter to 0
        repeat with msg in unreadMessages
            if counter >= maxEmails then exit repeat
            set msgSubject to subject of msg
            set msgSender to sender of msg
            set msgDate to date received of msg
            set msgPreview to (content of msg)
            if (length of msgPreview) > 300 then
                set msgPreview to (text 1 thru 300 of msgPreview)
            end if
            set output to output & "FROM: " & msgSender & "\\nSUBJECT: " & msgSubject & "\\nDATE: " & (msgDate as string) & "\\nPREVIEW: " & msgPreview & "\\n---\\n"
            set counter to counter + 1
        end repeat
        if output is "" then
            set output to "NO_UNREAD"
        end if
        return output
    end tell
    '''

    email_data = _run_applescript(script)

    if not email_data or email_data == "NO_UNREAD":
        speak("You have no unread emails. Your inbox is clear!")
        try:
            eel.DisplayMessage("📬 No unread emails — Inbox clear!")
        except Exception:
            pass
        return

    # Count unread
    email_count = email_data.count("FROM:")
    speak(f"You have {email_count} unread emails. Analyzing them now...")

    # Use Claude for intelligent analysis
    from engine.claude_engine import queryClaude
    analysis = queryClaude(f"""
Analyze these emails and provide a brief executive summary:

{email_data}

Format your response as:
## 📬 Email Briefing — {datetime.datetime.now().strftime('%B %d, %Y')}

### 🔴 Urgent / Action Required
(List emails that need immediate attention)

### 🟡 Important
(List important emails with 1-line summaries)

### 🟢 Informational
(Newsletters, notifications, etc.)

### 📊 Summary
- Total unread: X
- Action items: X
- Key deadlines mentioned: ...

Keep it concise. Use bullet points.
""", max_tokens=2000)

    if analysis:
        # Save report
        report_dir = os.path.expanduser("~/Desktop/Email_Reports")
        os.makedirs(report_dir, exist_ok=True)
        date_str = datetime.datetime.now().strftime('%Y-%m-%d_%H%M')
        report_path = os.path.join(report_dir, f"email_briefing_{date_str}.md")
        with open(report_path, "w") as f:
            f.write(analysis)

        short = analysis[:350] + "..." if len(analysis) > 350 else analysis
        speak(short)
        try:
            eel.DisplayMessage(analysis[:800])
        except Exception:
            pass
        print(f"Full email report saved to: {report_path}")
    else:
        # Fallback without Claude
        speak(f"You have {email_count} unread emails. Here's a quick look:")
        lines = email_data.split("---")
        for i, block in enumerate(lines[:5]):
            subj = ""
            sender = ""
            for line in block.strip().split("\n"):
                if line.startswith("FROM:"): sender = line[5:].strip()
                if line.startswith("SUBJECT:"): subj = line[8:].strip()
            if subj:
                print(f"  {i+1}. From: {sender} — {subj}")
        try:
            summary_text = f"📬 {email_count} unread emails\n"
            for i, block in enumerate(lines[:5]):
                for line in block.strip().split("\n"):
                    if line.startswith("SUBJECT:"):
                        summary_text += f"• {line[8:].strip()}\n"
            eel.DisplayMessage(summary_text)
        except Exception:
            pass


def composeEmail(query):
    """Composes an email draft using Claude intelligence."""
    from engine.helper import remove_words
    words_to_remove = ['jarvis', 'compose', 'write', 'send', 'email', 'mail', 'to', 'a', 'an', 'the', 'please']
    details = remove_words(query, words_to_remove).strip()

    if not details:
        speak("Please tell me who to email and what about. For example: compose email to John about meeting tomorrow.")
        return

    speak(f"Drafting email: {details}...")

    from engine.claude_engine import queryClaude
    draft = queryClaude(f"""
Compose a professional email based on this request: "{details}"

Return the email in this exact format:
TO: [recipient email or name]
SUBJECT: [clear subject line]
BODY:
[Professional email body with proper greeting and sign-off]

Make it professional, clear, and concise. Sign off as the user.
""", max_tokens=1000)

    if draft:
        # Save draft
        draft_dir = os.path.expanduser("~/Desktop/Email_Drafts")
        os.makedirs(draft_dir, exist_ok=True)
        date_str = datetime.datetime.now().strftime('%Y-%m-%d_%H%M')
        draft_path = os.path.join(draft_dir, f"draft_{date_str}.txt")
        with open(draft_path, "w") as f:
            f.write(draft)

        # Try to open in Apple Mail
        subject_match = re.search(r'SUBJECT:\s*(.+)', draft)
        body_match = re.search(r'BODY:\s*([\s\S]+)', draft)
        to_match = re.search(r'TO:\s*(.+)', draft)

        if subject_match and body_match:
            subject = subject_match.group(1).strip()
            body = body_match.group(1).strip().replace('"', '\\"').replace('\n', '\\n')
            to = to_match.group(1).strip() if to_match else ""

            # Open Mail.app with draft
            applescript = f'''
            tell application "Mail"
                set newMsg to make new outgoing message with properties {{subject:"{subject}", content:"{body}", visible:true}}
                activate
            end tell
            '''
            _run_applescript(applescript)

        speak("Email draft created. Check your Mail app or the Email_Drafts folder on your Desktop.")
        try:
            eel.DisplayMessage(f"✉️ Draft saved:\n{draft[:300]}")
        except Exception:
            pass
    else:
        speak("Email composition requires Claude API. Please set your API key.")


def getEmailCount():
    """Quick check of unread email count."""
    script = '''
    tell application "Mail"
        return count of (messages of inbox whose read status is false)
    end tell
    '''
    count = _run_applescript(script)
    try:
        return int(count)
    except (ValueError, TypeError):
        return 0


# ===========================================================================
#  SAFARI WEBMAIL INTEGRATION (GMAIL / OUTLOOK)
# ===========================================================================

def ensureSafariMailTabs():
    """
    Ensures that Safari is running and has both Gmail and Outlook tabs open.
    If tabs are missing, it opens them automatically.
    """
    script = '''
    tell application "Safari"
        activate
        if not (exists window 1) then
            make new document with properties {URL:"https://mail.google.com"}
            tell window 1
                make new tab with properties {URL:"https://outlook.live.com"}
            end tell
            return "OPENED_NEW_WINDOW"
        else
            set hasGmail to false
            set hasOutlook to false
            repeat with w in (every window)
                repeat with t in (every tab of w)
                    try
                        set tabURL to (URL of t) as string
                        if tabURL contains "mail.google.com" then set hasGmail to true
                        if (tabURL contains "outlook.live.com") or (tabURL contains "outlook.office.com") or (tabURL contains "outlook.office365.com") then set hasOutlook to true
                    end try
                end repeat
            end repeat
            
            set openedAny to false
            tell window 1
                if not hasGmail then
                    make new tab with properties {URL:"https://mail.google.com"}
                    set openedAny to true
                end if
                if not hasOutlook then
                    make new tab with properties {URL:"https://outlook.live.com"}
                    set openedAny to true
                end if
            end tell
            
            if openedAny then
                return "OPENED_TABS"
            else
                return "ALREADY_OPEN"
            end if
        end if
    end tell
    '''
    res = _run_applescript(script)
    if not res or "ERROR" in res:
        import subprocess
        subprocess.call(['open', '-a', 'Safari', 'https://mail.google.com'])
        subprocess.call(['open', '-a', 'Safari', 'https://outlook.live.com'])
        return "OPENED_TABS"
    return res


@eel.expose
def analyzeSafariMails(on_startup=False):
    """
    Automatically opens Gmail and Outlook tabs in Safari if missing,
    extracts web page innerText, uses Claude to summarize them,
    speaks the summary aloud, and displays the report in the Jarvis UI.
    """
    import platform
    if platform.system() != 'Darwin':
        print("Safari email scraping is only supported on macOS.")
        return "Safari email integration is only supported on macOS."

    try:
        eel.DisplayMessage("Checking Gmail and Outlook in Safari...")
    except Exception:
        pass

    # Ensure Safari is running with Gmail and Outlook tabs open
    status = ensureSafariMailTabs()
    import time
    if status in ["OPENED_NEW_WINDOW", "OPENED_TABS"]:
        speak("Opening Gmail and Outlook in Safari. Scanning your inboxes now...")
        time.sleep(4)  # Allow webmail pages to load
    else:
        speak("Scanning your open Gmail and Outlook tabs in Safari...")

    # AppleScript to check open tabs in Safari and extract innerText from Gmail / Outlook
    script = '''
    tell application "Safari"
        if not (exists window 1) then
            return "SAFARI_NOT_RUNNING"
        end if
        set emailData to ""
        set foundTabs to false
        
        try
            set winList to every window
            repeat with w in winList
                set tabList to every tab of w
                repeat with t in tabList
                    set tabURL to URL of t
                    set tabTitle to name of t
                    if tabURL contains "mail.google.com" or tabURL contains "outlook.live.com" or tabURL contains "outlook.office.com" or tabURL contains "outlook.office365.com" then
                        set foundTabs to true
                        try
                            set tabText to do JavaScript "document.body.innerText" in t
                            set emailData to emailData & "TAB_TITLE: " & tabTitle & "\\nTAB_URL: " & tabURL & "\\nCONTENT: " & tabText & "\\n---\\n"
                        on error err
                            set emailData to emailData & "TAB_TITLE: " & tabTitle & "\\nTAB_URL: " & tabURL & "\\nERROR: Allow JavaScript from Apple Events is likely disabled. (" & err & ")\\n---\\n"
                        end try
                    end if
                end repeat
            end repeat
        on error err
            return "ERROR: " & err
        end try
        
        if not foundTabs then
            return "NO_TABS_FOUND"
        end if
        return emailData
    end tell
    '''
    
    email_data = _run_applescript(script)
    
    if not email_data:
        speak("Failed to communicate with Safari.")
        return "Failed to run AppleScript."

    if email_data == "SAFARI_NOT_RUNNING":
        speak("Safari is not running. Please open Safari.")
        try:
            eel.DisplayMessage("🌐 Safari is not running")
        except Exception:
            pass
        return "Safari is not running."

    if email_data == "NO_TABS_FOUND":
        speak("Unable to access Gmail or Outlook tabs in Safari.")
        try:
            eel.DisplayMessage("📬 Unable to access Gmail/Outlook tabs in Safari")
        except Exception:
            pass
        return "No Gmail or Outlook tabs found."

    # If JS is disabled or permission issue is present
    if "Allow JavaScript from Apple Events" in email_data:
        speak("I found email tabs, but JavaScript from Apple Events is disabled in Safari. Please enable it in the Develop menu.")
        try:
            eel.DisplayMessage("⚠️ Enable Safari 'Allow JavaScript from Apple Events'")
        except Exception:
            pass
        return "JavaScript from Apple Events is disabled."

    # Use Claude to parse the raw body innerText to extract emails
    from engine.claude_engine import queryClaude
    import datetime

    analysis_prompt = f"""
    You are J.A.R.V.I.S., analyzing raw text scraped from the user's active Gmail or Outlook Safari tabs.
    Extract the key unread or recent email messages, subjects, senders, and action items.
    
    Here is the raw scraped text data:
    {email_data}
    
    Please provide:
    1. A short, natural verbal summary (2-3 sentences) summarizing recent emails, which will be spoken aloud to the user.
    2. A structured Markdown briefing report. Format it exactly as:
    
    ## 🌐 Webmail Briefing (Safari) — {datetime.datetime.now().strftime('%B %d, %Y')}
    
    ### 🔴 Action Required / Urgent
    - [Sender] | [Subject] | [Brief summary of action required]
    
    ### 🟡 General / Important
    - [Sender] | [Subject] | [Quick 1-line summary]
    
    ### 📊 Quick Summary
    - Unread/Recent count: X
    - Active senders: Y
    
    Please start your response with a line like:
    VERBAL_SUMMARY: [Your 2-3 sentences here]
    followed by the markdown report on the next line.
    """

    response = queryClaude(analysis_prompt, max_tokens=1500)
    
    if response:
        # Separate verbal summary from the markdown report
        verbal_summary = ""
        markdown_report = ""
        
        if "VERBAL_SUMMARY:" in response:
            parts = response.split("VERBAL_SUMMARY:", 1)[1].split("\n", 1)
            verbal_summary = parts[0].strip()
            if len(parts) > 1:
                markdown_report = parts[1].strip()
        else:
            verbal_summary = "I have finished analyzing your Safari emails. Please check the dashboard for the summary."
            markdown_report = response
            
        # Save Markdown Report to Desktop
        report_dir = os.path.expanduser("~/Desktop/Email_Reports")
        os.makedirs(report_dir, exist_ok=True)
        date_str = datetime.datetime.now().strftime('%Y-%m-%d_%H%M')
        report_path = os.path.join(report_dir, f"safari_briefing_{date_str}.md")
        with open(report_path, "w") as f:
            f.write(markdown_report)
            
        # Speak the verbal summary
        speak(verbal_summary)
        
        try:
            eel.DisplayMessage(markdown_report)
        except Exception:
            pass
            
        print(f"Safari email briefing saved to: {report_path}")
        return markdown_report
    else:
        speak("I found your email tabs, but I was unable to generate a summary draft.")
        return "Failed to analyze emails."


@eel.expose
def openSafariComposeTab(to, subject, body, service="gmail"):
    """
    Opens a pre-filled compose window for Gmail or Outlook directly in Safari.
    """
    import urllib.parse
    import subprocess
    
    quoted_to = urllib.parse.quote(to)
    quoted_subject = urllib.parse.quote(subject)
    # Safari needs newlines as encoded %0D%0A or %0A
    quoted_body = urllib.parse.quote(body.replace('\r\n', '\n').replace('\n', '\r\n'))
    
    if "outlook" in service.lower():
        url = f"https://outlook.live.com/owa/?path=/mail/action/compose&to={quoted_to}&subject={quoted_subject}&body={quoted_body}"
    else:
        url = f"https://mail.google.com/mail/?view=cm&fs=1&to={quoted_to}&su={quoted_subject}&body={quoted_body}"
        
    script = f'''
    tell application "Safari"
        activate
        try
            if not (exists window 1) then
                make new document with properties {{URL:"{url}"}}
            else
                tell window 1
                    set newTab to make new tab with properties {{URL:"{url}"}}
                    set current tab to newTab
                end tell
            end if
        on error err
            open location "{url}"
        end try
    end tell
    '''
    
    subprocess.run(['osascript', '-e', script], capture_output=True)
    speak("Opening the draft compose page in Safari.")
    return "Draft compose window opened in Safari."


@eel.expose
def generateAIDraft(instruction, original_mail_context=""):
    """
    Generates an email draft using Claude API based on instructions and optionally some context.
    """
    from engine.claude_engine import queryClaude
    
    prompt = f"""
    You are J.A.R.V.I.S., the user's AI assistant. 
    The user wants to draft an email with the following instruction:
    "{instruction}"
    
    Context of the original email (if any):
    "{original_mail_context}"
    
    Please compose a professional, well-formatted email reply.
    Return your response in this exact format:
    TO: [recipient email or name if known, else leave blank]
    SUBJECT: [clear subject line]
    BODY:
    [Email body with proper greeting and sign-off]
    
    Only return these fields, no extra explanations.
    """
    
    response = queryClaude(prompt, max_tokens=1000)
    if not response:
        return "ERROR: Could not generate draft. Please check your Anthropic API Key."
        
    return response

