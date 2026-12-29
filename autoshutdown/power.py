import ctypes
import os
import subprocess
import sys

ACTIONS = {'shutdown':'Shut down', 'restart':'Restart', 'suspend':'Suspend', 'hibernate':'Hibernate'}

def supported():
    if sys.platform == 'win32':
        power = ctypes.windll.powrprof
        return ['shutdown','restart'] + [
            key for key, fn in [('suspend',power.IsPwrSuspendAllowed),
                                ('hibernate',power.IsPwrHibernateAllowed)]
            if fn() & 255]
    if sys.platform.startswith('linux') and os.path.isfile('/usr/bin/systemctl'):
        result = ['shutdown','restart']
        try:
            with open('/sys/power/state') as f:
                states = f.read().split()
            if 'mem' in states or 'freeze' in states:
                result.append('suspend')
            if 'disk' in states:
                result.append('hibernate')
        except OSError:
            pass
        return result
    return []

def perform(action):
    if action not in supported():
        raise RuntimeError('Power action unavailable')
    if sys.platform == 'win32':
        root = os.path.join(os.environ['SystemRoot'], 'System32')
        if action in ('shutdown','restart'):
            cmd = [os.path.join(root,'shutdown.exe'), '/s' if action=='shutdown' else '/r', '/t','0']
        else:
            mode = 'Hibernate' if action=='hibernate' else 'Suspend'
            script = ('Add-Type -AssemblyName System.Windows.Forms -ErrorAction Stop\n'
                      'if (-not [System.Windows.Forms.Application]::SetSuspendState('
                      '[System.Windows.Forms.PowerState]::%s, $false, $false)) {exit 1}' % mode)
            cmd = [os.path.join(root,'WindowsPowerShell','v1.0','powershell.exe'),
                   '-NoProfile','-NonInteractive','-Command',script]
        subprocess.run(cmd,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
    else:
        verb = {'shutdown':'poweroff','restart':'reboot'}.get(action,action)
        subprocess.run(['/usr/bin/systemctl','--no-ask-password',verb],check=True)
