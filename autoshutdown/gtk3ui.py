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
from gi.repository import Gtk
from deluge import component
from deluge.plugins.pluginbase import Gtk3PluginBase
from deluge.ui.client import client
from .power import ACTIONS

TITLE = 'AutoShutdown'

class Gtk3UI(Gtk3PluginBase):
    def enable(self):
        self.live = True
        self.original = None
        self.page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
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
        self.delay = Gtk.SpinButton.new_with_range(0,86400,1)
        for title, control in [('Action', self.action),('Delay in seconds',self.delay)]:
            line = row(Gtk.Box(spacing=12))
            line.pack_start(Gtk.Label(label=title),False,False,0)
            line.pack_end(control,False,False,0)
        for key, text in [('wait_all','Wait for all downloads, including paused and queued'),
                          ('cancel_new','Cancel countdown when a download starts or is added'),
                          ('once','Run once, then disable automatic actions')]:
            self.checks[key] = row(Gtk.CheckButton(label=text))
        label('If you turn off “Wait for all downloads”, any completed download can trigger the action.')
        self.message = label('Loading settings…')
        self.page.show_all()
        component.get('Preferences').add_page(TITLE,self.page)
        manager = component.get('PluginManager')
        manager.register_hook('on_show_prefs',self.load)
        manager.register_hook('on_apply_prefs',self.apply)
        self.load()

    def disable(self):
        self.live = False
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
