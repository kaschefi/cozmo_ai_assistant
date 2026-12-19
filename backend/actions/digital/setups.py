import os
import webbrowser
import asyncio
import glob
from core.routing.layer1.registry import reflex_registry
from core.routing.layer2.tool_vector_db import tool_rag_registry
from actions.physical.speak import respond

tool_rag_registry.register_tool_schema(
    name="setup_gaming",
    description="Launches PC video game applications (Steam, Counter-Strike, Discord) to play video games on the laptop."
)
tool_rag_registry.register_tool_schema(
    name="setup_study",
    description="Workstation launcher: Opens browser tabs for Moodle and NotebookLM. Use ONLY when the user explicitly commands to start study mode, prepare laptop for study, open study tabs, or launch study setup. Never use for answering questions or queries about requirements, documents, or knowledge."
)
tool_rag_registry.register_tool_schema(
    name="setup_coding",
    description="Workstation IDE launcher: Launches PyCharm IDE and opens browser tabs for GitHub and coding resources. Use ONLY when the user explicitly asks to start coding mode, prepare workstation for coding, open PyCharm, or launch the programming environment."
)

@reflex_registry.reflex(
    "setup_gaming",
    [
        "set my laptop for gaming",
        "gaming mode",
        "open steam and discord",
        "time to game",
        "prepare for gaming",
        "setups game",
        "gaming work",
        "launch steam and discord for game time",
        "prepare for gaming mode",
        "set it for gaming",
    ],
    score_threshold=0.80
)
async def setup_gaming(mute: bool = False):
    """Launches gaming applications like Steam and Discord."""
    await respond("Launching gaming setup...", mute=mute)
    try:
        import subprocess
        # os.startfile is the most native way to open URIs and apps on Windows
        await asyncio.to_thread(os.startfile, "steam://")
        await asyncio.to_thread(os.startfile, "steam://rungameid/730")
        # Launch Discord without invoking a shell
        discord_path = os.path.expandvars(r"%LocalAppData%\Discord\Update.exe")
        await asyncio.to_thread(
            subprocess.Popen,
            [discord_path, "--processStart", "Discord.exe"],
            shell=False,
        )
        msg = "Gaming setup launched successfully."
        await respond(msg, mute=mute)
        return msg
    except Exception as e:
        err = f"Error launching gaming setup: {e}"
        await respond(err, mute=mute)
        return err

@reflex_registry.reflex(
    "setup_study",
    [
        "set it for study",
        "study mode",
        "time to study",
        "i want to study",
        "start studying",
        "prepare my laptop for study",
        "open my study tabs",
        "study work",
        "setups study",
        "open my moodle and study tabs",
        "prepare for studying mode",
        "set my laptop for study",
        "get my workstation ready for my homework session",
        "open up Moodle and NotebookLM so I can review notes",
        "configure my screen for university study mode",
    ],
    score_threshold=0.80
)
async def setup_study(mute: bool = False):
    """Opens study-related websites."""
    await respond("Launching study setup...", mute=mute)
    try:
        # Open default browser with specified URLs
        webbrowser.open("https://www.youtube.com")
        webbrowser.open("https://notebooklm.google.com/")
        webbrowser.open("https://gemini.google.com/app")
        webbrowser.open("https://moodle.hcw.ac.at/")
        msg = "Study setup launched successfully."
        await respond(msg, mute=mute)
        return msg
    except Exception as e:
        err = f"Error launching study setup: {e}"
        await respond(err, mute=mute)
        return err

@reflex_registry.reflex(
    "setup_coding",
    [
        "set it for coding",
        "set my laptop for coding",
        "coding mode",
        "time to code",
        "prepare for coding",
        "setups code",
        "prepare my laptop for programming and open pycharm",
        "launch my coding setup with github and ide",
        "coding setup",
    ],
    score_threshold=0.80
)
async def setup_coding(mute: bool = False):
    await respond("Launching coding setup...", mute=mute)
    try:
        webbrowser.open("https://github.com/")
        webbrowser.open("https://www.youtube.com/")
        webbrowser.open("https://gemini.google.com/app")
        search_pattern = r"C:\Program Files\JetBrains\PyCharm*\bin\pycharm64.exe"
        matches = glob.glob(search_pattern)
        if not matches:
            msg = "Error: Could not find PyCharm in the JetBrains folder."
            await respond(msg, mute=mute)
            return msg
        latest_pycharm = sorted(matches)[-1]

        await respond(f"Launching PyCharm from: {latest_pycharm}", mute=mute)
        os.startfile(latest_pycharm)
        return f"Launching PyCharm from: {latest_pycharm}"
    except Exception as e:
        err = f"Error launching coding setup: {e}"
        await respond(err, mute=mute)
        return err

if __name__ == "__main__":
    asyncio.run(setup_coding())