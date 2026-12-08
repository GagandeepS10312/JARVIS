$(document).ready(function () {

    // Chat text can come from scraped email/WhatsApp/screen OCR: never insert it as HTML.
    function escapeHtml(text) {
        return String(text)
            .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
    }

    // Copy button on every Jarvis response in the chat panel
    function copyText(text, btn) {
        function done() {
            var old = btn.innerHTML;
            btn.innerHTML = '<i class="bi bi-check2"></i> Copied';
            btn.classList.add("copied");
            setTimeout(function () { btn.innerHTML = old; btn.classList.remove("copied"); }, 1500);
        }
        function fallback() {
            var ta = document.createElement("textarea");
            ta.value = text; ta.style.position = "absolute"; ta.style.left = "-9999px";
            document.body.appendChild(ta); ta.select();
            try { document.execCommand("copy"); } catch (e) {}
            ta.remove(); done();
        }
        if (navigator.clipboard && window.isSecureContext) {
            navigator.clipboard.writeText(text).then(done, fallback);
        } else {
            fallback();
        }
    }
    window.jarvisCopyText = copyText;
    $(document).on("click", ".msg-copy", function (ev) {
        ev.preventDefault();
        var holder = $(this).closest(".receiver_message, .history-item").find(".msg-text, .history-text").first();
        copyText(holder.text(), this);
    });

    // Ensure modals are cleanly hidden on startup
    $("#EmailDraftingModal, #EmailSummaryModal, #WhatsAppSummaryModal, #WhatsAppDraftingModal")
        .attr("hidden", true).removeClass("active").css("display", "none").hide();

    // Display Speak Message
    eel.expose(DisplayMessage)
    function DisplayMessage(message) {
        var firstLi = $(".siri-message li:first");
        if (firstLi.length) {
            firstLi.text(message);
        } else {
            $(".siri-message").text(message);
        }
        $("#WishMessage").text(message);
        try {
            if ($.fn && $.fn.textillate) {
                $('.siri-message').textillate('start');
            }
        } catch (e) {}
    }

    // Display hood
    eel.expose(ShowHood)
    function ShowHood() {
        $("#Oval").attr("hidden", false);
        $("#SiriWave").attr("hidden", true);
        if (window.siriWaveInstance) {
            try { window.siriWaveInstance.stop(); } catch(e) {}
        }
    }

    eel.expose(senderText)
    function senderText(message) {
        var chatBox = document.getElementById("chat-canvas-body");
        if (message.trim() !== "") {
            chatBox.innerHTML += `<div class="row justify-content-end mb-4">
            <div class = "width-size">
            <div class="sender_message">${escapeHtml(message)}</div>
        </div>`; 
    
            // Scroll to the bottom of the chat box
            chatBox.scrollTop = chatBox.scrollHeight;
        }
    }

    eel.expose(receiverText)
    function receiverText(message) {

        var chatBox = document.getElementById("chat-canvas-body");
        if (message.trim() !== "") {
            chatBox.innerHTML += `<div class="row justify-content-start mb-4">
            <div class = "width-size">
            <div class="receiver_message"><div class="msg-text">${escapeHtml(message)}</div><button type="button" class="msg-copy" title="Copy this response"><i class="bi bi-clipboard"></i> Copy</button></div>
            </div>
        </div>`; 
    
            // Scroll to the bottom of the chat box
            chatBox.scrollTop = chatBox.scrollHeight;
        }
        
    }

    
    // Small routing badge under the user's message: intent class, tier and latency
    eel.expose(showRouteInfo, 'showRouteInfo');
    function showRouteInfo(text) {
        var chatBox = document.getElementById("chat-canvas-body");
        if (!chatBox || !text) return;
        var div = document.createElement("div");
        div.className = "route-badge";
        div.textContent = text;
        chatBox.appendChild(div);
        chatBox.scrollTop = chatBox.scrollHeight;
    }

    // Hide Loader and display Face Auth animation
    eel.expose(hideLoader)
    function hideLoader() {

        $("#Loader").attr("hidden", true);
        $("#FaceAuth").attr("hidden", false);
        $("#FaceAuthActions").attr("hidden", true);
        $("#FaceAuthStatus").text("Scanning face locally (Haar + LBPH)...").removeClass("text-danger").addClass("text-info");

    }

    eel.expose(updateCameraPreview, 'updateCameraPreview');
    function updateCameraPreview(dataUrl) {
        if (!dataUrl) return;
        $("#CameraPlaceholder").attr("hidden", true);
        $("#CameraPreview").attr("src", dataUrl).attr("hidden", false);
    }

    eel.expose(showFaceAuthFailed, 'showFaceAuthFailed');
    function showFaceAuthFailed() {
        $("#Loader").attr("hidden", true);
        $("#FaceAuth").attr("hidden", false);
        $("#FaceAuthStatus").text("Face not verified within timeout.").removeClass("text-info").addClass("text-danger");
        $("#FaceAuthActions").attr("hidden", false);
        $("#WishMessage").text("Face Authentication Failed");
    }

    $("#RetryFaceAuthBtn").click(function () {
        $("#FaceAuthActions").attr("hidden", true);
        $("#FaceAuthStatus").text("Retrying face scan...").removeClass("text-danger").addClass("text-info");
        try { eel.retryFaceAuth()(); } catch (e) { console.error(e); }
    });

    $("#SkipFaceAuthBtn").click(function () {
        var pin = $("#UnlockPin").val() || "";
        try {
            eel.unlockDashboard(pin)(function (ok) {
                if (ok) {
                    $("#FaceAuthActions").attr("hidden", true);
                } else {
                    $("#FaceAuthStatus").text("Wrong PIN.").removeClass("text-info").addClass("text-danger");
                    $("#UnlockPin").val("");
                }
            });
        } catch (e) { console.error(e); }
    });
    // Hide Face auth and display Face Auth success animation
    eel.expose(hideFaceAuth)
    function hideFaceAuth() {

        $("#FaceAuth").attr("hidden", true);
        $("#FaceAuthSuccess").attr("hidden", false);

    }
    // Hide success and display 
    eel.expose(hideFaceAuthSuccess)
    function hideFaceAuthSuccess() {

        $("#FaceAuthSuccess").attr("hidden", true);
        $("#HelloGreet").attr("hidden", false);

    }


    // Hide Start Page and display blob
    eel.expose(hideStart)
    function hideStart() {

        $("#Start").attr("hidden", true);

        setTimeout(function () {
            $("#Oval").addClass("animate__animated animate__zoomIn");

        }, 1000)
        setTimeout(function () {
            $("#Oval").attr("hidden", false);
        }, 1000)
    }

    // ===========================================================================
    //  EMAIL DRAFTING MODAL (IN-APP WINDOW)
    // ===========================================================================

    // Expose Email Drafting Window UI
    eel.expose(openEmailDraftingUI, 'openEmailDraftingUI');
    function openEmailDraftingUI(to, subject, body, service = "gmail") {
        $("#EmailModalTo").val(to || "");
        $("#EmailModalSubject").val(subject || "");
        $("#EmailModalBody").val(body || "");
        $("#EmailModalService").val(service || "gmail");
        $("#EmailModalRefine").val("");
        $("#EmailSummaryModal").attr("hidden", true).removeClass("active").css("display", "none").hide();
        $("#EmailDraftingModal").removeAttr("hidden").addClass("active").css("display", "flex").show();
    }

    eel.expose(closeEmailDraftingUI, 'closeEmailDraftingUI');
    function closeEmailDraftingUI() {
        $("#EmailDraftingModal").attr("hidden", true).removeClass("active").css("display", "none").hide();
    }

    // Modal Close Action
    $("#EmailModalCloseBtn, #EmailModalCancelBtn").click(function() {
        closeEmailDraftingUI();
    });

    // Modal Send Action (launches compose tab in Safari)
    $("#EmailModalSendBtn").click(function() {
        let to = $("#EmailModalTo").val();
        let subject = $("#EmailModalSubject").val();
        let body = $("#EmailModalBody").val();
        let service = $("#EmailModalService").val();
        
        eel.openSafariComposeTab(to, subject, body, service)();
        closeEmailDraftingUI();
    });

    // Copy draft content to clipboard
    $("#EmailModalCopyBtn").click(function() {
        let bodyText = $("#EmailModalBody").val();
        navigator.clipboard.writeText(bodyText).then(function() {
            let originalText = $("#EmailModalCopyBtn").html();
            $("#EmailModalCopyBtn").html('<i class="bi bi-check-lg"></i> Copied!');
            setTimeout(function() {
                $("#EmailModalCopyBtn").html(originalText);
            }, 2000);
        }).catch(function(err) {
            console.error("Could not copy draft: ", err);
        });
    });

    // Refine Draft with AI
    $("#EmailModalRefineBtn").click(function() {
        let instruction = $("#EmailModalRefine").val();
        if (instruction.trim() === "") return;
        
        let originalBody = $("#EmailModalBody").val();
        let originalSubject = $("#EmailModalSubject").val();
        let originalTo = $("#EmailModalTo").val();
        
        $("#EmailModalRefineBtn").html('<span class="spinner-border spinner-border-sm" role="status" aria-hidden="true"></span> Refining...');
        $("#EmailModalRefineBtn").attr("disabled", true);
        
        let context = "Original To: " + originalTo + "\nOriginal Subject: " + originalSubject + "\nOriginal Body:\n" + originalBody;
        
        eel.generateAIDraft(instruction, context)(function(response) {
            $("#EmailModalRefineBtn").html('<i class="bi bi-arrow-repeat"></i> Refine');
            $("#EmailModalRefineBtn").removeAttr("disabled");
            
            if (response.startsWith("ERROR:")) {
                alert(response);
                return;
            }
            
            // Parse response fields: TO, SUBJECT, BODY
            let toMatch = response.match(/TO:\s*(.*)/i);
            let subjectMatch = response.match(/SUBJECT:\s*(.*)/i);
            let bodyMatch = response.match(/BODY:\s*([\s\S]*)/i);
            
            if (toMatch && toMatch[1].trim() !== "") {
                $("#EmailModalTo").val(toMatch[1].trim());
            }
            if (subjectMatch && subjectMatch[1].trim() !== "") {
                $("#EmailModalSubject").val(subjectMatch[1].trim());
            }
            if (bodyMatch && bodyMatch[1].trim() !== "") {
                $("#EmailModalBody").val(bodyMatch[1].trim());
            }
            
            $("#EmailModalRefine").val("");
        });
    });

    // ===========================================================================
    //  EMAIL SUMMARY BRIEFING MODAL (POPUP)
    // ===========================================================================

    function formatMarkdownSummary(md) {
        if (!md) return "<p class='text-muted'>No email summary available.</p>";
        let lines = md.split("\n");
        let html = "";
        let inList = false;

        for (let line of lines) {
            // Summaries contain text taken from emails: escape it before adding any formatting
            let trimmed = escapeHtml(line.trim());
            if (!trimmed) {
                if (inList) { html += "</ul>"; inList = false; }
                continue;
            }

            // Headings
            if (trimmed.startsWith("### ")) {
                if (inList) { html += "</ul>"; inList = false; }
                let headingText = trimmed.replace("### ", "");
                let badgeClass = "badge bg-info text-dark";
                if (headingText.includes("🔴") || headingText.toLowerCase().includes("urgent") || headingText.toLowerCase().includes("action")) {
                    badgeClass = "badge bg-danger text-white";
                } else if (headingText.includes("🟡") || headingText.toLowerCase().includes("important")) {
                    badgeClass = "badge bg-warning text-dark";
                } else if (headingText.includes("🟢") || headingText.toLowerCase().includes("info")) {
                    badgeClass = "badge bg-success text-white";
                } else if (headingText.includes("📊") || headingText.toLowerCase().includes("summary")) {
                    badgeClass = "badge bg-primary text-white";
                }
                html += `<div class="mt-3 mb-2 d-flex align-items-center gap-2"><span class="${badgeClass} fs-6 p-2">${headingText}</span></div>`;
            } else if (trimmed.startsWith("## ")) {
                if (inList) { html += "</ul>"; inList = false; }
                html += `<h5 class="mt-3 mb-3 text-info border-bottom border-secondary pb-1"><i class="bi bi-envelope-paper"></i> ${trimmed.replace("## ", "")}</h5>`;
            } else if (trimmed.startsWith("# ")) {
                if (inList) { html += "</ul>"; inList = false; }
                html += `<h4 class="mt-2 mb-3 text-info">${trimmed.replace("# ", "")}</h4>`;
            } else if (trimmed.startsWith("- ") || trimmed.startsWith("* ")) {
                if (!inList) { html += "<ul class='mb-2 ps-3'>"; inList = true; }
                let item = trimmed.substring(2);
                item = item.replace(/\*\*(.*?)\*\*/g, "<strong class='text-white'>$1</strong>");
                html += `<li class='mb-2 text-light'>${item}</li>`;
            } else {
                if (inList) { html += "</ul>"; inList = false; }
                let formatted = trimmed.replace(/\*\*(.*?)\*\*/g, "<strong class='text-white'>$1</strong>");
                html += `<p class="mb-2 text-light">${formatted}</p>`;
            }
        }
        if (inList) html += "</ul>";
        return html;
    }

    eel.expose(openEmailSummaryUI, 'openEmailSummaryUI');
    window.openEmailSummaryUI = function () { return openEmailSummaryUI.apply(null, arguments); };
    function openEmailSummaryUI(title, summary, service = "all") {
        console.log("openEmailSummaryUI triggered:", title);
        if (title) $("#EmailSummaryTitle").text(title);
        let now = new Date();
        $("#EmailSummaryTimestamp").text(now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }));

        if (service === "gmail") {
            $("#BadgeGmail").show();
            $("#BadgeOutlook").hide();
        } else if (service === "outlook") {
            $("#BadgeGmail").hide();
            $("#BadgeOutlook").show();
        } else {
            $("#BadgeGmail").show();
            $("#BadgeOutlook").show();
        }

        let formattedHtml = formatMarkdownSummary(summary);
        $("#EmailSummaryContent").html(formattedHtml);
        $("#EmailSummaryContent").data("rawMarkdown", summary);

        $("#EmailDraftingModal").attr("hidden", true).removeClass("active").css("display", "none").hide();
        $("#EmailSummaryModal").removeAttr("hidden").addClass("active").css("display", "flex").show();
    }

    eel.expose(closeEmailSummaryUI, 'closeEmailSummaryUI');
    function closeEmailSummaryUI() {
        $("#EmailSummaryModal").attr("hidden", true).removeClass("active").css("display", "none").hide();
    }

    $("#EmailSummaryCloseBtn, #EmailSummaryDismissBtn").click(function () {
        closeEmailSummaryUI();
    });

    // Close on overlay backdrop click or Escape key
    $("#EmailSummaryModal, #EmailDraftingModal, #WhatsAppSummaryModal, #WhatsAppDraftingModal").click(function (e) {
        if (e.target === this) {
            closeEmailSummaryUI();
            closeEmailDraftingUI();
            closeWhatsAppSummaryUI();
            closeWhatsAppDraftingUI();
        }
    });

    $(document).keydown(function (e) {
        if (e.key === "Escape") {
            closeEmailSummaryUI();
            closeEmailDraftingUI();
            closeWhatsAppSummaryUI();
            closeWhatsAppDraftingUI();
        }
    });

    $("#EmailSummaryCopyBtn").click(function () {
        let raw = $("#EmailSummaryContent").data("rawMarkdown") || $("#EmailSummaryContent").text();
        if (navigator.clipboard) {
            navigator.clipboard.writeText(raw);
            let original = $("#EmailSummaryCopyBtn").html();
            $("#EmailSummaryCopyBtn").html('<i class="bi bi-check-lg"></i> Copied!');
            setTimeout(function () {
                $("#EmailSummaryCopyBtn").html(original);
            }, 2000);
        }
    });

    $("#EmailSummaryDraftBtn").click(function () {
        closeEmailSummaryUI();
        openEmailDraftingUI("", "", "Draft reply based on recent emails...", "gmail");
    });

    // ===========================================================================
    //  WHATSAPP SUMMARY & DRAFTING MODALS
    // ===========================================================================

    eel.expose(openWhatsAppSummaryUI, 'openWhatsAppSummaryUI');
    function openWhatsAppSummaryUI(title, summary) {
        console.log("openWhatsAppSummaryUI triggered:", title);
        if (title) $("#WhatsAppSummaryTitle").text(title);
        let now = new Date();
        $("#WhatsAppSummaryTimestamp").text(now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }));

        let formattedHtml = formatMarkdownSummary(summary);
        $("#WhatsAppSummaryContent").html(formattedHtml);
        $("#WhatsAppSummaryContent").data("rawMarkdown", summary);

        // Hide other modals cleanly
        $("#EmailDraftingModal, #EmailSummaryModal, #WhatsAppDraftingModal")
            .attr("hidden", true).removeClass("active").css("display", "none").hide();
        $("#WhatsAppSummaryModal")
            .removeAttr("hidden").addClass("active").css("display", "flex").show();
    }

    eel.expose(closeWhatsAppSummaryUI, 'closeWhatsAppSummaryUI');
    function closeWhatsAppSummaryUI() {
        $("#WhatsAppSummaryModal").attr("hidden", true).removeClass("active").css("display", "none").hide();
    }

    eel.expose(openWhatsAppDraftingUI, 'openWhatsAppDraftingUI');
    function openWhatsAppDraftingUI(to, body) {
        $("#WhatsAppModalTo").val(to || "");
        $("#WhatsAppModalBody").val(body || "");
        $("#WhatsAppModalRefine").val("");

        $("#EmailDraftingModal, #EmailSummaryModal, #WhatsAppSummaryModal")
            .attr("hidden", true).removeClass("active").css("display", "none").hide();
        $("#WhatsAppDraftingModal")
            .removeAttr("hidden").addClass("active").css("display", "flex").show();
    }

    eel.expose(closeWhatsAppDraftingUI, 'closeWhatsAppDraftingUI');
    function closeWhatsAppDraftingUI() {
        $("#WhatsAppDraftingModal").attr("hidden", true).removeClass("active").css("display", "none").hide();
    }

    // WhatsApp Summary Button Actions
    $("#WhatsAppSummaryCloseBtn, #WhatsAppSummaryDismissBtn").click(function () {
        closeWhatsAppSummaryUI();
    });

    $("#WhatsAppSummaryCopyBtn").click(function () {
        let raw = $("#WhatsAppSummaryContent").data("rawMarkdown") || $("#WhatsAppSummaryContent").text();
        if (navigator.clipboard) {
            navigator.clipboard.writeText(raw);
            let original = $("#WhatsAppSummaryCopyBtn").html();
            $("#WhatsAppSummaryCopyBtn").html('<i class="bi bi-check-lg"></i> Copied!');
            setTimeout(function () {
                $("#WhatsAppSummaryCopyBtn").html(original);
            }, 2000);
        }
    });

    $("#WhatsAppSummaryReplyBtn").click(function () {
        closeWhatsAppSummaryUI();
        openWhatsAppDraftingUI("", "");
    });

    $("#WhatsAppSummaryOpenBtn").click(function () {
        eel.openWhatsAppDesktopApp()();
    });

    // WhatsApp Quick Message Button Actions
    $("#WhatsAppDraftCloseBtn, #WhatsAppModalCancelBtn").click(function () {
        closeWhatsAppDraftingUI();
    });

    $("#WhatsAppModalCopyBtn").click(function () {
        let bodyText = $("#WhatsAppModalBody").val();
        if (navigator.clipboard) {
            navigator.clipboard.writeText(bodyText);
            let originalText = $("#WhatsAppModalCopyBtn").html();
            $("#WhatsAppModalCopyBtn").html('<i class="bi bi-check-lg"></i> Copied!');
            setTimeout(function () {
                $("#WhatsAppModalCopyBtn").html(originalText);
            }, 2000);
        }
    });

    $("#WhatsAppModalSendBtn").click(function () {
        let to = $("#WhatsAppModalTo").val();
        let body = $("#WhatsAppModalBody").val();
        if (!body.trim()) {
            alert("Please type a message before sending.");
            return;
        }
        eel.sendWhatsAppDirectMessage(to, body)();
        closeWhatsAppDraftingUI();
    });

    // AI Refine for WhatsApp messages
    $("#WhatsAppModalRefineBtn").click(function () {
        let instruction = $("#WhatsAppModalRefine").val();
        if (!instruction) return;

        let originalBody = $("#WhatsAppModalBody").val();
        let recipient = $("#WhatsAppModalTo").val();

        $("#WhatsAppModalRefineBtn").html('<span class="spinner-border spinner-border-sm" role="status"></span> Refining...');
        $("#WhatsAppModalRefineBtn").attr("disabled", true);

        let refinePrompt = `Refine this WhatsApp message for recipient "${recipient}" based on this instruction: "${instruction}".\nOriginal Message:\n${originalBody}\n\nReturn ONLY the improved message body, without extra commentary or quotes.`;

        eel.queryClaudeInApp(refinePrompt)(function (response) {
            $("#WhatsAppModalRefineBtn").html('<i class="bi bi-arrow-repeat"></i> Refine');
            $("#WhatsAppModalRefineBtn").removeAttr("disabled");
            if (response && response.trim()) {
                $("#WhatsAppModalBody").val(response.trim());
                $("#WhatsAppModalRefine").val("");
            }
        });
    });

});