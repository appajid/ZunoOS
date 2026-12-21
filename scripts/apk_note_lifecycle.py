"""Qualify the published Notepad APK using its Android share and launcher activities."""
import base64
import gzip
import re
import secrets
import shlex
import time
import xml.etree.ElementTree as ET

PACKAGE = "com.farmerbb.notepad"
APK = "/run/apk-qa/Notepad-3.0.6.apk"
HASH = "9184fd374c00d5b1246d0073750e13a9fd759c68fe8e4ba1b73be0c5d2e9b2d0"

def run(arch, output, cmd, capture, *, phase="lifecycle", expected_note=None, launched_from_desktop=False, after_read=None):
    if phase not in ("lifecycle", "seed", "read") or (phase == "read") != bool(expected_note):
        raise ValueError("Invalid Notepad test phase or baseline note")
    cmd("dmesg -n 1")
    def progress(msg):
        print(arch,msg,flush=True)
    def packages():
        return cmd("a cmd package list packages --user 0 "+PACKAGE).splitlines()
    def tree():
        # lxc-attach does not inherit the environment Android init gives its Java tools.
        # Use the running framework's class path, including this build's APEX modules.
        dump = r'''p=$(pidof system_server); for e in $(tr "\000" "\n" < /proc/$p/environ | grep -E "^(ANDROID_(ROOT|DATA|ART_ROOT|I18N_ROOT|TZDATA_ROOT)|BOOTCLASSPATH|DEX2OATBOOTCLASSPATH)="); do export "$e"; done; export EXTERNAL_STORAGE=/sdcard; rm -f /data/local/tmp/zuno-window.xml; exec uiautomator dump /data/local/tmp/zuno-window.xml'''
        # The emulated serial console also carries system logs. Keep XML transfers small.
        for attempt in range(3):
            try:
                cmd("a sh -c "+shlex.quote(dump)+" && a test -s /data/local/tmp/zuno-window.xml",timeout=100)
                break
            except RuntimeError as error:
                if attempt==2:
                    raise
                progress(f"Retrying UI snapshot after {error}")
                time.sleep(5)
        encoded=cmd("a cat /data/local/tmp/zuno-window.xml | gzip -c | base64 -w0")
        raw=gzip.decompress(base64.b64decode(encoded)).decode()
        return raw, list(ET.fromstring(raw).iter("node"))
    def labelled(nodes, text):
        return [n for n in nodes if text.casefold() in [n.get("text","").casefold(),n.get("content-desc","").casefold()]]
    def tap(node):
        x,y,r,b=map(int,re.findall(r"\d+",node.get("bounds")))
        cmd(f"a input tap {(x+r)//2} {(y+b)//2}")
        time.sleep(1)
    def visible(text, label, timeout=95):
        deadline=time.monotonic()+timeout
        list_retries=0
        while time.monotonic()<deadline:
            raw,nodes=tree()
            blocker = next((n.get("text", "").replace("’", "'") for n in nodes
                            if n.get("package") == "android" and n.get("text", "").replace("’", "'") in
                            ("System UI isn't responding", "Trebuchet isn't responding")), None)
            if blocker:
                wait_button=labelled(nodes,"Wait")
                if wait_button:
                    warning = "launcher-warning.xml" if blocker.startswith("Trebuchet") else "system-ui-warning.xml"
                    (output/warning).write_text(raw)
                    progress("Selected Wait for Android dialog: "+blocker)
                    tap(wait_button[0])
                    continue
            matches=labelled(nodes,text)
            if matches and (label!="reopened-note" or labelled(nodes,"Edit") or labelled(nodes,"Save")):
                (output/(label+".xml")).write_text(raw)
                return matches[0]
            # A background Android window can consume the first tap to take focus.
            # Retry only while the app still shows the exact note in its list.
            if (label=="reopened-note" and matches and matches[0].get("package")==PACKAGE
                    and labelled(nodes,"Search notes") and list_retries<3):
                list_retries+=1
                tap(matches[0])
                continue
            # Android framework and the app may display first-use notices.
            for word in ("OK","Got it","Continue","Close"):
                buttons=labelled(nodes,word)
                if word=="Close":
                    buttons=[n for n in buttons if n.get("text","").casefold()=="close"]
                if buttons:
                    tap(buttons[0])
                    break
            time.sleep(1)
        (output/(label+"-failed.xml")).write_text(raw)
        raise RuntimeError("Missing UI element "+text)
    def process():
        return cmd("a pidof "+PACKAGE,check=False)
    def resumed():
        result=cmd("a dumpsys activity activities | sed -n '/topResumedActivity/{p;}' | head -1")
        if PACKAGE+"/" not in result:
            raise RuntimeError("Unexpected foreground: "+result)
        return result
    def stop():
        if phase == "read" and launched_from_desktop:
            # Closing the last Android window can freeze the container. The Linux
            # guest sees its children's processes even when LXC cannot run pidof.
            cmd(f"pidof {PACKAGE} >/dev/null && a am force-stop {PACKAGE} || exit 1; "
                f"for i in $(seq 1 20); do pidof {PACKAGE} >/dev/null || exit 0; sleep 0.4; done; exit 1")
            return
        cmd("a am force-stop "+PACKAGE)
        for _ in range(20):
            if not process():
                return
            time.sleep(.4)
        raise RuntimeError("App process remained after force-stop")
    ident="package:"+PACKAGE
    if launched_from_desktop:
        resumed()
        if ident not in packages():
            raise RuntimeError("Launched package is missing")
    elif phase != "read":
        if ident in packages():
            raise RuntimeError("Expected a fresh app installation")
        if arch=="amd64":
            # On a translated CPU, first-boot broadcasts can still be running after the launcher appears.
            if "wait-for-broadcast-idle" in cmd("a cmd activity help | grep -F wait-for-broadcast-idle",check=False):
                progress("Waiting for Android's first-boot broadcast queue")
                cmd("a timeout 100 cmd activity wait-for-broadcast-idle",timeout=120,check=False)
        progress("Installing publisher APK")
        install=cmd("a cmd package install -S 2339700 <"+APK,timeout=250)
        if "Success" not in install.splitlines() or ident not in packages():
            raise RuntimeError("Package installation failed: "+install)
    elif ident not in packages():
        raise RuntimeError("Saved installation missing after slot transition")
    versions=cmd("a dumpsys package "+PACKAGE+" | grep -m1 versionName=")
    if "versionName=3.0.6" not in versions:
        raise RuntimeError(versions)
    apk_path=cmd("a cmd package path "+PACKAGE).removeprefix("package:")
    if cmd("a sha256sum "+shlex.quote(apk_path)).split()[0]!=HASH:
        raise RuntimeError("Installed APK digest mismatch")
    oldpid = None
    edit_activity = None
    note = expected_note
    if phase != "read":
        note="Zuno-"+arch+"-"+secrets.token_hex(4)
        (output/"note.txt").write_text(note+"\n")
        if launched_from_desktop:
            progress("Creating a note in the desktop-launched app")
            visible("Search notes","initial-note-list")
            _,nodes=tree()
            buttons=[n for n in nodes if n.get("package")==PACKAGE and n.get("class")=="android.widget.Button"
                     and n.get("clickable")=="true" and not n.get("content-desc")]
            if not buttons:
                raise RuntimeError("New note button missing")
            bottom=lambda n: int(re.findall(r"\d+",n.get("bounds"))[-1])
            tap(max(buttons,key=bottom))
            visible("New Note","blank-note")
            _,fields=tree()
            edit=next(n for n in fields if n.get("class")=="android.widget.EditText" and n.get("package")==PACKAGE)
            tap(edit)
            cmd("a input text "+note)
        else:
            progress("Opening Android share editor")
            cmd("a am start -W -a android.intent.action.SEND -t text/plain --es android.intent.extra.TEXT "+note+" -n "+PACKAGE+"/.activity.NoteEditActivity")
        visible(note,"editor")
        oldpid=process()
        if not oldpid:
            raise RuntimeError("App process was absent")
        edit_activity=resumed()
        capture("notepad-editor")
        tap(visible("Save","save-control"))
        time.sleep(1.5)
        raw,nodes=tree()
        if labelled(nodes,"Save") and any("save changes" in n.get("text","").lower() or "save your changes" in n.get("text","").lower() for n in nodes):
            tap(labelled(nodes,"Save")[0])
        if launched_from_desktop:
            for _ in range(8):
                raw,nodes=tree()
                (output/"after-save.xml").write_text(raw)
                if labelled(nodes,note) and (labelled(nodes,"Search notes") or labelled(nodes,"Edit")):
                    break
                # The app can present a confirmation over the editor. Address
                # the dialog text button instead of the toolbar behind it.
                confirms=[n for n in nodes if n.get("text","").casefold() in ("save","yes","ok")]
                if confirms: tap(confirms[-1])
                elif labelled(nodes,"Save") and labelled(nodes,"New Note"):
                    tap(labelled(nodes,"Save")[0])
                else:
                    break
            # The authoritative persistence check reads the exact text after power-off.
        else:
            # Wait for the app's successful save to finish its standalone editor activity.
            for _ in range(35):
                activity=cmd("a dumpsys activity activities | sed -n '/topResumedActivity/{p;}' | head -1",check=False)
                if PACKAGE+"/" not in activity:
                    break
                time.sleep(.5)
            else:
                raise RuntimeError("Standalone editor did not finish saving")
    if launched_from_desktop and phase=="seed":
        cmd("a test -d /data/user/0/"+PACKAGE)
        stop()
        cmd("systemctl stop zuno-android-settings.service && sync")
        return dict(package=PACKAGE, version="3.0.6", apk_sha256=HASH, note=note, editor_activity=edit_activity)
    progress("Reading note from the desktop-launched app" if launched_from_desktop else "Force-stopping and reopening without supplying note text")
    if not launched_from_desktop:
        stop()
        launch = "a am start -W -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n "+PACKAGE+"/.MainActivity"
        try:
            cmd(launch)
        except RuntimeError as error:
            if "Failure calling service activity: Broken pipe" not in str(error):
                raise
            progress("Android Activity Manager disconnected during launch; waiting for the framework")
            cmd('for i in $(seq 1 60); do [ "$(a getprop sys.boot_completed)" = 1 ] && a cmd activity get-current-user | grep -qx 0 && exit 0; sleep 2; done; exit 1',timeout=170)
            cmd(launch)
    tap(visible(note,"reopened-list"))
    node=visible(note,"reopened-note")
    if node.get("package")!=PACKAGE:
        raise RuntimeError("Reopened text belongs to another package")
    newpid=process()
    if not newpid or newpid==oldpid:
        raise RuntimeError("Process relaunch was not verified")
    view_activity=resumed()
    capture("notepad-reopened")
    receipt = dict(package=PACKAGE, version="3.0.6", apk_sha256=HASH, guest=arch, note=note,
                   editor_pid=oldpid, reopened_pid=newpid, editor_activity=edit_activity,
                   reopened_activity=view_activity, installed_apk_digest_matched=True,
                   note_verified_in_reopened_app=True)
    if phase=="read" and after_read is not None:
        after_read()
    if phase in ("seed", "read"):
        cmd("a test -d /data/user/0/"+PACKAGE)
        stop()
        cmd("systemctl stop zuno-android-settings.service && sync")
        return dict(receipt, phase=phase, uninstalled=False)
    progress("Uninstalling and checking package and private storage")
    data="/data/user/0/"+PACKAGE
    cmd("a test -d "+data)
    result=cmd("a cmd package uninstall "+PACKAGE)
    if result!="Success" or ident in packages() or process():
        raise RuntimeError("Uninstall verification failed: "+result)
    cmd("a test ! -e "+data)
    cmd("systemctl stop zuno-android-settings.service && ! systemctl is-active --quiet zuno-android-settings.service && ! grep -lx system_server /proc/[0-9]*/comm >/dev/null 2>&1")
    return dict(receipt, uninstalled=True, private_data_removed=True)
