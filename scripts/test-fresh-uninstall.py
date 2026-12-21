"""Verify the guided installer, launcher and uninstall choices on ordinary desktop boots."""
import argparse
import json
from pathlib import Path
import runpy
import time
from PIL import Image

scripts = Path(__file__).resolve().parent
lab = runpy.run_path(str(scripts/'provision-fresh-uninstall.py'))
desktop = runpy.run_path(str(scripts/'fresh-apps-ui.py'))
sha = lab['support']['sha']


def observe(ui, name, predicate, timeout=100):
    end = time.monotonic() + timeout
    while True:
        text = ' '.join(ui.snap(name).lower().split())
        if predicate(text):
            return text
        if time.monotonic() > end:
            raise RuntimeError(f'{name}: unexpected screen: {text}')
        time.sleep(2)


def launcher_icon(ui, android, expected, label):
    box = (679,400,711,431) if android else (193,195,227,227)
    color = (31,117,97) if android else (36,84,148)
    def matches(text):
        with Image.open(ui.out/(label+'.png')) as screen:
            pixels = screen.convert('RGB').crop(box).get_flattened_data()
            count = sum(max(abs(a-b) for a,b in zip(pixel,color)) <= 2 for pixel in pixels)
        return 'applications' in text and (count > 250) == expected
    observe(ui,label,matches,30)


def saved_help(text):
    # OCR may omit the hyphen or insert a space in the tablet tutorial.
    normalized = ' '.join(text.lower().replace('-', ' ').split())
    return ('to edit a saved note' in normalized or 'double tap' in normalized
            or 'doubletap' in normalized)


def dismiss(ui, label):
    # Android's tutorial dialogs accept keyboard focus before some pointer events.
    for attempt in range(5):
        text = ui.snap(label).lower()
        if 'close' not in text and 'welcome to' not in text and not saved_help(text):
            return
        if attempt == 4:
            raise ValueError('The Notepad tutorial dialog remained visible')
        ui.q.key('tab')
        ui.q.key('ret')
        time.sleep(1.5)


def seed_note(ui, note):
    observe(ui,'first-launch',lambda t:'welcome to notepad' in t or 'no notes found' in t)
    dismiss(ui,'welcome')
    ui.click(962,706)
    observe(ui,'editor',lambda t:'type to add text' in t)
    ui.click(554,156)
    time.sleep(2)
    for char in note:
        ui.type_text(char)
        time.sleep(.12)
    observe(ui,'typed',lambda t:note in t)
    ui.click(871,92)
    observe(ui,'save-confirmation',lambda t:note in t and (saved_help(t) or 'no notes found' in t))
    dismiss(ui,'saved-help')
    observe(ui,'saved',lambda t:note in t)


def run(arch, app, phase, label, parent):
    android = app == 'notepad'
    note = 'maple river ' + ('east' if arch == 'arm64' else 'west')
    baseline = json.loads((lab['reports']/arch/'provision/verified.json').read_text())
    if phase == 'seed' and (parent != 'fresh' or sha(Path(baseline['disk'])) != baseline['disk_sha256']):
        raise ValueError('Fresh provisioned image mismatch')
    if phase != 'seed':
        previous = json.loads((lab['reports']/arch/parent/'verified.json').read_bytes())
        if (previous['app'],previous['phase'],previous['arch']) != (app,'seed',arch):
            raise ValueError('Wrong app installation parent')
    def verify_archive(ui):
        observe(ui,'archive-list',lambda t:'extract' in t and 'favorites' in t)
        if phase != 'delete':
            with Image.open(ui.out/'archive-list.png') as shot:
                image=shot.convert('RGB')
                top=next(y for y in range(35,350) if image.getpixel((500,y))==(128,128,128))
            ui.click(162,top+148)
            ui.q.key('home')
            ui.q.key('ret')
            time.sleep(1.5)
            ui.snap('archive-opened')
    def test(ui):
        def apps():
            ui.event('ZUNO_DESKTOP PAGE id=4',lambda:ui.click(613,719))
            ui.guest.wait('ZUNO_M105 SNAPSHOT valid=1 status_request=1',timeout=65)
        if phase == 'seed':
            ui.install()
            launcher_icon(ui,android,True,'initial-icon')
            ui.launch()
            if android:
                seed_note(ui,note)
            else:
                verify_archive(ui)
            return
        apps()
        launcher_icon(ui,android,True,'launcher-before')
        ui.event('ZUNO_GUIDED REMOVE_REVIEW',lambda:ui.click(740,350) if android else ui.click(540,210))
        ui.snap('review-default')
        if phase == 'delete':
            ui.click(310,235)
        ui.snap('review-selected')
        ui.event('ZUNO_GUIDED REMOVED',lambda:ui.click(280,330),1100)
        launcher_icon(ui,android,False,'launcher-removed')
        ui.event('ZUNO_DESKTOP PAGE id=1',lambda:ui.click(405,719))
        apps()
        launcher_icon(ui,android,False,'launcher-refreshed')
        ui.install()
        launcher_icon(ui,android,True,'launcher-reinstalled')
        ui.launch()
        if android:
            observe(ui,'reopened-list',lambda t:note in t or 'welcome to notepad' in t or 'no notes found' in t)
            dismiss(ui,'reopened-help')
            if phase == 'keep':
                observe(ui,'retained-list',lambda t:note in t)
                ui.click(155,155)
                observe(ui,'retained-note',lambda t:note in t)
            else:
                observe(ui,'empty-list',lambda t:'no notes found' in t and note not in t)
        else:
            verify_archive(ui)
    desktop['exercise'](arch,app,label,parent,phase,location=(lab['disks'],lab['reports']),workflow=test)
    out=lab['reports']/arch/label
    (out/'verified.json').write_text(json.dumps(dict(arch=arch,app=app,phase=phase,parent=parent,
        disk=str(lab['disks']/arch/(label+'.qcow2')),note=note if android else None,
        root_sha256=baseline['root_sha256'],log_sha256=sha(out/'boot.log')),indent=2)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('arch',choices=['amd64','arm64'])
    parser.add_argument('app',choices=['7zip','notepad'])
    parser.add_argument('phase',choices=['seed','keep','delete'])
    parser.add_argument('label')
    parser.add_argument('parent')
    run(**vars(parser.parse_args()))
