import sys, types, zipfile, importlib, configparser
from unittest.mock import Mock
egg='AutoShutdown-2.4.egg'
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
    assert not c.pending and not calls
    c.cancel()
    c.handled.clear()
manager.torrents.clear()
c.finished('x')
c.timer.run()
assert c.timer.seconds==60
t=c.timer
c.added('y',False)
assert not t.active()
for action in core.ACTIONS:
    c.set_config(dict(cfg,system_state=action))
    c.handled.clear()
    c.finished('a')
    c.timer.run()
    c.timer.run()
    assert not c.cfg['enabled'] and calls[-1]==action
assert len(calls)==4
c.set_config(dict(cfg,once=False))
c.handled.clear()
c.finished('a')
c.timer.run()
c.timer.run()
assert c.cfg['enabled']
c.handled.clear()
c.finished('a')
t=c.timer
c.disable()
assert not t.active()
print('Core scenarios passed',calls)
try:
    import gi
    gi.require_version('Gtk','3.0')
except ImportError:
    sys.modules['gi.repository']=types.SimpleNamespace(Gtk=Mock(),GLib=Mock())
ui=entry('gtk3ui')
import autoshutdown.gtk3ui as gui
if 'gi' in sys.modules:
    for widget,methods in [('ComboBoxText','append remove_all set_active_id get_active_id'),('Label','set_line_wrap set_xalign set_max_width_chars'),('SpinButton','new_with_range get_value_as_int')]:
        assert all(hasattr(getattr(gui.Gtk,widget),m) for m in methods.split())
    print('GTK3 methods verified')
gui.GLib=Mock()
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

gui.Gtk.Window=type('Window',(),{})
gui.Gtk.Dialog.side_effect=lambda **kw:Mock()
gui.Gtk.Label.side_effect=lambda **kw:Mock()
gui.Gtk.ProgressBar.side_effect=lambda:Mock()
class Reply:
    def __init__(self,v):self.v=v
    def addCallback(self,fn,*args):fn(self.v,*args);return self
    def addErrback(self,fn):return self
    def addCallbacks(self,ok,fail,callbackArgs=()):
        ok(self.v,*callbackArgs)
rpc=gui.client.autoshutdown
rpc.monitor.side_effect=lambda:Reply(c.monitor())
rpc.respond.side_effect=lambda key,choice:Reply(c.respond(key,choice))
c.enable()
c.set_config(cfg)
ui.enable()
ui.populate(c.get_config())
ui.action.get_active_id.return_value='shutdown'
ui.checks['sound'].get_active.return_value=True
start=len(calls)
for response in [gui.Gtk.ResponseType.ACCEPT,gui.Gtk.ResponseType.CANCEL]:
    ui.preview(None)
    assert ui.popup and ui.key=='preview'
    ui.answer(ui.popup,response,ui.key)
    assert not ui.popup and len(calls)==start and not rpc.respond.called
def begin():
    c.handled.clear()
    c.finished('test')
    c.timer.run()
    ui.poll()
    assert ui.popup and ui.key==c.pending[0]
    return ui.popup,ui.key
pop,key=begin()
pop.present.assert_called_once()
pop.get_display().beep.assert_called_once()
c.pending=(key,core.time.monotonic()+12)
ui.poll()
assert '12 seconds' in ui.heading.set_markup.call_args.args[0]
pop.get_display().beep.assert_called_once()
t=c.timer
ui.answer(pop,gui.Gtk.ResponseType.CANCEL,key)
assert not t.active() and not c.countdown() and not ui.popup
pop2,key2=begin()
assert not c.respond(key,'now') and c.pending[0]==key2
ui.close_notice(pop2,None,key2)
assert not c.pending and len(calls)==start
begin()
c.added('next')
ui.poll()
assert not ui.popup and not c.pending
pop,key=begin()
manager.torrents={'new':types.SimpleNamespace(get_status=lambda fields:dict(state='Downloading',is_finished=False))}
ui.answer(pop,gui.Gtk.ResponseType.ACCEPT,key)
assert len(calls)==start and not c.pending
manager.torrents.clear()
for action in core.ACTIONS:
    c.set_config(dict(cfg,system_state=action,sound=False,delay=10))
    pop,key=begin()
    pop.get_display().beep.assert_not_called()
    assert action==c.countdown()['action']
    t=c.timer
    ui.answer(pop,gui.Gtk.ResponseType.ACCEPT,key)
    assert calls[-1]==action and not t.active() and not ui.popup
    assert not c.respond(key,'now') and not c.cfg['enabled']
assert len(calls)==start+4
c.set_config(cfg)
begin()
c.timer.run()
ui.poll()
assert not ui.popup and not c.pending and len(calls)==start+5
ui.disable()
c.disable()
print('Preview, sound, countdown, cancellation, stale clicks, queue recheck, immediate actions and expiry passed')
class Sample:
    moving_storage=False
    def __init__(self,state):self.state=state
    def get_status(self,fields):
        assert fields==['state','is_finished']
        return dict(state=self.state,is_finished=self.state=='Seeding')
n=len(calls)
sample=Sample('Seeding')
manager.torrents={'one':sample}
c.enable()
c.set_config(dict(cfg,notify_only=True,once=False))
ui.enable()
c.watch.run()
assert not c.timer and not c.pending
sample.state='Downloading'
c.watch.run()
assert 'Watching' in c.monitor()['status']
sample.state='Seeding'
c.watch.run()
c.timer.run()
key=c.pending[0]
c.finished('one')
c.resumed('one')
assert c.pending[0]==key
ui.poll()
assert ui.only and ui.popup
c.timer.run()
ui.poll()
assert not ui.popup and len(calls)==n
c.watch.run()
assert not c.timer
sample.state='Downloading'
c.watch.run()
c.finished('one')
c.timer.run()
assert not c.pending and c.timer and 'Waiting' in c.monitor()['status']
sample.state='Seeding'
sample.moving_storage=True
c.timer.run()
assert not c.pending
sample.moving_storage=False
c.timer.run()
assert c.pending
assert c.respond(c.pending[0],'now') and len(calls)==n
c.watch.run()
assert not c.timer
sample.state='Downloading'
c.changed('one','Downloading')
c.watch.run()
sample.state='Seeding'
c.changed('one','Seeding')
c.timer.run()
assert c.pending
c.respond(c.pending[0],'cancel')
c.finished('one')
assert not c.timer
sample.state='Downloading'
c.watch.run()
sample.state='Paused'
c.watch.run()
assert not c.timer
ui.disable()
c.disable()
assert not c.watch.active()
print('Existing seed, missed events, delayed queue, moving files, duplicate events, notify only, paused and cleanup passed')
