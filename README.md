# AutoShutdown for Deluge 2.2

**[Download AutoShutdown 2.4 (.egg)](https://raw.githubusercontent.com/sbr992/autoshutdown/master/AutoShutdown-2.4.egg)** · [Installation](#installation) · [Build from source](#build-from-source) · [Changelog](CHANGELOG.md)

I updated [the original AutoShutdown plugin](https://github.com/cas--/autoshutdown) for Deluge 2.2 so my PC can shut down when the last download finishes. I also wanted a chance to stop it if I was still at the computer. That’s what the countdown is for.

<img src="docs/countdown.webp" width="460" alt="AutoShutdown with 37 seconds remaining, a progress bar, Cancel and Shut down now">

Click **Cancel** or close the countdown window to skip this shutdown. **Shut down now** skips the rest of the delay. If you leave it alone, the selected action runs when the timer reaches zero.

I’ve used the countdown and automatic shutdown on Windows with Deluge 2.2. Linux support is included, but I can only confirm the Windows setup shown here. I’ve redrawn the two examples from my screenshots so the labels are easier to read. The plugin version is **2.4**. The **2.2** in the title is the version of Deluge it’s built for.

## Installation

1. Download [AutoShutdown-2.4.egg](https://raw.githubusercontent.com/sbr992/autoshutdown/master/AutoShutdown-2.4.egg). Keep the file as it is, with the `.egg` extension.
2. In the Deluge desktop app, open **Edit → Preferences → Plugins → Install Plugin** and select the file.
3. Tick **AutoShutdown** in the plugin list and click **Apply**.
4. Reopen Preferences. Select **AutoShutdown** in the left sidebar. If it’s missing, restart Deluge.
5. Choose an action and a delay, tick **Enable automatic power actions** and click **Apply**. On a fresh install, automatic actions start off.

**Upgrading from an older version?** Disable the old plugin, close Deluge completely and move the old AutoShutdown egg out of your plugins folder before following the steps above. Keep `autoshutdown.conf` to retain your preferences. Check the settings again before starting a download. Delays below five seconds are raised to five seconds.

| Default plugins folder | Location |
| --- | --- |
| Windows | `%APPDATA%\deluge\plugins` |
| Linux | `~/.config/deluge/plugins` |

**Using a remote daemon?** The computer running `deluged` is the one that shuts down. Install the same egg on both the desktop and the daemon, then restart both. You’ll need administrator access in Deluge to save settings or control the countdown. Keep the desktop app connected to see the warning. Closing a thin client can leave the daemon timer running. There’s no Web UI preferences page.

## My settings

<img src="docs/preferences.webp" width="840" alt="Deluge AutoShutdown preferences with Shut down selected, a 60-second delay and Run once enabled">

I use **Wait for all downloads**, a **60-second delay** and **Run once**. That gives me a minute to cancel and means I won’t accidentally shut down the PC the next time I download something.

### Try it without shutting down

- **Preview countdown** opens a ten-second example. Both buttons just close the preview. It works even with automatic actions off.
- **Notify only** lets you try the whole process with a real download. Tick it, enable automatic actions and click **Apply** before starting a new download. You’ll get the countdown and no power request. When you’re ready to use shutdown, untick **Notify only**, check that automatic actions are enabled and click **Apply** again.

A preview doesn’t cancel a real shutdown that’s already scheduled. Use **Cancel** on the live countdown to stop it.

### What each option does

| Option | How it works |
| --- | --- |
| Action | Shut down, restart, suspend or hibernate. Available choices depend on the daemon computer. |
| Delay in seconds | Choose from 5 seconds to 24 hours. The default is 60 seconds. |
| Wait for all downloads | Paused, queued and other incomplete downloads can hold up the countdown. Completed seeds can keep uploading. Turn this off only if you want any single completion to trigger the action while other downloads are running. |
| Cancel countdown when a download starts or is added | Stops the current countdown if you add a torrent or another download starts. A later completion can start a new countdown. |
| Run once | Switches off automatic actions when the timer expires or you choose the immediate action. This also applies in Notify only mode and if the operating system refuses the request. Cancelling a countdown leaves the plugin armed. |
| Play a system sound | Plays a single alert when the countdown opens. It uses your system sound settings. |

The status line below the preview button shows whether the plugin is ready, watching downloads or waiting for the queue. Alongside Deluge’s completion event, the plugin checks active downloads every two seconds to catch the switch to seeding. It also retries while Deluge updates the queue or moves completed files.

## Troubleshooting

**Nothing happened when a download finished.** Check the status line and **Enable automatic power actions** first, especially if you used **Run once**. A torrent that was already seeding when you enabled the plugin won’t start a countdown. Check for paused or queued downloads, then try a new download with **Notify only** enabled.

**The countdown appeared but the PC stayed on.** Check **Notify only** and the daemon log. Windows uses the built-in shutdown command and Windows PowerShell for sleep and hibernation. Linux uses systemd through `/usr/bin/systemctl`. The daemon account needs permission to run the selected action without an interactive prompt. macOS isn’t supported.

**The page is missing or the monitor is unavailable.** Make sure only one AutoShutdown egg is installed in each plugins folder. Restart Deluge and any separate daemon. Check that both are using the same plugin version.

If you find a problem, please include your OS, Deluge version, selected options, the status message and whether you use a remote daemon. Remove personal details from any logs or screenshots before sharing them.

## Build from source

You only need these steps if you want to build your own egg. I used Python 3.12 and setuptools 84.2.1. The build script uses a temporary folder, so old build files won’t be picked up.

If you downloaded the source ZIP, extract it, open a terminal in the folder containing `setup.py` and skip to your operating system below. Otherwise, clone the fork first.

```sh
git clone https://github.com/sbr992/autoshutdown.git
cd autoshutdown
```

**Windows (PowerShell)**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install setuptools==84.2.1
.\.venv\Scripts\python.exe build_egg.py
.\.venv\Scripts\python.exe check.py
```

**Linux**

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install setuptools==84.2.1
.venv/bin/python build_egg.py
.venv/bin/python check.py
```

The build replaces `AutoShutdown-2.4.egg` in the project folder. Install it using the steps above. The checks load that egg with simulated Deluge services and power actions. They won’t shut down your machine.

## Credits and licence

Thanks to Calum Lind, Ray Chen and the other contributors to [cas--/autoshutdown](https://github.com/cas--/autoshutdown). I based this fork on version 1.5.0. The original notices are in the source files. See the [GNU GPL v3 licence](LICENSE).
