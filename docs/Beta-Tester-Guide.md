# ZunoOS 1.4 Beta · Tester guide

Thank you for testing ZunoOS. This beta is for **x86-64 PCs and laptops** (Intel or AMD).
It takes about 30 minutes to install and an hour or two of use to test.

## Before you start

**Installing ZunoOS erases the whole internal disk of the computer you install it on.**
Use a computer whose disk you can wipe, or copy everything you need off it first.

You need:

- A 64-bit Intel or AMD computer from about 2012 or later, with 4 GB of memory (8 GB is better)
  and a disk of at least 32 GB.
- A USB stick of 4 GB or more. It is erased too.
- Another computer to write the USB stick, and an internet connection (Wi-Fi or a cable).

## 1. Write the USB stick

Download `zunoos-1.4.0-beta.1-amd64-usb.img.xz` from the
[release page](https://github.com/appajid/zunoos/releases). You do not need to unpack it.

The easiest way, on Windows, macOS or Linux, is **balenaEtcher** (etcher.balena.io):
*Flash from file* → choose the downloaded file → *Select target* → your USB stick → *Flash*.

On Windows, **Rufus** works too: choose the file, and when asked, pick **DD image mode**.

## 2. Prepare the computer

Open the computer's firmware setup (often **F2**, **F1** or **Del** at power-on) and:

- Turn **Secure Boot off**. This beta's start-up files are not signed yet.
- Make sure the computer starts in **UEFI** mode (not "Legacy" or "CSM").

## 3. Start from the USB stick

Plug in the stick, power on, and press the start-up menu key straight away. Choose the USB stick.

| Maker | Key |
|---|---|
| Lenovo | F12 |
| Dell | F12 |
| HP | F9 (or Esc, then F9) |
| Acer | F12 |
| ASUS | F8 or Esc |
| MSI | F11 |

ZunoOS starts from the stick ("Try ZunoOS"). Nothing on the computer changes yet.
If the screen stays black, start again, hold **Esc** while ZunoOS starts, and choose
**Start ZunoOS with basic graphics**.

## 4. Try, then install

While trying from the stick, check Wi-Fi, sound and the screen. Then open **Install ZunoOS**
from the Dock and follow it: language, disk, your name and password. The password also
unlocks the disk at every start, so choose one you will remember.

When it finishes, remove the stick and restart.

## 5. What to test

Please try as many as you can and note what does not work:

- **Start-up:** the ZunoOS start screen, typing your password, reaching the desktop. Restart twice.
- **Wi-Fi, Bluetooth, sound** (speakers, headphones, volume keys), **brightness keys**, **battery**.
- **Sleep:** close the lid, open it, unlock with your password.
- **Linux apps:** App Center → Linux Apps → install one (for example GIMP or VLC).
- **Windows apps:** App Center → Windows Apps → Get 7-Zip or Notepad++. The first time, ZunoOS
  downloads Windows support (several hundred MB).
- **Android apps:** App Center → Android Apps → install one (for example Wikipedia).
- **Typing Indian languages:** Settings → Keyboard → Input Sources → Add… Then press
  **Ctrl+Space** and type (for example `namaste` in Hindi, Phonetic).
- **Dark mode:** Settings → Appearance → Dark. Open Files, Terminal and Firefox.
- **Backup:** Settings → Backup with a spare USB drive.
- **Printing,** if you have a printer: Settings → Printers.
- **Updates:** Settings → Software Update. We will publish an update during the beta;
  please install it when it appears.

## 6. Report what you find

Open an issue at **https://github.com/appajid/zunoos/issues/new/choose** and pick
**Beta report**. Please include:

- the computer's maker and model,
- what you did, what you expected, and what happened,
- a photo of the screen if something looks wrong.

For problems with hardware (Wi-Fi, sound, sleep), please also attach this file. Open
**Terminal** from the Dock and run:

```
journalctl -b > ~/zunoos-log.txt
```

The file `zunoos-log.txt` is in your home folder. It can contain your Wi-Fi network names;
look through it before attaching it if that matters to you.

## Known limits of this beta

- Secure Boot must be off.
- Scanning is not supported yet; printers that work without drivers do.
- Backups on a USB drive are not encrypted.
- There is no screen reader yet.
- Some Windows programs do not work under Wine; please report the ones you need.

Thank you!
