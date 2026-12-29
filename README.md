# AutoShutdown for Deluge 2.2

Automatically shut down, restart, suspend or hibernate the computer running Deluge when downloads finish. Configure it in the GTK3 desktop app.

**[Download AutoShutdown 2.2.1 (.egg)](https://raw.githubusercontent.com/sbr992/autoshutdown/master/AutoShutdown-2.2.1.egg)** · [Original project](https://github.com/cas--/autoshutdown)

This unofficial port of AutoShutdown 1.5.0 is ready for testing. The packaged code passed simulated tests. Live Deluge integration and operating system power actions still need testing.

## Install or upgrade

1. Download the linked file and keep its `.egg` extension. Leave the archive intact.
2. If upgrading, disable the old plugin. Close Deluge and move the old AutoShutdown egg out of the plugins directory. Common locations are `%APPDATA%\deluge\plugins` on Windows and `~/.config/deluge/plugins` on Linux.
3. Start Deluge and open **Edit → Preferences → Plugins → Install Plugin**. Select the egg, tick **AutoShutdown**, then click **Apply**.
4. Reopen Preferences and select **AutoShutdown** in the left sidebar. Restart Deluge if the page is missing.
5. Review the settings, tick **Enable automatic power actions**, and click **Apply**. Actions start disabled on first install or migration.

**Remote daemon users:** Install the same egg on the desktop and the daemon. You need administrator access in Deluge to change the settings. The **daemon computer** performs the action, even when the desktop is elsewhere. There is no Web UI settings page.

## Choose when to act

| Setting | Default | Effect |
| --- | --- | --- |
| Action | Shut down | Also supports restart and, where available, suspend or hibernate. |
| Wait for all downloads | On | Paused, queued and errored incomplete torrents block the action. Completed seeds can keep uploading until the action runs. Turning this off allows any completion to trigger a power action during other downloads. |
| Delay | 60 seconds | Set 0 to 86,400 seconds. The plugin checks the queue about one second after completion before starting the delay. |
| Cancel countdown on new activity | On | Adding a torrent or starting or resuming a download cancels the countdown. Another finish event can start a new one. |
| Run once | On | Disarms before sending the power request, even if the OS rejects it. Turn off for repeated use. |

**To cancel during the delay**, clear **Enable automatic power actions** and click **Apply**. This cannot recall a request already sent to the operating system. There is no countdown popup. Save your work before testing.

## Requirements and troubleshooting

- Target platforms are Windows with Windows PowerShell and Linux with systemd and `/usr/bin/systemctl`. The daemon account needs permission for the selected operation. Hardware support alone does not guarantee permission. macOS is unsupported.
- If the panel is missing, check both plugin installations for old copies and restart the daemon and desktop. Open the desktop Preferences sidebar to find the page.
- An empty queue at startup does nothing. A download must finish while actions are enabled. Check for paused or incomplete torrents and check the daemon log for power request errors.
- To report a problem, include your OS, Deluge and Python versions, local or remote daemon setup, selected options and relevant log lines. Remove private information first.

## Build and test

From a clean checkout with Python 3 and setuptools providing `bdist_egg`, run the following commands. The second command makes a portable filename and includes the license and build script. The egg contains Python source alongside bytecode.

```sh
python setup.py bdist_egg
python -c "import pathlib, shutil, zipfile; p='AutoShutdown-2.2.1.egg'; shutil.copyfile(next(pathlib.Path('dist').glob('AutoShutdown-2.2.1-py*.egg')),p); z=zipfile.ZipFile(p,'a',zipfile.ZIP_DEFLATED); z.write('LICENSE'); z.write('setup.py'); z.close()"
python check.py
```

The test harness loads the egg with simulated Deluge services and widgets. It checks registration, configuration, download states, cancellation and one-time behaviour without calling system power commands.

## Credits and license

Based on [cas--/autoshutdown 1.5.0](https://github.com/cas--/autoshutdown/tree/1.5.0) by Calum Lind, Ray Chen and contributors. This community port adds Python 3 and GTK3 support, delay and cancellation settings, restart and revised power handling. See [GPL v3](LICENSE) and the original notices in the source files.
