$(document).ready(function () {

    try { eel.init()(); } catch (e) { console.error("eel.init error:", e); }

    // Lite mode: Python tells us whether this laptop should use the light visual profile.
    try {
        if (eel.getAppStatus) {
            eel.getAppStatus()(function (s) { if (s && s.lite) document.body.classList.add("lite"); });
        }
    } catch (e) { console.warn("lite check skipped:", e); }

    try {
        if ($.fn && $.fn.textillate) {
            $('.text').textillate({
                loop: true,
                sync: true,
                in: { effect: "bounceIn" },
                out: { effect: "bounceOut" }
            });
        }
    } catch (e) {
        console.warn("textillate init skipped:", e);
    }

    // Siri configuration - Eco / Low-GPU Profile (starts stopped, only animates when speaking/listening)
    try {
        if (typeof SiriWave !== 'undefined') {
            var siriWave = new SiriWave({
                container: document.getElementById("siri-container"),
                width: 800,
                height: 200,
                style: "ios9",
                amplitude: "1",
                speed: "0.25",
                autostart: false
            });
            window.siriWaveInstance = siriWave;
        }
    } catch (e) {
        console.warn("SiriWave init skipped:", e);
    }

    // Siri message animation
    try {
        if ($.fn && $.fn.textillate) {
            $('.siri-message').textillate({
                loop: true,
                sync: true,
                in: { effect: "fadeInUp", sync: true },
                out: { effect: "fadeOutUp", sync: true }
            });
        }
    } catch (e) {
        console.warn("siri-message textillate skipped:", e);
    }

    // mic button click event

    $("#MicBtn").click(function () { 
        eel.playAssistantSound()
        $("#Oval").attr("hidden", true);
        $("#SiriWave").attr("hidden", false);
        if (window.siriWaveInstance) window.siriWaveInstance.start();
        eel.allCommands()()
    });


    function doc_keyUp(e) {
        // this would test for whichever key is 40 (down arrow) and the ctrl key at the same time

        if (e.key === 'j' && e.metaKey) {
            eel.playAssistantSound()
            $("#Oval").attr("hidden", true);
            $("#SiriWave").attr("hidden", false);
            if (window.siriWaveInstance) window.siriWaveInstance.start();
            eel.allCommands()()
        }
    }
    document.addEventListener('keyup', doc_keyUp, false);

    // to play assisatnt 
    function PlayAssistant(message) {

        // A file is attached: send the question to the file reader instead of the command router
        if (window.JarvisFiles && window.JarvisFiles.hasAttachment()) {
            window.JarvisFiles.ask(message || "");
            $("#chatbox").val("");
            ShowHideButton("");
            return;
        }

        if (message != "") {

            $("#Oval").attr("hidden", true);
            $("#SiriWave").attr("hidden", false);
            if (window.siriWaveInstance) window.siriWaveInstance.start();
            eel.allCommands(message);
            $("#chatbox").val("")
            $("#MicBtn").attr('hidden', false);
            $("#SendBtn").attr('hidden', true);

        }

    }

    // toogle fucntion to hide and display mic and send button 
    function ShowHideButton(message) {
        var hasFile = window.JarvisFiles && window.JarvisFiles.hasAttachment();
        if (message.length == 0 && !hasFile) {
            $("#MicBtn").attr('hidden', false);
            $("#SendBtn").attr('hidden', true);
        }
        else {
            $("#MicBtn").attr('hidden', true);
            $("#SendBtn").attr('hidden', false);
        }
    }

    window.JarvisShowHideButton = ShowHideButton;

    // key up event handler on text box
    $("#chatbox").keyup(function () {

        let message = $("#chatbox").val();
        ShowHideButton(message)
    
    });
    
    // send button event handler
    $("#SendBtn").click(function () {
    
        let message = $("#chatbox").val()
        PlayAssistant(message)
    
    });
    

    // enter press event handler on chat box
    $("#chatbox").keypress(function (e) {
        key = e.which;
        if (key == 13) {
            let message = $("#chatbox").val()
            PlayAssistant(message)
        }
    });




});