import sys, types, zipfile, importlib, configparser
from unittest.mock import Mock
egg='AutoShutdown-2.2.1.egg'
sys.path.insert(0,egg)
z=zipfile.ZipFile(egg)
assert z.testzip() is None
ep=configparser.ConfigParser()
ep.read_string(z.read('EGG-INFO/entry_points.txt').decode())
for name in ['deluge','deluge.plugins','deluge.plugins.init','deluge.plugins.pluginbase','deluge.core','deluge.core.rpcserver','deluge.configmanager','deluge.ui','deluge.ui.client','twisted','twisted.internet']:
    sys.modules[name]=types.ModuleType(name)
class Init:
    def __init__(self,name):self.plugin=self._plugin_cls()
class Config(dict):
    config=property(lambda self:self)
    def save(self): pass
class Timer:
    def __init__(self,seconds,fn):self.seconds,self.fn,self.ok=seconds,fn,True
    def active(self):return self.ok
    def cancel(self):self.ok=False
    def run(self):
        assert self.ok
        self.ok=False
        self.fn()
calls=[]
def defer(fn,action):
    calls.append(action)
    return types.SimpleNamespace(addCallbacks=lambda done,fail:done(None))
sys.modules['twisted.internet'].reactor=types.SimpleNamespace(callLater=Timer)
sys.modules['twisted.internet'].threads=types.SimpleNamespace(deferToThread=defer)
sys.modules['deluge.plugins.init'].PluginInitBase=Init
sys.modules['deluge.plugins.pluginbase'].CorePluginBase=object
sys.modules['deluge.plugins.pluginbase'].Gtk3PluginBase=object
sys.modules['deluge.core.rpcserver'].export=lambda auth_level:lambda fn:fn
sys.modules['deluge.configmanager'].ConfigManager=lambda n,d:Config(d)
sys.modules['deluge.ui.client'].client=Mock()
manager=Mock()
manager.torrents={}
sys.modules['deluge'].component=types.SimpleNamespace(get=lambda key:manager)
def entry(group):
    module,cls=ep['deluge.plugin.'+group]['AutoShutdown'].split(':')
    obj=importlib.import_module(module)
    assert egg in obj.__file__
    return getattr(obj,cls)('AutoShutdown').plugin
c=entry('core')
import autoshutdown.core as core
core.supported=lambda:list(core.ACTIONS)
c.enable()
c.finished('x')
assert not c.timer
cfg=c.get_config()
cfg.pop('actions')
cfg.update(enabled=True)
c.set_config(cfg)
for state in ['Queued','Paused','Downloading','Checking','Error']:
    manager.torrents={'b':types.SimpleNamespace(get_status=lambda fields:dict(state=state,is_finished=False))}
    c.finished('x')
    c.timer.run()
    assert not c.timer and not calls
manager.torrents.clear()
c.finished('x')
c.timer.run()
assert c.timer.seconds==60
t=c.timer
c.added('y',False)
assert not t.active()
for action in core.ACTIONS:
    c.set_config(dict(cfg,system_state=action))
    c.finished('a')
    c.timer.run()
    c.timer.run()
    assert not c.cfg['enabled'] and calls[-1]==action
assert len(calls)==4
c.set_config(dict(cfg,once=False))
c.finished('a')
c.timer.run()
c.timer.run()
assert c.cfg['enabled']
c.finished('a')
t=c.timer
c.disable()
assert not t.active()
print('Core scenarios passed',calls)
try:
    import gi
    gi.require_version('Gtk','3.0')
except ImportError:
    sys.modules['gi.repository']=types.SimpleNamespace(Gtk=Mock())
ui=entry('gtk3ui')
import autoshutdown.gtk3ui as gui
if 'gi' in sys.modules:
    for widget,methods in [('ComboBoxText','append remove_all set_active_id get_active_id'),('Label','set_line_wrap set_xalign set_max_width_chars'),('SpinButton','new_with_range get_value_as_int')]:
        assert all(hasattr(getattr(gui.Gtk,widget),m) for m in methods.split())
    print('GTK3 methods verified')
gui.Gtk=Mock()
gui.Gtk.CheckButton.side_effect=lambda **kw:Mock()
ui.enable()
manager.add_page.assert_called_once_with('AutoShutdown',ui.page)
ui.populate(c.get_config())
for k,v in ui.checks.items():v.get_active.return_value=cfg[k]
ui.action.get_active_id.return_value='restart'
ui.delay.get_value_as_int.return_value=90
ui.apply()
gui.client.autoshutdown.set_config.assert_called_once_with(dict(cfg,system_state='restart',delay=90))
ui.disable()
print('Panel registration, preferences and removal passed')
