#
# core.py
#
# Copyright (C) 2012 Calum Lind <calumlind@gmail.com>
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
import logging
from twisted.internet import reactor, threads
from deluge import component
from deluge.configmanager import ConfigManager
from deluge.core.rpcserver import export
from deluge.plugins.pluginbase import CorePluginBase
from .power import ACTIONS, supported, perform

log = logging.getLogger(__name__)
DEFAULTS = dict(enabled=False, system_state='shutdown', once=True, delay=60,
                wait_all=True, cancel_new=True)
EVENTS = {'TorrentFinishedEvent':'finished', 'TorrentAddedEvent':'added',
          'TorrentResumedEvent':'resumed', 'TorrentStateChangedEvent':'changed'}

class Core(CorePluginBase):
    def enable(self):
        self.cfg = ConfigManager('autoshutdown.conf', DEFAULTS.copy())
        self.timer = None
        self.running = False
        self.live = True
        self.actions = supported()
        if self.cfg['system_state'] not in self.actions or not self.cfg.config.get('gtk3_reviewed'):
            self.cfg['enabled'] = False
            self.cfg['gtk3_reviewed'] = True
            self.cfg.save()
        for event, name in EVENTS.items():
            component.get('EventManager').register_event_handler(event,getattr(self,name))

    def disable(self):
        self.live = False
        self.cancel()
        for event, name in EVENTS.items():
            component.get('EventManager').deregister_event_handler(event,getattr(self,name))

    def update(self):
        pass

    def cancel(self):
        if self.timer and self.timer.active():
            self.timer.cancel()
        self.timer = None

    def added(self, tid, *args):
        if self.cfg['cancel_new']:
            self.cancel()

    def resumed(self, tid, *args):
        self.changed(tid,'Downloading')

    def changed(self, tid, state, *args):
        if state == 'Downloading':
            self.added(tid)

    def busy(self):
        moving = False
        for torrent in list(component.get('TorrentManager').torrents.values()):
            status = torrent.get_status(['state','is_finished','moving_storage'])
            if status.get('moving_storage') or status['state'] == 'Moving':
                moving = True
                continue
            if status['state'] in ('Checking','Allocating'):
                return True
            if not status.get('is_finished',False) and status['state'] != 'Seeding':
                return True
        return "moving" if moving else False

    def finished(self, tid, *args):
        if not self.live or not self.cfg['enabled'] or self.running:
            return
        self.cancel()
        self.timer = reactor.callLater(1, self.schedule)

    def schedule(self):
        self.timer = None
        if not self.live or not self.cfg['enabled']:
            return
        if self.cfg['wait_all']:
            reason = self.busy()
            if reason == 'moving':
                self.timer = reactor.callLater(5,self.schedule)
            if reason:
                return
        self.timer = reactor.callLater(self.cfg['delay'],self.fire)

    def fire(self):
        self.timer = None
        if not self.live or not self.cfg['enabled'] or self.running:
            return
        if self.cfg['wait_all'] and self.busy():
            return
        action = self.cfg['system_state']
        if action not in self.actions:
            return
        if self.cfg['once']:
            self.cfg['enabled'] = False
            self.cfg.save()
        self.running = True
        threads.deferToThread(perform,action).addCallbacks(self.done,self.failed)

    def done(self, value):
        self.running = False

    def failed(self, failure):
        self.running = False
        log.error('AutoShutdown power request failed: %s',failure.getErrorMessage())

    @export(auth_level=5)
    def get_config(self):
        result = {key:self.cfg[key] for key in DEFAULTS}
        result['actions'] = self.actions
        return result

    @export(auth_level=10)
    def set_config(self, config):
        if set(config) != set(DEFAULTS):
            raise ValueError('Incomplete preferences')
        if any(type(config[k]) is not type(v) for k,v in DEFAULTS.items()):
            raise ValueError('Invalid preference type')
        if config['system_state'] not in ACTIONS or not 0 <= config['delay'] <= 86400:
            raise ValueError('Invalid action or delay')
        if config['enabled'] and config['system_state'] not in self.actions:
            raise ValueError('Unsupported power action')
        self.cancel()
        for key,value in config.items():
            self.cfg[key] = value
        self.cfg.save()
        return True
