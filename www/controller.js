$(document).ready(function () {

    // Display Speak Message
    eel.expose(DisplayMessage)
    function DisplayMessage(message) {

        $(".siri-message li:first").text(message);
        $('.siri-message').textillate('start');

    }

    // Display hood
    eel.expose(ShowHood)
    function ShowHood() {
        $("#Oval").attr("hidden", false);
        $("#SiriWave").attr("hidden", true);
    }

    eel.expose(senderText)
    function senderText(message) {
        var chatBox = document.getElementById("chat-canvas-body");
        if (message.trim() !== "") {
            chatBox.innerHTML += `<div class="row justify-content-end mb-4">
            <div class = "width-size">
            <div class="sender_message">${message}</div>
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
            <div class="receiver_message">${message}</div>
            </div>
        </div>`; 
    
            // Scroll to the bottom of the chat box
            chatBox.scrollTop = chatBox.scrollHeight;
        }
        
    }

    
    // Hide Loader and display Face Auth animation
    eel.expose(hideLoader)
    function hideLoader() {

        $("#Loader").attr("hidden", true);
        $("#FaceAuth").attr("hidden", false);

    }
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
    eel.expose(openEmailDraftingUI)
    function openEmailDraftingUI(to, subject, body, service = "gmail") {
        $("#EmailModalTo").val(to);
        $("#EmailModalSubject").val(subject);
        $("#EmailModalBody").val(body);
        $("#EmailModalService").val(service);
        $("#EmailModalRefine").val("");
        $("#EmailDraftingModal").removeAttr("hidden");
    }

    eel.expose(closeEmailDraftingUI)
    function closeEmailDraftingUI() {
        $("#EmailDraftingModal").attr("hidden", true);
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


});