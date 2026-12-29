#
# gtkui.py
#
# Copyright (C) 2009 Ray Chen <chenrano2002@gmail.com>
#
# Basic plugin template created by:
# Copyright (C) 2008 Martijn Voncken <mvoncken@gmail.com>
# Copyright (C) 2007-2009 Andrew Resch <andrewresch@gmail.com>
# Copyright (C) 2009 Damien Churchill <damoxc@gmail.com>
#
# Deluge is free software.
#
# You may redistribute it and/or modify it under the terms of the
# GNU General Public License, as published by the Free Software
# Foundation; either version 3 of the License, or (at your option)
# any later version.
#
# deluge is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.
# See the GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with deluge.    If not, write to:
#   The Free Software Foundation, Inc.,
#   51 Franklin Street, Fifth Floor
#   Boston, MA  02110-1301, USA.
#
#    In addition, as a special exception, the copyright holders give
#    permission to link the code of portions of this program with the OpenSSL
#    library.
#    You must obey the GNU General Public License in all respects for all of
#    the code used other than OpenSSL. If you modify file(s) with this
#    exception, you may extend this exception to your version of the file(s),
#    but you are not obligated to do so. If you do not wish to do so, delete
#    this exception statement from your version. If you delete this exception
#    statement from all source files in the program, then also delete it here.
#
# Modified for Deluge 2.2, December 2026.
from gi.repository import Gtk, GLib
import sys
import time
import math
from deluge import component
from deluge.plugins.pluginbase import Gtk3PluginBase
from deluge.ui.client import client
from .power import ACTIONS

TITLE = 'AutoShutdown'

class Gtk3UI(Gtk3PluginBase):
    def enable(self):
        self.live = True
        self.popup = None
        self.inflight = False
        self.problem = None
        self.serial = 0
        self.demo = None
        self.sending = False
        self.original = None
        self.page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.page.set_border_width(12)
        def row(widget):
            self.page.pack_start(widget,False,False,0)
            return widget
        def label(text):
            widget = Gtk.Label(label=text)
            widget.set_xalign(0)
            widget.set_line_wrap(True)
            widget.set_max_width_chars(52)
            return row(widget)
        label('Power actions affect the computer running the Deluge daemon.')
        self.checks = {'enabled':row(Gtk.CheckButton(label='Enable automatic power actions'))}
        self.action = Gtk.ComboBoxText()
        self.delay = Gtk.SpinButton.new_with_range(5,86400,1)
        for title, control in [('Action', self.action),('Delay in seconds',self.delay)]:
            line = row(Gtk.Box(spacing=12))
            line.pack_start(Gtk.Label(label=title),False,False,0)
            line.pack_end(control,False,False,0)
        for key, text in [('wait_all','Wait for all downloads, including paused and queued'),
                          ('cancel_new','Cancel countdown when a download starts or is added'),
                          ('once','Run once, then disable automatic actions'),
                          ('notify_only','Notify only (never change computer power)'),
                          ('sound','Play a system sound when the countdown starts')]:
            self.checks[key] = row(Gtk.CheckButton(label=text))
        label('If you turn off “Wait for all downloads”, any completed download can trigger the action.')
        preview = row(Gtk.Button(label='Preview countdown (no power action)'))
        preview.connect('clicked', self.preview)
        self.status = label('Connecting to AutoShutdown…')
        self.message = label('Loading settings…')
        self.page.show_all()
        component.get('Preferences').add_page(TITLE,self.page)
        manager = component.get('PluginManager')
        manager.register_hook('on_show_prefs',self.load)
        manager.register_hook('on_apply_prefs',self.apply)
        self.load()
        self.source = GLib.timeout_add(500, self.poll)
        self.poll()

    def disable(self):
        self.live = False
        GLib.source_remove(self.source)
        self.dismiss()
        manager = component.get('PluginManager')
        manager.deregister_hook('on_show_prefs',self.load)
        manager.deregister_hook('on_apply_prefs',self.apply)
        component.get('Preferences').remove_page(TITLE)

    def load(self,*args):
        self.original = None
        self.page.set_sensitive(False)
        client.autoshutdown.get_config().addCallback(self.populate).addErrback(self.error)

    def populate(self,cfg):
        if not self.live:
            return
        self.action.remove_all()
        for key in cfg['actions']:
            self.action.append(key,ACTIONS[key])
        self.action.set_active(0)
        if cfg['system_state'] in cfg['actions']:
            self.action.set_active_id(cfg['system_state'])
        self.delay.set_value(cfg['delay'])
        for key,check in self.checks.items():
            check.set_active(cfg[key])
        if cfg['actions']:
            self.original = self.values()
            self.page.set_sensitive(True)
            self.message.set_text('Click Apply to save. Disabling actions cancels a pending countdown.')
        else:
            self.message.set_text('No supported power actions on this daemon.')

    def values(self):
        values = {k:w.get_active() for k,w in self.checks.items()}
        values.update(system_state=self.action.get_active_id(),delay=self.delay.get_value_as_int())
        return values

    def apply(self,*args):
        if self.original is None:
            return
        values = self.values()
        if values != self.original:
            client.autoshutdown.set_config(values).addCallback(self.saved,values).addErrback(self.error)

    def saved(self,result,values):
        if self.live:
            self.original = values
            self.message.set_text('Preferences saved.')

    def error(self,failure):
        if self.live:
            self.message.set_text('Could not access settings. Check daemon version and administrator permissions.')

    def dismiss(self):
        self.demo = None
        if self.popup is not None:
            old, self.popup = self.popup, None
            old.destroy()

    def preview(self, button):
        if self.popup or not self.live:
            return
        self.demo = time.monotonic() + 10
        self.show_notice(dict(key='preview', seconds=10, duration=10,
                              action=self.action.get_active_id(),
                              sound=self.checks['sound'].get_active(),
                              wait_all=self.checks['wait_all'].get_active()))

    def poll(self):
        if not self.live:
            return False
        if self.demo is not None:
            left = math.ceil(self.demo - time.monotonic())
            if left > 0:
                self.render(left)
            else:
                self.dismiss()
        if not self.inflight and not self.sending:
            self.inflight = True
            client.autoshutdown.monitor().addCallback(
                self.received, self.serial).addErrback(self.disconnected)
        return True

    def received(self, state, serial):
        self.inflight = False
        if not self.live or self.serial != serial:
            return
        self.status.set_text(state['status'])
        if self.original and self.original['enabled'] and not state['enabled']:
            self.original['enabled'] = False
            self.checks['enabled'].set_active(False)
        if state['countdown']:
            self.show_notice(state['countdown'])
        elif self.demo is None:
            self.dismiss()

    def disconnected(self, failure):
        self.inflight = False
        if self.live:
            self.status.set_text('Monitor unavailable. Check both plugin versions.')
        if self.live and self.popup and self.demo is None:
            self.detail.set_text('Connection lost. The power action may still run.')

    def show_notice(self, state):
        key = state['key']
        if self.popup and self.key == key:
            self.render(state['seconds'])
            return
        if self.popup:
            self.dismiss()
        self.problem = None
        self.key = key
        self.duration = state['duration']
        self.verb = ACTIONS[state['action']]
        self.only = state.get('notify_only', False)
        if self.only:
            self.verb = 'Notification ends'
        demo = key == 'preview'
        dialog = Gtk.Dialog(title='AutoShutdown preview' if demo else TITLE)
        self.popup = dialog
        parent = self.page.get_toplevel()
        if isinstance(parent, Gtk.Window) and parent.get_visible() and parent.get_modal():
            dialog.set_transient_for(parent)
            dialog.set_modal(True)
        dialog.set_keep_above(True)
        dialog.set_resizable(False)
        dialog.set_position(Gtk.WindowPosition.CENTER)
        dialog.set_urgency_hint(True)
        dialog.set_icon_name('system-shutdown')
        box = dialog.get_content_area()
        box.set_border_width(18)
        box.set_spacing(10)
        reason = 'All downloads have finished.' if state['wait_all'] else 'A download has finished.'
        box.add(Gtk.Label(label='Preview only • No power action will run' if demo else reason))
        self.heading = Gtk.Label()
        box.add(self.heading)
        self.progress = Gtk.ProgressBar()
        box.add(self.progress)
        self.detail = Gtk.Label()
        box.add(self.detail)
        dialog.add_button('Cancel', Gtk.ResponseType.CANCEL)
        immediate = dialog.add_button('Dismiss' if self.only else self.verb + ' now', Gtk.ResponseType.ACCEPT)
        immediate.get_style_context().add_class('destructive-action')
        dialog.set_default_response(Gtk.ResponseType.CANCEL)
        dialog.connect('response', self.answer, key)
        dialog.connect('delete-event', self.close_notice, key)
        self.render(state['seconds'])
        dialog.show_all()
        dialog.present()
        if state['sound']:
            if sys.platform == 'win32':
                try:
                    import winsound
                    winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
                    return
                except (ImportError, RuntimeError, OSError):
                    pass
            dialog.get_display().beep()

    def render(self, seconds):
        unit = 'second' if seconds == 1 else 'seconds'
        self.heading.set_markup('<span size="x-large" weight="bold">%s in %d %s</span>'
                                % (self.verb, seconds, unit))
        self.progress.set_fraction(min(1.0, seconds / self.duration))
        if self.problem:
            self.detail.set_text(self.problem)
        elif self.only:
            self.detail.set_text('Notification only. No power action will run.')
        elif self.demo is not None:
            self.detail.set_text('Both buttons close this preview.')
        else:
            self.detail.set_text('This affects the computer running the Deluge daemon.')

    def close_notice(self, dialog, event, key):
        self.answer(dialog, Gtk.ResponseType.CANCEL, key)
        return True

    def answer(self, dialog, response, key):
        if dialog is not self.popup or self.sending:
            return
        if key == 'preview':
            self.dismiss()
            return
        self.serial += 1
        self.sending = True
        dialog.set_sensitive(False)
        choice = 'now' if response == Gtk.ResponseType.ACCEPT else 'cancel'
        client.autoshutdown.respond(key, choice).addCallbacks(self.answered, self.rejected)

    def answered(self, ok):
        self.sending = False
        self.dismiss()

    def rejected(self, failure):
        self.sending = False
        if self.popup:
            self.popup.set_sensitive(True)
            self.problem = 'Request failed. The action may still run. Check admin access.'
            self.detail.set_text(self.problem)
