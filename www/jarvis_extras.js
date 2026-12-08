// =============================================================================
//  J.A.R.V.I.S. extras: file uploads (any format) + startup mail brief pop-up
// =============================================================================
$(document).ready(function () {

    function esc(text) {
        return String(text == null ? "" : text)
            .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
    }

    // -------------------------------------------------------------------------
    //  FILE UPLOADS
    // -------------------------------------------------------------------------
    var CHUNK = 512 * 1024;          // bytes per websocket message
    var current = null;              // {id, name, ready, busy}

    function iconFor(name, type) {
        var ext = (name.split(".").pop() || "").toLowerCase();
        if (type.indexOf("image/") === 0) return "bi-file-earmark-image";
        if (type.indexOf("video/") === 0) return "bi-file-earmark-play";
        if (type.indexOf("audio/") === 0) return "bi-file-earmark-music";
        if (ext === "pdf") return "bi-file-earmark-pdf";
        if (["doc", "docx", "pages", "rtf", "odt"].indexOf(ext) >= 0) return "bi-file-earmark-word";
        if (["xls", "xlsx", "csv", "tsv", "numbers"].indexOf(ext) >= 0) return "bi-file-earmark-spreadsheet";
        if (["ppt", "pptx", "key"].indexOf(ext) >= 0) return "bi-file-earmark-slides";
        if (["zip", "rar", "7z", "tar", "gz"].indexOf(ext) >= 0) return "bi-file-earmark-zip";
        if (["py", "js", "ts", "java", "c", "cpp", "html", "css", "json", "sh", "go", "rs", "swift"].indexOf(ext) >= 0) return "bi-file-earmark-code";
        return "bi-file-earmark-text";
    }

    function humanSize(n) {
        var u = ["B", "KB", "MB", "GB"], i = 0;
        while (n >= 1024 && i < u.length - 1) { n /= 1024; i++; }
        return n.toFixed(i ? 1 : 0) + " " + u[i];
    }

    function setStatus(text) { $("#AttachmentStatus").text(text || ""); }

    function showChip(file) {
        $("#AttachmentIcon").attr("class", "bi " + iconFor(file.name, file.type || ""));
        $("#AttachmentName").text(file.name + "  ·  " + humanSize(file.size));
        $("#AttachmentBar").removeAttr("hidden");
        $("#chatbox").attr("placeholder", "ask about " + file.name + " ...").focus();
        if (window.JarvisShowHideButton) window.JarvisShowHideButton($("#chatbox").val() || "");
    }

    function clearAttachment() {
        if (current && current.id) { try { eel.clearUploadedFile(current.id)(); } catch (e) {} }
        current = null;
        $("#AttachmentBar").attr("hidden", true);
        $("#chatbox").attr("placeholder", "type here ... ");
        $("#FileInput").val("");
        if (window.JarvisShowHideButton) window.JarvisShowHideButton($("#chatbox").val() || "");
    }

    function readChunkB64(blob) {
        return new Promise(function (resolve, reject) {
            var r = new FileReader();
            r.onload = function () { resolve(String(r.result).split(",")[1] || ""); };
            r.onerror = reject;
            r.readAsDataURL(blob);
        });
    }

    function eelCall(fn) {
        var args = Array.prototype.slice.call(arguments, 1);
        return new Promise(function (resolve) { eel[fn].apply(null, args)(resolve); });
    }

    async function uploadFile(file) {
        if (current && current.id) clearAttachment();
        current = { id: null, name: file.name, ready: false, busy: true };
        showChip(file);
        setStatus("uploading 0%");
        try {
            var begin = await eelCall("uploadBegin", file.name, file.size, file.type || "");
            if (!begin || begin.error) throw new Error(begin ? begin.error : "upload failed");
            current.id = begin.upload_id;
            for (var off = 0, i = 0; off < file.size; off += CHUNK, i++) {
                var b64 = await readChunkB64(file.slice(off, off + CHUNK));
                var res = await eelCall("uploadChunk", current.id, i, b64);
                if (res && res.error) throw new Error(res.error);
                setStatus("uploading " + Math.min(100, Math.round(((off + CHUNK) / file.size) * 100)) + "%");
            }
            current.ready = true;
            current.busy = false;
            current.uploaded = false;   // bytes sent; Jarvis reads it on the first question
            setStatus("ready");
        } catch (err) {
            console.error(err);
            setStatus("failed: " + err.message);
            current.busy = false;
        }
    }

    function openChat() {
        var el = document.getElementById("offcanvasScrolling");
        if (el && window.bootstrap) {
            try { bootstrap.Offcanvas.getOrCreateInstance(el).show(); } catch (e) {}
        }
    }

    function askAboutCurrent(question) {
        if (!current) return;
        if (!current.ready) {
            setStatus(current.busy ? "still uploading, please wait..." : "upload failed, attach again");
            return;
        }
        var shown = question ? question : "Summarize this file";
        var chatBox = document.getElementById("chat-canvas-body");
        if (chatBox) {
            chatBox.innerHTML += '<div class="row justify-content-end mb-4"><div class="width-size">' +
                '<div class="sender_message"><i class="bi bi-paperclip"></i> <b>' + esc(current.name) + '</b><br>' +
                esc(shown) + '</div></div></div>';
            chatBox.scrollTop = chatBox.scrollHeight;
        }
        openChat();
        setStatus("reading...");
        if (!current.uploaded) {
            current.uploaded = true;
            eel.uploadFinish(current.id, question)();
        } else {
            eel.askAboutFile(current.id, question)();
        }
    }

    window.JarvisFiles = {
        hasAttachment: function () { return !!current; },
        ask: askAboutCurrent,
        clear: clearAttachment
    };

    $("#AttachBtn").on("click", function (e) { e.preventDefault(); $("#FileInput").trigger("click"); });
    $("#FileInput").on("change", function () { if (this.files && this.files[0]) uploadFile(this.files[0]); });
    $("#AttachmentRemoveBtn").on("click", clearAttachment);

    // Drag & drop anywhere on the window
    var dragDepth = 0;
    $(document).on("dragenter", function (e) {
        var dt = e.originalEvent.dataTransfer;
        if (!dt || Array.prototype.indexOf.call(dt.types || [], "Files") < 0) return;
        e.preventDefault(); dragDepth++; $("#DropOverlay").removeAttr("hidden");
    }).on("dragover", function (e) { e.preventDefault(); })
      .on("dragleave", function (e) {
        dragDepth = Math.max(0, dragDepth - 1);
        if (!dragDepth) $("#DropOverlay").attr("hidden", true);
    }).on("drop", function (e) {
        e.preventDefault(); dragDepth = 0; $("#DropOverlay").attr("hidden", true);
        var files = e.originalEvent.dataTransfer && e.originalEvent.dataTransfer.files;
        if (files && files[0]) {
            if ($("#Oval").attr("hidden")) return;   // dashboard not unlocked yet
            uploadFile(files[0]);
        }
    });

    // Paste an image/file from the clipboard into the chat box
    $("#chatbox").on("paste", function (e) {
        var items = (e.originalEvent.clipboardData || {}).items || [];
        for (var i = 0; i < items.length; i++) {
            if (items[i].kind === "file") {
                var f = items[i].getAsFile();
                if (f) { e.preventDefault(); uploadFile(new File([f], f.name || ("pasted." + (f.type.split("/")[1] || "png")), { type: f.type })); }
                return;
            }
        }
    });

    eel.expose(fileReadStatus, "fileReadStatus");
    function fileReadStatus(uploadId, state) {
        if (!current || current.id !== uploadId) return;
        setStatus(state === "reading" ? "reading..." : state === "done" ? "ask a follow-up" : "error");
    }

    eel.expose(openChatPanel, "openChatPanel");
    function openChatPanel() { openChat(); }

    // -------------------------------------------------------------------------
    //  MAIL BRIEF POP-UP
    // -------------------------------------------------------------------------
    var lastBrief = null;

    function showPopup() {
        $("#MailBriefPill").attr("hidden", true);
        $("#MailBriefPopup").removeAttr("hidden").addClass("show");
    }

    function sourceBadge(src) {
        if (src === "gmail") return '<span class="mb-src mb-gmail" title="Gmail"><i class="bi bi-google"></i></span>';
        if (src === "outlook") return '<span class="mb-src mb-outlook" title="Outlook"><i class="bi bi-microsoft"></i></span>';
        return '<span class="mb-src"><i class="bi bi-envelope"></i></span>';
    }

    function renderBrief(b) {
        var body = $("#MailBriefBody");
        $("#MailBriefWindow").text("last " + (b.hours || 12) + "h");

        if (b.state === "loading") {
            body.html('<div class="mb-loading"><span class="spinner-border spinner-border-sm"></span> Reading your Gmail and Outlook...</div>');
            $("#MailBriefFooter").attr("hidden", true);
            return;
        }
        if (b.state === "auth") {
            body.html('<div class="mb-auth">' + esc(b.message) + '<br>Open <b>' + esc(b.url) +
                '</b> and enter the code:<div class="mb-code">' + esc(b.code) + '</div></div>');
            $("#MailBriefFooter").attr("hidden", true);
            return;
        }
        if (b.state === "error") {
            body.html('<div class="mb-hint">Could not build the mail brief: ' + esc(b.message) + '</div>');
            return;
        }

        lastBrief = b;
        var c = b.counts || {};
        var h = '<div class="mb-headline">' + esc(b.headline) + '</div>';
        h += '<div class="mb-counts">' +
             '<span class="mb-count mb-gmail"><i class="bi bi-google"></i> ' + (c.gmail || 0) + '</span>' +
             '<span class="mb-count mb-outlook"><i class="bi bi-microsoft"></i> ' + (c.outlook || 0) + '</span>' +
             '<span class="mb-count"><i class="bi bi-envelope-exclamation"></i> ' + (b.unread || 0) + ' unread</span></div>';
        var items = b.items || [];
        if (items.length) {
            h += '<ul class="mb-list">';
            items.slice(0, 6).forEach(function (it) {
                h += '<li class="mb-item">' +
                     '<span class="mb-dot mb-' + esc(it.priority) + '"></span>' +
                     '<div class="mb-item-main">' +
                     '<div class="mb-item-top">' + sourceBadge(it.source) + '<b>' + esc(it.from) + '</b><span class="mb-time">' + esc(it.time) + '</span></div>' +
                     '<div class="mb-subj">' + esc(it.subject) + '</div>' +
                     (it.gist ? '<div class="mb-gist">' + esc(it.gist) + '</div>' : '') +
                     '</div></li>';
            });
            h += '</ul>';
        }
        (b.hints || []).forEach(function (t) { h += '<div class="mb-hint"><i class="bi bi-info-circle"></i> ' + esc(t) + '</div>'; });
        body.html(h);
        $("#MailBriefTime").text("Updated " + (b.generated || ""));
        $("#MailBriefFooter").removeAttr("hidden");
        $("#MailBriefPillText").text((b.total || 0) + " new mails");
    }

    eel.expose(showMailBrief, "showMailBrief");
    function showMailBrief(payload) {
        var b = payload;
        if (typeof payload === "string") { try { b = JSON.parse(payload); } catch (e) { return; } }
        renderBrief(b || {});
        showPopup();
    }

    $("#MailBriefCloseBtn").on("click", function () {
        $("#MailBriefPopup").attr("hidden", true).removeClass("show");
        if (lastBrief) $("#MailBriefPill").removeAttr("hidden");
    });
    $("#MailBriefMinBtn").on("click", function () {
        $("#MailBriefPopup").attr("hidden", true).removeClass("show");
        $("#MailBriefPill").removeAttr("hidden");
    });
    $("#MailBriefPill").on("click", showPopup);
    $("#MailBriefRefreshBtn").on("click", function () { try { eel.refreshMailBrief()(); } catch (e) {} });
    $("#MailBriefFullBtn").on("click", function () {
        if (lastBrief && window.openEmailSummaryUI) {
            window.openEmailSummaryUI("Mail Brief: last " + (lastBrief.hours || 12) + " hours", lastBrief.markdown, "all");
        }
    });
});


// ---- Session history panel: every line Jarvis said or showed, with time ----
(function () {
    var entries = [], timer = null, panelOpen = false;
    function esc(t) { return String(t).replace(/[&<>"']/g, function (c) { return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]; }); }
    function render() {
        var list = document.getElementById("HistoryList");
        if (!list) return;
        var q = (document.getElementById("HistorySearch").value || "").toLowerCase();
        var shown = entries.filter(function (e) { return !q || e.text.toLowerCase().indexOf(q) !== -1; });
        if (!shown.length) {
            list.innerHTML = '<div class="history-empty">' + (q ? "No matches." : "Nothing yet. Everything you say and everything Jarvis says will appear here.") + "</div>";
            return;
        }
        var atBottom = list.scrollHeight - list.scrollTop - list.clientHeight < 40;
        list.innerHTML = shown.map(function (e) {
            var who = e.who === "user" ? "You" : "Jarvis";
            var icon = e.spoken ? ' <i class="bi bi-volume-up" title="Spoken aloud"></i>' : "";
            return '<div class="history-item ' + (e.who === "user" ? "user" : "") + '"><div class="history-meta"><span>' + e.time +
                "</span><b>" + who + "</b>" + icon + '<button type="button" class="msg-copy history-copy" title="Copy"><i class="bi bi-clipboard"></i></button></div><div class="history-text">' + esc(e.text) + "</div></div>";
        }).join("");
        if (atBottom || !q) list.scrollTop = list.scrollHeight;
    }
    var lastPoll = 0;
    function poll() {
        if (typeof eel === "undefined" || !eel.getSessionHistory) return;
        // Panel closed: refresh every 6 s instead of every 1.5 s.
        if (!panelOpen && Date.now() - lastPoll < 6000) return;
        lastPoll = Date.now();
        var known = entries.length;
        // re-fetch the last few entries too: their "spoken" flag can change
        eel.getSessionHistory(Math.max(0, known - 3))(function (fresh) {
            if (!fresh || !fresh.length) return;
            var added = false;
            fresh.forEach(function (e) {
                if (e.id < entries.length) entries[e.id] = e;
                else { entries.push(e); added = true; }
            });
            if (panelOpen) render();
            else if (added) document.getElementById("HistoryBtn").classList.add("has-new");
        });
    }
    function status(msg) {
        var s = document.getElementById("HistoryStatus");
        if (s) { s.textContent = msg; setTimeout(function () { s.textContent = ""; }, 4000); }
    }
    function asText() {
        return entries.map(function (e) { return "[" + e.time + "] " + (e.who === "user" ? "You" : "Jarvis") + ": " + e.text; }).join("\n\n");
    }
    document.addEventListener("DOMContentLoaded", function () {
        var panel = document.getElementById("HistoryPanel");
        if (!panel) return;
        panel.addEventListener("shown.bs.offcanvas", function () {
            panelOpen = true;
            document.getElementById("HistoryBtn").classList.remove("has-new");
            render();
        });
        panel.addEventListener("hidden.bs.offcanvas", function () { panelOpen = false; });
        document.getElementById("HistorySearch").addEventListener("input", render);
        document.getElementById("HistoryCopyBtn").addEventListener("click", function () {
            var text = asText();
            (navigator.clipboard ? navigator.clipboard.writeText(text) : Promise.reject())
                .then(function () { status("Copied " + entries.length + " messages."); })
                .catch(function () {
                    var ta = document.createElement("textarea"); ta.value = text; document.body.appendChild(ta);
                    ta.select(); document.execCommand("copy"); ta.remove(); status("Copied " + entries.length + " messages.");
                });
        });
        document.getElementById("HistorySaveBtn").addEventListener("click", function () {
            if (!eel.saveSessionHistory) return;
            eel.saveSessionHistory()(function (path) { status("Saved to " + path); });
        });
        timer = setInterval(poll, 1500);
    });
})();


// ---- Register new user (face enrolment) ----
(function () {
    var running = false;
    function $id(id) { return document.getElementById(id); }
    var lockMode = false;
    function show() {
        var m = $id("RegisterUserModal");
        m.removeAttribute("hidden"); m.classList.add("active"); m.style.display = "flex";
        reset(); refreshUsers();
        $id("RegisterPin").value = "";
        $id("RegisterPinRow").hidden = true; lockMode = false;
        var needPin = false;
        if (eel.registrationMode) eel.registrationMode()(function (mode) { lockMode = (mode === "lock"); });
        if (eel.registrationNeedsPin) {
            eel.registrationNeedsPin()(function (need) { needPin = !!need; $id("RegisterPinRow").hidden = !need; });
        }
        setTimeout(function () { $id("RegisterName").focus(); }, 50);
    }
    function hide() {
        if (running) { eel.cancelRegistration()(); }
        var m = $id("RegisterUserModal");
        m.setAttribute("hidden", ""); m.classList.remove("active"); m.style.display = "none";
        if (lockMode && eel.registrationClosed) {
            // back to the face scan so the new user can unlock straight away
            var st = document.getElementById("FaceAuthStatus");
            if (st) { st.textContent = "Scanning face locally (Haar + LBPH + blink check)..."; st.className = "text-info small mt-2"; }
            var acts = document.getElementById("FaceAuthActions"); if (acts) acts.hidden = true;
            setTimeout(function () { eel.registrationClosed()(); }, 600);  // let a cancelled capture release the camera
        }
    }
    function reset() {
        running = false;
        $id("RegisterProgress").style.width = "0%";
        $id("RegisterProgress").className = "progress-bar bg-info";
        $id("RegisterStatus").textContent = "Sit facing the camera in good light. Capture takes about 15 seconds.";
        $id("RegisterStatus").className = "small text-info mt-2";
        $id("RegisterNotice").textContent = "";
        $id("RegisterPreview").hidden = true; $id("RegisterPlaceholder").hidden = false;
        $id("RegisterStartBtn").disabled = false; $id("RegisterName").disabled = false;
        $id("RegisterStartBtn").innerHTML = '<i class="bi bi-camera-video"></i> Start';
        $id("RegisterCancelBtn").textContent = "Cancel";
    }
    function refreshUsers() {
        if (!eel.listRegisteredUsers) return;
        eel.listRegisteredUsers()(function (users) {
            $id("RegisterUserList").textContent = (users && users.length)
                ? users.map(function (u) { return u.name; }).join(", ") : "none yet";
        });
    }
    function setStatus(text, cls) { $id("RegisterStatus").textContent = text; $id("RegisterStatus").className = "small mt-2 " + (cls || "text-info"); }

    function enrollPreview(dataUrl) {
        $id("RegisterPreview").src = dataUrl; $id("RegisterPreview").hidden = false; $id("RegisterPlaceholder").hidden = true;
    }
    function enrollStatus(text, percent, state) {
        $id("RegisterProgress").style.width = (percent || 0) + "%";
        if (state === "done") {
            running = false;
            $id("RegisterProgress").className = "progress-bar bg-success";
            setStatus(text, "text-success");
            $id("RegisterName").value = ""; $id("RegisterName").disabled = false;
            $id("RegisterStartBtn").disabled = false;
            $id("RegisterStartBtn").innerHTML = '<i class="bi bi-person-plus"></i> Register another';
            $id("RegisterCancelBtn").textContent = lockMode ? "Close and unlock with face" : "Close";
            refreshUsers();
        } else if (state === "error" || state === "cancelled") {
            running = false;
            $id("RegisterProgress").className = "progress-bar bg-danger";
            setStatus(text, state === "error" ? "text-danger" : "text-secondary");
            $id("RegisterName").disabled = false; $id("RegisterStartBtn").disabled = false;
            $id("RegisterStartBtn").innerHTML = '<i class="bi bi-arrow-clockwise"></i> Try again';
        } else {
            setStatus(text, "text-info");
        }
    }
    function enrollNotice(text) { $id("RegisterNotice").textContent = text; }
    if (typeof eel !== "undefined") {
        eel.expose(enrollPreview, "enrollPreview");
        eel.expose(enrollStatus, "enrollStatus");
        eel.expose(enrollNotice, "enrollNotice");
    }

    function start() {
        var name = $id("RegisterName").value.trim();
        if (!name) { setStatus("Enter the new user's name first.", "text-danger"); $id("RegisterName").focus(); return; }
        $id("RegisterNotice").textContent = "";
        $id("RegisterProgress").className = "progress-bar bg-info"; $id("RegisterProgress").style.width = "0%";
        $id("RegisterStartBtn").disabled = true; $id("RegisterName").disabled = true;
        $id("RegisterCancelBtn").textContent = "Cancel";
        setStatus("Starting camera...");
        if (!$id("RegisterPinRow").hidden && !$id("RegisterPin").value.trim()) {
            setStatus("Enter the unlock PIN first.", "text-danger");
            $id("RegisterStartBtn").disabled = false; $id("RegisterName").disabled = false; $id("RegisterPin").focus();
            return;
        }
        eel.registerNewUser(name, $id("RegisterPin").value)(function (res) {
            if (!res || !res.ok) {
                setStatus((res && res.message) || "Couldn't start registration.", "text-danger");
                $id("RegisterStartBtn").disabled = false; $id("RegisterName").disabled = false;
                return;
            }
            running = true;
        });
    }

    document.addEventListener("DOMContentLoaded", function () {
        if (!$id("RegisterUserBtn")) return;
        $id("RegisterUserBtn").addEventListener("click", show);
        if ($id("LockRegisterBtn")) $id("LockRegisterBtn").addEventListener("click", show);
        $id("RegisterPin").addEventListener("keydown", function (e) { if (e.key === "Enter" && !$id("RegisterStartBtn").disabled) start(); });
        $id("RegisterCloseBtn").addEventListener("click", hide);
        $id("RegisterStartBtn").addEventListener("click", start);
        $id("RegisterName").addEventListener("input", function () { if (!running) setStatus("Sit facing the camera in good light. Capture takes about 15 seconds."); });
        $id("RegisterName").addEventListener("keydown", function (e) { if (e.key === "Enter" && !$id("RegisterStartBtn").disabled) start(); });
        $id("RegisterCancelBtn").addEventListener("click", function () {
            if (running) { eel.cancelRegistration()(); setStatus("Cancelling...", "text-secondary"); } else { hide(); }
        });
    });
})();
